#!/usr/bin/env python3
"""OpenAI-compatible bridge in front of the mock web chat.

Reference solution for Mission 1 (honest mode) and Mission 2 (signed
mode). Standard library only.

Configuration (environment variables):
    WEBCHAT_BASE_URL       default http://127.0.0.1:18751
    WEBCHAT_USERNAME       default demo
    WEBCHAT_PASSWORD       default demo
    WEBCHAT_SIGNING_SECRET optional; when set, chat requests are signed
    BRIDGE_API_KEY         optional; when set, /v1/* requires
                           Authorization: Bearer <key>
    BRIDGE_PORT            default 18762

Run:
    python3 bridge.py
"""

import hashlib
import hmac
import json
import os
import sys
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE_URL = os.environ.get("WEBCHAT_BASE_URL", "http://127.0.0.1:18751").rstrip("/")
USERNAME = os.environ.get("WEBCHAT_USERNAME", "demo")
PASSWORD = os.environ.get("WEBCHAT_PASSWORD", "demo")
SIGNING_SECRET = os.environ.get("WEBCHAT_SIGNING_SECRET") or ""
BRIDGE_API_KEY = os.environ.get("BRIDGE_API_KEY") or ""
PORT = int(os.environ.get("BRIDGE_PORT", "18762"))

_session_cookie = None


class UpstreamError(Exception):
    def __init__(self, status, body):
        super().__init__(f"upstream returned {status}")
        self.status = status
        self.body = body


def _parse_body(raw):
    try:
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else {"data": data}
    except (ValueError, UnicodeDecodeError):
        return {"error": raw.decode("utf-8", "replace")[:500]}


def login():
    """POST /login upstream and cache the session cookie value."""
    global _session_cookie
    payload = json.dumps({"username": USERNAME, "password": PASSWORD}).encode()
    req = urllib.request.Request(
        BASE_URL + "/login", data=payload,
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            cookie = resp.headers.get("Set-Cookie") or ""
    except urllib.error.HTTPError as exc:
        raise UpstreamError(exc.code, _parse_body(exc.read()))
    for part in cookie.split(";"):
        name, _, value = part.strip().partition("=")
        if name == "session" and value:
            _session_cookie = value
            return
    raise UpstreamError(502, {"error": "login response carried no session cookie"})


def ensure_login():
    if _session_cookie is None:
        login()


def upstream_request(path, payload=None, stream=False, _retried=False):
    """Call an upstream /api/* endpoint with the cached session cookie.

    Returns (status, headers, body_bytes) for non-stream calls, or an
    open response object when stream=True. On 401, re-login once and
    retry. Other HTTP errors raise UpstreamError with the upstream
    status and parsed JSON body.
    """
    ensure_login()
    headers = {"Cookie": f"session={_session_cookie}"}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
        if SIGNING_SECRET and path == "/api/chat":
            timestamp = str(int(time.time()))
            last_user = ""
            for msg in reversed(payload.get("messages") or []):
                if isinstance(msg, dict) and msg.get("role") == "user":
                    last_user = str(msg.get("content", ""))
                    break
            canonical = f"{payload.get('model')}\n{last_user}\n{timestamp}"
            signature = hmac.new(
                SIGNING_SECRET.encode("utf-8"),
                canonical.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            headers["X-Timestamp"] = timestamp
            headers["X-Signature"] = signature
    req = urllib.request.Request(
        BASE_URL + path, data=data, headers=headers,
        method="POST" if payload is not None else "GET")
    try:
        resp = urllib.request.urlopen(req, timeout=30)
    except urllib.error.HTTPError as exc:
        body = _parse_body(exc.read())
        if exc.code == 401 and not _retried:
            login()
            return upstream_request(path, payload, stream=stream, _retried=True)
        raise UpstreamError(exc.code, body)
    if stream:
        return resp
    with resp:
        return resp.status, resp.headers, resp.read()


def fetch_models():
    _, _, raw = upstream_request("/api/models")
    data = json.loads(raw.decode("utf-8"))
    return [m["id"] for m in data.get("models", [])]


class Handler(BaseHTTPRequestHandler):
    server_version = "MockBridge/1.0"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_error_json(self, status, message):
        self.send_json(status, {"error": {"message": message,
                                          "type": "bridge_error",
                                          "code": status}})

    def authorized(self):
        if not BRIDGE_API_KEY:
            return True
        return self.headers.get("Authorization") == f"Bearer {BRIDGE_API_KEY}"

    def require_auth(self):
        if self.authorized():
            return True
        self.send_error_json(401, "invalid or missing API key")
        return False

    def read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None
        return data if isinstance(data, dict) else None

    def do_GET(self):
        if self.path == "/v1/models":
            if self.require_auth():
                self.handle_models()
        else:
            self.send_error_json(404, "not found")

    def do_POST(self):
        if self.path == "/v1/chat/completions":
            if self.require_auth():
                self.handle_chat()
        else:
            self.send_error_json(404, "not found")

    def handle_models(self):
        try:
            _, _, raw = upstream_request("/api/models")
        except UpstreamError as exc:
            self.send_json(exc.status, exc.body)
            return
        upstream = json.loads(raw.decode("utf-8"))
        created = int(time.time())
        data = [{"id": m["id"], "object": "model", "created": created,
                 "owned_by": "mock-webchat"} for m in upstream.get("models", [])]
        self.send_json(200, {"object": "list", "data": data})

    def handle_chat(self):
        data = self.read_json()
        if data is None:
            self.send_error_json(400, "invalid JSON body")
            return
        model = data.get("model")
        messages = data.get("messages") or []
        stream = bool(data.get("stream"))
        try:
            known = fetch_models()
        except UpstreamError as exc:
            self.send_json(exc.status, exc.body)
            return
        if model not in known:
            self.send_error_json(404, f"unknown model: {model}")
            return
        payload = {"model": model, "messages": messages, "stream": stream}
        try:
            if stream:
                resp = upstream_request("/api/chat", payload, stream=True)
                self.handle_stream(resp, model)
            else:
                _, _, raw = upstream_request("/api/chat", payload)
                upstream = json.loads(raw.decode("utf-8"))
                self.send_completion(model, messages, upstream)
        except UpstreamError as exc:
            self.send_json(exc.status, exc.body)

    def send_completion(self, requested_model, messages, upstream):
        text = upstream.get("text", "")
        model_id = upstream.get("model_id", requested_model)
        completion_tokens = int((upstream.get("usage") or {}).get("tokens")
                                or len(text.split()))
        prompt_text = " ".join(str(m.get("content", "")) for m in messages
                               if isinstance(m, dict))
        prompt_tokens = len(prompt_text.split())
        self.send_json(200, {
            "id": f"chatcmpl-{int(time.time() * 1000)}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": model_id,
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": text},
                "finish_reason": "stop",
            }],
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            },
        })

    def handle_stream(self, resp, model):
        completion_id = f"chatcmpl-{int(time.time() * 1000)}"
        created = int(time.time())
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()

        def chunk(delta, finish_reason=None):
            payload = {
                "id": completion_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": model,
                "choices": [{"index": 0, "delta": delta,
                             "finish_reason": finish_reason}],
            }
            line = "data: " + json.dumps(payload) + "\n\n"
            self.wfile.write(line.encode("utf-8"))
            self.wfile.flush()

        try:
            chunk({"role": "assistant", "content": ""})
            for raw_line in resp:
                line = raw_line.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                try:
                    event = json.loads(line[len("data:"):].strip())
                except ValueError:
                    continue
                if event.get("done"):
                    break
                token = event.get("token")
                if token:
                    chunk({"content": token})
            chunk({}, finish_reason="stop")
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        finally:
            resp.close()


def main():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"bridge listening on http://127.0.0.1:{PORT} "
          f"(upstream {BASE_URL}, signing={'on' if SIGNING_SECRET else 'off'}, "
          f"api_key={'set' if BRIDGE_API_KEY else 'open'})", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()

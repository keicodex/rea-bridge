#!/usr/bin/env python3
"""bridge.py — OpenAI-compatible pass-through bridge skeleton (stdlib only).

A single-file bridge for an upstream that is ALREADY OpenAI-shaped: it exposes
the same /v1/models and /v1/chat/completions surface and accepts the same
request/response shapes. Where your upstream differs — field names, extra
required headers or signatures, a different streaming event shape — you change
exactly three functions, each marked with an "ADAPT POINT" banner below:
adapt_request(), adapt_response(), and adapt_stream_line().

Configuration is entirely through environment variables:

  UPSTREAM_BASE_URL  Base URL of the upstream, including its version prefix.
                     Default: http://127.0.0.1:9000/v1
  UPSTREAM_API_KEY   Optional. Sent upstream as "Authorization: Bearer <key>".
  UPSTREAM_HEADERS   Optional. A JSON object of extra static headers sent on
                     every upstream request, e.g. client-lane headers:
                     '{"X-Client-Name": "desktop", "X-Lane-Version": "3"}'
  UPSTREAM_MODELS    Optional. Comma-separated model ids, e.g.
                     "lane-flash-1,lane-pro-2". Used only as a fallback:
                     if the upstream /v1/models call fails and this is set,
                     the bridge synthesizes the model list from it.
  BRIDGE_API_KEY     Optional. If set, every /v1/* request must carry a
                     matching "Authorization: Bearer <key>" header or the
                     bridge answers 401. If unset, no auth is enforced.
  BRIDGE_PORT        Port the bridge listens on. Default: 18761.

Run it:  UPSTREAM_BASE_URL=http://127.0.0.1:9000/v1 python3 bridge.py
Then verify it (a bridge is not done until the verifier passes):
  python3 ../../tools/verify_bridge.py --base-url http://127.0.0.1:18761 \
      --api-key <BRIDGE_API_KEY> --models <model-a>,<model-b>
Requires Python 3.10+. Standard library only; no third-party packages.
"""

import json
import os
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# --- Configuration -------------------------------------------------------

UPSTREAM_BASE_URL = os.environ.get(
    "UPSTREAM_BASE_URL", "http://127.0.0.1:9000/v1"
).rstrip("/")
UPSTREAM_API_KEY = os.environ.get("UPSTREAM_API_KEY", "")
BRIDGE_API_KEY = os.environ.get("BRIDGE_API_KEY", "")
BRIDGE_PORT = int(os.environ.get("BRIDGE_PORT", "18761"))
UPSTREAM_TIMEOUT = float(os.environ.get("UPSTREAM_TIMEOUT", "120"))

UPSTREAM_MODELS = [
    m.strip()
    for m in os.environ.get("UPSTREAM_MODELS", "").split(",")
    if m.strip()
]

try:
    UPSTREAM_HEADERS = json.loads(os.environ.get("UPSTREAM_HEADERS", "{}"))
    if not isinstance(UPSTREAM_HEADERS, dict):
        raise ValueError("UPSTREAM_HEADERS must be a JSON object")
except ValueError as exc:
    print(f"bridge: invalid UPSTREAM_HEADERS: {exc}", file=sys.stderr)
    sys.exit(1)


# --- Adaptation points: the only functions you are expected to change ----

# ===== ADAPT POINT: adapt_request ==========================================
# Called with the parsed JSON body of POST /v1/chat/completions just before
# it is forwarded upstream. Change this when the upstream's request shape
# differs from OpenAI's: rename fields, drop fields it rejects, inject fields
# it requires (a session id, a signature computed over the payload, a lane or
# client identifier), or rewrite the model id into the upstream's own slug.
# Generic example — upstream calls the message list "prompt_items" and
# requires a "lane" field:
#
#     if "messages" in payload:
#         payload["prompt_items"] = payload.pop("messages")
#     payload["lane"] = "desktop"
#     return payload
#
# Keep it pure: take a dict, return a dict, no I/O.
def adapt_request(payload):
    return payload


# ===== ADAPT POINT: adapt_response =========================================
# Called with the parsed JSON body of a non-streaming upstream completion
# just before it is returned to the client. Change this when the upstream's
# response shape differs from OpenAI's: rename fields back, rebuild the
# "choices" array from a different structure, or normalize the finish reason.
# IMPORTANT: never use this to disguise which model actually served the
# request. A reported served model is evidence — pass it through truthfully
# and let verification do its job.
#
# Generic example: if the upstream nests its text at obj["reply"]["text"],
# rebuild a minimal completion around that text, keeping obj["model"] as-is:
#
#     text = obj.get("reply", {}).get("text", "")
#     obj["choices"] = [{"index": 0, "finish_reason": "stop",
#                        "message": {"role": "assistant", "content": text}}]
#     return obj
def adapt_response(obj):
    return obj


# ===== ADAPT POINT: adapt_stream_line =====================================
# Called once per line of the upstream's server-sent-event stream while a
# streaming completion is relayed. Receives one raw line (str, no trailing
# newline) and returns the line to send to the client, or None to drop it.
# Change this when the upstream streams a different event shape than OpenAI's
# "data: {json}\n\n" chunks: translate its events into chat.completion.chunk
# JSON, rename fields inside each event, or filter heartbeat/comment lines.
#
# Generic example: if the upstream sends bare JSON lines (no "data:" prefix)
# with the delta text at "part" instead of choices[0].delta.content:
#
#     if not line.strip():
#         return line
#     event = json.loads(line)
#     chunk = {"id": event.get("id", ""), "object": "chat.completion.chunk",
#              "model": event.get("model", ""), "choices": [{"index": 0,
#                  "delta": {"content": event.get("part", "")},
#                  "finish_reason": None}]}
#     return "data: " + json.dumps(chunk)
def adapt_stream_line(line):
    return line


# --- Upstream plumbing ---------------------------------------------------

def upstream_headers(extra=None):
    """Headers sent on every upstream request."""
    headers = {"Content-Type": "application/json"}
    if UPSTREAM_API_KEY:
        headers["Authorization"] = f"Bearer {UPSTREAM_API_KEY}"
    headers.update({str(k): str(v) for k, v in UPSTREAM_HEADERS.items()})
    if extra:
        headers.update(extra)
    return headers


def open_upstream(method, path, body=None):
    """Open an upstream request; returns the raw response object. Raises
    HTTPError for upstream HTTP errors (body readable from the exception) and
    URLError when the upstream cannot be reached at all."""
    url = UPSTREAM_BASE_URL + path
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers=upstream_headers(), method=method
    )
    return urllib.request.urlopen(req, timeout=UPSTREAM_TIMEOUT)


def error_body(message, err_type="bridge_error"):
    """The one error shape this bridge ever emits."""
    return {"error": {"message": message, "type": err_type}}


def synthesized_models():
    """A /v1/models response built from UPSTREAM_MODELS (fallback path)."""
    return {
        "object": "list",
        "data": [
            {"id": model, "object": "model", "owned_by": "upstream"}
            for model in UPSTREAM_MODELS
        ],
    }


# --- HTTP handler ----------------------------------------------------------

class BridgeHandler(BaseHTTPRequestHandler):
    server_version = "rea-bridge-skeleton/1.0"
    protocol_version = "HTTP/1.1"

    # -- quiet logging: one short line per request, no headers, no bodies.
    def log_message(self, fmt, *args):
        sys.stderr.write("bridge: %s %s\n" % (self.command, self.path))

    # -- helpers -----------------------------------------------------------
    def send_json(self, status, obj):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_error_json(self, status, message, err_type="bridge_error"):
        self.send_json(status, error_body(message, err_type))

    def authorized(self):
        if not BRIDGE_API_KEY:
            return True
        header = self.headers.get("Authorization", "")
        return header == f"Bearer {BRIDGE_API_KEY}"

    def read_json_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))

    # -- routing -----------------------------------------------------------
    def do_GET(self):
        if self.path.startswith("/v1/") and not self.authorized():
            return self.send_error_json(
                401, "Missing or invalid bridge API key.", "auth_error"
            )
        if self.path == "/v1/models":
            return self.handle_models()
        return self.send_error_json(404, "Not found.", "not_found")

    def do_POST(self):
        if self.path.startswith("/v1/") and not self.authorized():
            return self.send_error_json(
                401, "Missing or invalid bridge API key.", "auth_error"
            )
        if self.path == "/v1/chat/completions":
            return self.handle_chat()
        return self.send_error_json(404, "Not found.", "not_found")

    # -- endpoints ---------------------------------------------------------
    def handle_models(self):
        try:
            with open_upstream("GET", "/models") as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            return self.send_json(200, payload)
        except urllib.error.HTTPError as exc:
            if UPSTREAM_MODELS:
                return self.send_json(200, synthesized_models())
            body = exc.read().decode("utf-8", "replace")
            try:
                return self.send_json(exc.code, json.loads(body))
            except ValueError:
                return self.send_error_json(
                    exc.code, f"Upstream error: {body[:200]}", "upstream_error"
                )
        except (urllib.error.URLError, OSError) as exc:
            if UPSTREAM_MODELS:
                return self.send_json(200, synthesized_models())
            return self.send_error_json(
                502, f"Upstream unreachable: {exc}", "upstream_error"
            )

    def handle_chat(self):
        try:
            payload = self.read_json_body()
        except (ValueError, UnicodeDecodeError):
            return self.send_error_json(
                400, "Request body is not valid JSON.", "bad_request"
            )
        payload = adapt_request(payload)
        if payload.get("stream"):
            return self.relay_stream(payload)
        try:
            with open_upstream("POST", "/chat/completions", payload) as resp:
                obj = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            try:
                return self.send_json(exc.code, json.loads(body))
            except ValueError:
                return self.send_error_json(
                    exc.code, f"Upstream error: {body[:200]}", "upstream_error"
                )
        except (urllib.error.URLError, OSError) as exc:
            return self.send_error_json(
                502, f"Upstream unreachable: {exc}", "upstream_error"
            )
        return self.send_json(200, adapt_response(obj))

    def relay_stream(self, payload):
        try:
            resp = open_upstream("POST", "/chat/completions", payload)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            try:
                return self.send_json(exc.code, json.loads(body))
            except ValueError:
                return self.send_error_json(
                    exc.code, f"Upstream error: {body[:200]}", "upstream_error"
                )
        except (urllib.error.URLError, OSError) as exc:
            return self.send_error_json(
                502, f"Upstream unreachable: {exc}", "upstream_error"
            )
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            for raw_line in resp:
                line = raw_line.decode("utf-8", "replace").rstrip("\r\n")
                adapted = adapt_stream_line(line)
                if adapted is None:
                    continue
                self.wfile.write(adapted.encode("utf-8") + b"\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass  # Client went away mid-stream; nothing else to do.
        finally:
            resp.close()


def main():
    server = ThreadingHTTPServer(("127.0.0.1", BRIDGE_PORT), BridgeHandler)
    print(
        f"bridge: listening on 127.0.0.1:{BRIDGE_PORT}, "
        f"upstream {UPSTREAM_BASE_URL}",
        file=sys.stderr,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

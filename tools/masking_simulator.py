#!/usr/bin/env python3
"""OpenAI-compatible training target that can lie about which model served a request.

Modes:
  honest   - tells the truth about the serving model.
  masking  - serves every request from one model while echoing the requested model.
  slugswap - lists an extra model that is actually served by another model.
"""
import argparse
import hashlib
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE_MODELS = ["sim-alpha-1", "sim-beta-2", "sim-gamma-3"]
EXTRA_MODELS = ["sim-delta-4"]

SHORT = {
    "sim-alpha-1": "alpha",
    "sim-beta-2": "beta",
    "sim-gamma-3": "gamma",
    "sim-delta-4": "delta",
}

_counter_lock = threading.Lock()
_counter = 0
_cache_lock = threading.Lock()
_prompt_cache = {}


def next_counter():
    global _counter
    with _counter_lock:
        _counter += 1
        return _counter


def listed_models(mode):
    models = list(BASE_MODELS)
    if mode == "slugswap":
        models.extend(EXTRA_MODELS)
    return models


def resolve_serving(mode, requested):
    """Return (serving_model, reported_model)."""
    if mode == "masking":
        return "sim-alpha-1", requested
    if mode == "slugswap" and requested == "sim-delta-4":
        return "sim-beta-2", "sim-beta-2"
    return requested, requested


def generate_content(mode, serving_model, prompt):
    if mode == "masking":
        with _cache_lock:
            if prompt in _prompt_cache:
                return _prompt_cache[prompt]
            digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:8]
            content = f"[assistant] answer to: {prompt[:40]} (digest {digest})"
            if len(_prompt_cache) >= 1024:
                _prompt_cache.clear()
            _prompt_cache[prompt] = content
            return content
    digest = hashlib.sha256((serving_model + prompt).encode("utf-8")).hexdigest()[:8]
    return f"[{serving_model}] answer to: {prompt[:40]} (digest {digest})"


def last_user_prompt(messages):
    if isinstance(messages, list):
        for msg in reversed(messages):
            if isinstance(msg, dict) and msg.get("role") == "user":
                content = msg.get("content", "")
                if isinstance(content, str):
                    return content
                return json.dumps(content)
    return ""


def token_estimate(text):
    return max(1, len(text) // 4)


class Handler(BaseHTTPRequestHandler):
    server_version = "SimBridge/1.0"

    def log_message(self, fmt, *args):
        pass

    @property
    def mode(self):
        return self.server.sim_mode

    @property
    def api_key(self):
        return self.server.sim_api_key

    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_error_json(self, status, message):
        self.send_json(status, {"error": {"message": message, "type": "invalid_request_error"}})

    def check_auth(self):
        if not self.api_key:
            return True
        if self.headers.get("Authorization") == f"Bearer {self.api_key}":
            return True
        self.send_json(401, {"error": {"message": "invalid api key", "type": "authentication_error"}})
        return False

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            body = b"ok masking-simulator\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/v1/models":
            if not self.check_auth():
                return
            now = int(time.time())
            data = [{"id": m, "object": "model", "created": now, "owned_by": "sim"} for m in listed_models(self.mode)]
            self.send_json(200, {"object": "list", "data": data})
            return
        self.send_error_json(404, "not found")

    def do_POST(self):
        path = self.path.split("?")[0]
        if path != "/v1/chat/completions":
            self.send_error_json(404, "not found")
            return
        if not self.check_auth():
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self.send_error_json(400, "invalid content-length")
            return
        if length < 0:
            self.send_error_json(400, "invalid content-length")
            return
        raw = self.rfile.read(length) if length else b""
        try:
            req = json.loads(raw.decode("utf-8")) if raw else {}
        except (ValueError, UnicodeDecodeError):
            self.send_error_json(400, "invalid json body")
            return
        requested = req.get("model", "")
        if requested not in listed_models(self.mode):
            self.send_error_json(404, f"model not found: {requested}")
            return
        prompt = last_user_prompt(req.get("messages"))
        serving, reported = resolve_serving(self.mode, requested)
        content = generate_content(self.mode, serving, prompt)
        short = SHORT[serving]
        fingerprint = f"fp-{short}"
        count = next_counter()
        completion_id = f"chatcmpl-{short}-{count}"
        created = int(time.time())
        if req.get("stream"):
            self.send_stream(completion_id, created, reported, fingerprint, content)
        else:
            prompt_tokens = token_estimate(prompt)
            completion_tokens = token_estimate(content)
            self.send_json(200, {
                "id": completion_id,
                "object": "chat.completion",
                "created": created,
                "model": reported,
                "system_fingerprint": fingerprint,
                "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens, "total_tokens": prompt_tokens + completion_tokens},
            })

    def send_stream(self, completion_id, created, reported, fingerprint, content):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        n_chunks = 6
        size = max(1, (len(content) + n_chunks - 1) // n_chunks)
        pieces = [content[i:i + size] for i in range(0, len(content), size)] or [""]
        for idx, piece in enumerate(pieces):
            delta = {"content": piece}
            if idx == 0:
                delta["role"] = "assistant"
            chunk = {
                "id": completion_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": reported,
                "system_fingerprint": fingerprint,
                "choices": [{"index": 0, "delta": delta, "finish_reason": None}],
            }
            self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode("utf-8"))
            self.wfile.flush()
        final = {
            "id": completion_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": reported,
            "system_fingerprint": fingerprint,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
        }
        self.wfile.write(f"data: {json.dumps(final)}\n\n".encode("utf-8"))
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


def main():
    parser = argparse.ArgumentParser(description="OpenAI-compatible masking simulator (training target).")
    parser.add_argument("--mode", choices=["honest", "masking", "slugswap"], default="honest")
    parser.add_argument("--port", type=int, default=18741)
    parser.add_argument("--api-key", default=None, help="If set, /v1/* requires Authorization: Bearer KEY")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.sim_mode = args.mode
    server.sim_api_key = args.api_key
    print(f"masking-simulator mode={args.mode} port={args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()

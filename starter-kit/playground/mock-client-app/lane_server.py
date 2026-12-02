#!/usr/bin/env python3
"""MockClient lane server.

A local, OpenAI-shaped stand-in for the inference lane that the MockClient
desktop app talks to. It is the ground truth for Mission 4: whatever the
recovered client scheme is, this server is what accepts or rejects it.

Run:
    python3 lane_server.py [--port 18771]

Standard library only.
"""

import argparse
import hashlib
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REQUIRED_HEADERS = {
    "X-Lane-Version": "7",
    "X-Client-Token": "mc_7f3a-lane",
}

MODELS = {
    "lane-flash-1": "fp-lane-flash",
    "lane-pro-2": "fp-lane-pro",
}


def error_body(message, err_type, code=None):
    error = {"message": message, "type": err_type}
    if code is not None:
        error["code"] = code
    return {"error": error}


def extract_prompt(messages):
    """Flatten the message list into one prompt string for hashing."""
    parts = []
    for msg in messages or []:
        content = msg.get("content", "")
        if isinstance(content, list):
            content = " ".join(
                part.get("text", "") for part in content if isinstance(part, dict)
            )
        parts.append(str(content))
    return "\n".join(parts)


def answer_for(model, prompt):
    digest = hashlib.sha256((model + "\n" + prompt).encode("utf-8")).hexdigest()
    short = " ".join(prompt.split())[:48]
    content = "[%s] answer to '%s' (digest %s)" % (model, short, digest[:8])
    return content, digest


class LaneHandler(BaseHTTPRequestHandler):
    server_version = "MockLane/1.0"

    def log_message(self, fmt, *args):  # quiet logging
        pass

    # -- helpers ---------------------------------------------------------
    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def headers_ok(self):
        return all(self.headers.get(name) == value
                   for name, value in REQUIRED_HEADERS.items())

    def gate(self):
        """Return True if the request may proceed; otherwise send 403."""
        if self.path.startswith("/v1/") and not self.headers_ok():
            self.send_json(403, error_body("client headers required", "forbidden"))
            return False
        return True

    def read_body(self):
        if (self.headers.get("Transfer-Encoding") or "").lower() == "chunked":
            chunks = []
            while True:
                size_line = self.rfile.readline(65536).strip()
                try:
                    size = int(size_line.split(b";")[0], 16)
                except ValueError:
                    break
                if size == 0:
                    while self.rfile.readline(65536) not in (b"\r\n", b"\n", b""):
                        pass
                    break
                chunks.append(self.rfile.read(size))
                self.rfile.readline(65536)  # trailing CRLF
            return b"".join(chunks)
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else b"{}"

    def read_json(self):
        raw = self.read_body()
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None

    # -- routes ----------------------------------------------------------
    def do_GET(self):
        if not self.gate():
            return
        if self.path == "/v1/models":
            data = [{
                "id": model_id,
                "object": "model",
                "created": 1700000000,
                "owned_by": "mockclient-lane",
            } for model_id in MODELS]
            self.send_json(200, {"object": "list", "data": data})
        else:
            self.send_json(404, error_body("not found", "invalid_request_error"))

    def do_POST(self):
        if not self.gate():
            return
        if self.path != "/v1/chat/completions":
            self.send_json(404, error_body("not found", "invalid_request_error"))
            return
        payload = self.read_json()
        if payload is None:
            self.send_json(400, error_body("invalid JSON body",
                                           "invalid_request_error"))
            return
        model = payload.get("model", "")
        if model not in MODELS:
            self.send_json(404, error_body("model '%s' not found" % model,
                                           "invalid_request_error",
                                           code="model_not_found"))
            return

        prompt = extract_prompt(payload.get("messages"))
        content, digest = answer_for(model, prompt)
        completion_id = "chatcmpl-lane-" + digest[:12]
        created = int(time.time())
        fingerprint = MODELS[model]

        if payload.get("stream"):
            self.stream_completion(completion_id, created, model,
                                   fingerprint, content)
        else:
            prompt_tokens = max(1, len(prompt.split()))
            completion_tokens = max(1, len(content.split()))
            self.send_json(200, {
                "id": completion_id,
                "object": "chat.completion",
                "created": created,
                "model": model,
                "system_fingerprint": fingerprint,
                "choices": [{
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }],
                "usage": {
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": prompt_tokens + completion_tokens,
                },
            })

    def stream_completion(self, completion_id, created, model,
                          fingerprint, content):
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
                "system_fingerprint": fingerprint,
                "choices": [{
                    "index": 0,
                    "delta": delta,
                    "finish_reason": finish_reason,
                }],
            }
            return ("data: " + json.dumps(payload) + "\n\n").encode("utf-8")

        self.wfile.write(chunk({"role": "assistant", "content": ""}))
        words = content.split(" ")
        for i in range(0, len(words), 4):
            self.wfile.write(chunk({"content": " ".join(words[i:i + 4]) +
                                    (" " if i + 4 < len(words) else "")}))
        self.wfile.write(chunk({}, finish_reason="stop"))
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


def main():
    parser = argparse.ArgumentParser(description="MockClient lane server")
    parser.add_argument("--port", type=int, default=18771,
                        help="port to listen on (default: 18771)")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), LaneHandler)
    print("lane server listening on http://127.0.0.1:%d/v1" % args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()

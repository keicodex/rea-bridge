#!/usr/bin/env python3
"""Mock web chat service for rea-bridge practice missions.

A deliberately non-OpenAI-shaped web chat backend with cookie login,
a model list, and a chat endpoint. In signed mode, chat requests must
carry an HMAC-SHA256 signature, recovered-from-capture style.

Standard library only. Run:
    python3 mock_webchat.py [--port 18751] [--mode honest|signed]
                            [--signing-secret mock-signing-secret]
"""

import argparse
import hashlib
import hmac
import json
import secrets
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODELS = [
    {"id": "mock-echo-1", "name": "Mock Echo 1"},
    {"id": "mock-verse-2", "name": "Mock Verse 2"},
]
MODEL_IDS = {m["id"] for m in MODELS}

# Word bank for deterministic pseudo-replies.
WORDS = [
    "signal", "harbor", "velvet", "orbit", "copper", "meadow", "cipher",
    "lantern", "quartz", "willow", "ember", "drift", "mosaic", "harvest",
    "piston", "sable", "tundra", "violet", "anchor", "breeze", "cobalt",
    "delta", "fable", "glacier", "heron", "inkwell", "juniper", "keel",
    "lagoon", "marble", "nectar", "onyx", "prairie", "quiver", "ridge",
    "saffron", "timber", "umber", "vault", "walnut", "yonder", "zephyr",
    "atlas", "birch", "cinder", "dune", "elm", "flint", "grove",
]

SESSIONS = set()

INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>Mock Web Chat</title></head>
<body>
<h1>Mock Web Chat</h1>
<p>A practice target. It speaks its own JSON dialect, not OpenAI's.</p>
<form id="login" method="post" action="/login">
  <label>Username <input name="username" type="text"></label>
  <label>Password <input name="password" type="password"></label>
  <button type="submit">Log in</button>
</form>
<p>Demo hint: any non-empty credentials work, e.g. demo/demo.</p>
<h2>API endpoints</h2>
<ul>
  <li>POST /login - JSON {username, password}; sets a session cookie</li>
  <li>GET /api/models - list available models (login required)</li>
  <li>POST /api/chat - JSON {model, messages, stream} (login required)</li>
</ul>
</body>
</html>
"""


def last_user_content(messages):
    for msg in reversed(messages or []):
        if isinstance(msg, dict) and msg.get("role") == "user":
            return str(msg.get("content", ""))
    return ""


def generate_text(model, prompt):
    """Deterministic ~15-word pseudo-reply derived from model + prompt."""
    digest = hashlib.sha256(f"{model}\n{prompt}".encode("utf-8")).digest()
    words = []
    for i in range(12):
        words.append(WORDS[digest[i] % len(WORDS)])
    echo = " ".join(prompt.split()[:3]) if prompt.split() else "silence"
    return f"{model} replies to {echo}: {' '.join(words)} and the pattern holds."


def canonical_string(model, last_user, timestamp):
    return f"{model}\n{last_user}\n{timestamp}"


class Handler(BaseHTTPRequestHandler):
    server_version = "MockWebChat/1.0"

    # -- helpers ---------------------------------------------------------
    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def send_json(self, status, payload, extra_headers=None):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        for key, value in (extra_headers or []):
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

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

    def session_ok(self):
        cookie = self.headers.get("Cookie") or ""
        for part in cookie.split(";"):
            name, _, value = part.strip().partition("=")
            if name == "session" and value in SESSIONS:
                return True
        return False

    def require_auth(self):
        if self.session_ok():
            return True
        self.send_json(401, {"error": "login required"})
        return False

    def check_signature(self, model, messages):
        timestamp = self.headers.get("X-Timestamp") or ""
        signature = self.headers.get("X-Signature") or ""
        try:
            ts = int(timestamp)
        except ValueError:
            return False
        if abs(int(time.time()) - ts) > 300:
            return False
        msg = canonical_string(model, last_user_content(messages), timestamp)
        expected = hmac.new(
            self.server.signing_secret.encode("utf-8"),
            msg.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    # -- routes ----------------------------------------------------------
    def do_GET(self):
        if self.path == "/":
            body = INDEX_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/models":
            if self.require_auth():
                self.send_json(200, {"models": MODELS})
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path == "/login":
            self.handle_login()
        elif self.path == "/api/chat":
            self.handle_chat()
        else:
            self.send_json(404, {"error": "not found"})

    def handle_login(self):
        data = self.read_json()
        if data is None:
            self.send_json(400, {"error": "invalid JSON"})
            return
        username = str(data.get("username") or "").strip()
        password = str(data.get("password") or "").strip()
        if not username or not password:
            self.send_json(400, {"error": "username and password required"})
            return
        token = secrets.token_hex(16)
        SESSIONS.add(token)
        self.send_json(
            200,
            {"ok": True},
            extra_headers=[("Set-Cookie", f"session={token}; HttpOnly; Path=/")],
        )

    def handle_chat(self):
        if not self.require_auth():
            return
        data = self.read_json()
        if data is None:
            self.send_json(400, {"error": "invalid JSON"})
            return
        model = data.get("model")
        messages = data.get("messages") or []
        if model not in MODEL_IDS:
            self.send_json(404, {"error": "unknown model"})
            return
        if self.server.mode == "signed" and not self.check_signature(model, messages):
            self.send_json(403, {"error": "bad signature"})
            return
        text = generate_text(model, last_user_content(messages))
        if data.get("stream"):
            self.send_stream(text)
        else:
            tokens = len(text.split())
            self.send_json(200, {"model_id": model, "text": text,
                                 "usage": {"tokens": tokens}})

    def send_stream(self, text):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        for word in text.split(" "):
            line = "data: " + json.dumps({"token": word + " "}) + "\n\n"
            self.wfile.write(line.encode("utf-8"))
            self.wfile.flush()
        self.wfile.write(b'data: {"done": true}\n\n')
        self.wfile.flush()


def main():
    parser = argparse.ArgumentParser(description="Mock web chat practice target")
    parser.add_argument("--port", type=int, default=18751)
    parser.add_argument("--mode", choices=["honest", "signed"], default="honest")
    parser.add_argument("--signing-secret", default="mock-signing-secret")
    args = parser.parse_args()

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.mode = args.mode
    server.signing_secret = args.signing_secret
    print(f"mock-webchat listening on http://127.0.0.1:{args.port} "
          f"(mode={args.mode})", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()

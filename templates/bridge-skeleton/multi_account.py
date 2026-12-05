#!/usr/bin/env python3
"""multi_account.py — multi-account bridge skeleton (stdlib only).

The pooled sibling of bridge.py. Use bridge.py when you have one upstream
account. Use this when you operate a POOL of accounts against the same class
of upstream and one process per account stops scaling: fifty single-account
bridge processes idle at gigabytes of interpreter overhead, while one process
serving every account from per-slot config costs a few dozen megabytes and
behaves identically under probes.

One process binds one port per slot. Each slot has its own upstream base
URL, its own bridge key (what your router presents), and its own upstream
credential. Slots stay independent failure units: a dead slot's credential
fails on its own port and nowhere else, and the router in front keeps
failover exactly as if each slot were its own process — because from the
router's side, it is.

Configuration is a JSON slots file (env SLOTS_FILE, default: slots.json
next to this script):

    [
      {
        "name": "acct-1",
        "port": 18771,
        "bridge_key": "key-your-router-presents-for-slot-1",
        "upstream_base_url": "http://127.0.0.1:9000/v1",
        "credential_file": "slots/acct-1.credential",
        "models": ["lane-flash-1", "lane-pro-2"]
      },
      {
        "name": "acct-2",
        "port": 18772,
        "bridge_key": "key-your-router-presents-for-slot-2",
        "upstream_base_url": "http://127.0.0.1:9000/v1",
        "upstream_api_key": "a-static-upstream-key"
      }
    ]

Per-slot fields:
  name              Label used in log lines. Required.
  port              Port this slot listens on. Required, unique.
  bridge_key        Optional. If set, /v1/* on this slot requires
                    "Authorization: Bearer <bridge_key>".
  upstream_base_url Upstream base URL including version prefix. Required.
  credential_file   Optional path to a file whose trimmed contents are the
                    upstream Bearer key. RE-READ ON EVERY REQUEST, so
                    rotating a slot's credential is a file swap with no
                    restart — the property that makes pooled re-minting
                    cheap. Wins over upstream_api_key when both are set.
  upstream_api_key  Optional static upstream Bearer key (used when no
                    credential_file is set).
  upstream_headers  Optional JSON object of extra static upstream headers.
  models            Optional fallback model ids for /v1/models, used only
                    when the upstream call fails (same rule as bridge.py).

The three adapt points from bridge.py — adapt_request, adapt_response,
adapt_stream_line — are shared by all slots: a pool is one upstream class,
so its shape translation is one shape translation. If one account's
upstream genuinely differs in shape, it does not belong in this pool; give
it its own bridge.py instance.

Run it:  SLOTS_FILE=slots.json python3 multi_account.py
Then verify EACH SLOT like any other bridge (a pool is not done until the
verifier passes per slot):
  python3 ../../tools/verify_bridge.py --base-url http://127.0.0.1:18771 \
      --api-key <slot bridge_key> --models <model-a>,<model-b>
Requires Python 3.10+. Standard library only; no third-party packages.
"""

import json
import os
import sys
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SLOTS_FILE = os.environ.get(
    "SLOTS_FILE",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "slots.json"),
)
UPSTREAM_TIMEOUT = float(os.environ.get("UPSTREAM_TIMEOUT", "120"))


# --- Adaptation points: shared by every slot (see bridge.py) --------------

def adapt_request(payload):
    return payload


def adapt_response(obj):
    return obj


def adapt_stream_line(line):
    return line


# --- Slot plumbing ----------------------------------------------------------

def load_slots(path):
    with open(path, "r", encoding="utf-8") as fh:
        slots = json.load(fh)
    if not isinstance(slots, list) or not slots:
        raise ValueError("slots file must be a non-empty JSON list")
    seen_ports = set()
    for slot in slots:
        for field in ("name", "port", "upstream_base_url"):
            if field not in slot:
                raise ValueError(f"slot missing required field {field!r}: {slot!r}")
        if slot["port"] in seen_ports:
            raise ValueError(f"duplicate slot port: {slot['port']}")
        seen_ports.add(slot["port"])
        slot.setdefault("upstream_headers", {})
        slot.setdefault("models", [])
    return slots


def slot_upstream_key(slot):
    """The upstream Bearer key for this request. A credential_file is
    re-read on every call so a credential rotation is a file swap with
    no restart; a missing/unreadable file falls back to the static key."""
    path = slot.get("credential_file")
    if path:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                key = fh.read().strip()
            if key:
                return key
        except OSError:
            pass
    return slot.get("upstream_api_key", "")


def slot_headers(slot):
    headers = {"Content-Type": "application/json"}
    key = slot_upstream_key(slot)
    if key:
        headers["Authorization"] = f"Bearer {key}"
    headers.update(
        {str(k): str(v) for k, v in slot.get("upstream_headers", {}).items()}
    )
    return headers


def open_slot_upstream(slot, method, path, body=None):
    url = slot["upstream_base_url"].rstrip("/") + path
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers=slot_headers(slot), method=method
    )
    return urllib.request.urlopen(req, timeout=UPSTREAM_TIMEOUT)


def error_body(message, err_type="bridge_error"):
    return {"error": {"message": message, "type": err_type}}


def synthesized_models(slot):
    return {
        "object": "list",
        "data": [
            {"id": model, "object": "model", "owned_by": "upstream"}
            for model in slot["models"]
        ],
    }


# --- HTTP handler (one instance per slot, config bound by factory) ---------

def make_handler(slot):
    class SlotHandler(BaseHTTPRequestHandler):
        server_version = "rea-bridge-skeleton-multi/1.0"
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            sys.stderr.write(
                "bridge[%s]: %s %s\n" % (slot["name"], self.command, self.path)
            )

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
            bridge_key = slot.get("bridge_key", "")
            if not bridge_key:
                return True
            return self.headers.get("Authorization", "") == f"Bearer {bridge_key}"

        def read_json_body(self):
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            if not raw:
                return {}
            return json.loads(raw.decode("utf-8"))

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

        def handle_models(self):
            try:
                with open_slot_upstream(slot, "GET", "/models") as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                return self.send_json(200, payload)
            except urllib.error.HTTPError as exc:
                if slot["models"]:
                    return self.send_json(200, synthesized_models(slot))
                body = exc.read().decode("utf-8", "replace")
                try:
                    return self.send_json(exc.code, json.loads(body))
                except ValueError:
                    return self.send_error_json(
                        exc.code, f"Upstream error: {body[:200]}", "upstream_error"
                    )
            except (urllib.error.URLError, OSError) as exc:
                if slot["models"]:
                    return self.send_json(200, synthesized_models(slot))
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
                with open_slot_upstream(
                    slot, "POST", "/chat/completions", payload
                ) as resp:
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
                resp = open_slot_upstream(slot, "POST", "/chat/completions", payload)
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

    return SlotHandler


def main():
    try:
        slots = load_slots(SLOTS_FILE)
    except (OSError, ValueError) as exc:
        print(f"bridge: cannot load slots from {SLOTS_FILE}: {exc}", file=sys.stderr)
        sys.exit(1)
    servers = []
    for slot in slots:
        server = ThreadingHTTPServer(
            ("127.0.0.1", slot["port"]), make_handler(slot)
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        servers.append(server)
        print(
            f"bridge[{slot['name']}]: listening on 127.0.0.1:{slot['port']}, "
            f"upstream {slot['upstream_base_url']}",
            file=sys.stderr,
        )
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        for server in servers:
            server.shutdown()


if __name__ == "__main__":
    main()

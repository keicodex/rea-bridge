#!/usr/bin/env python3
"""Tests for the reference workbench bridge (bridge.py).

The bridge is the reference solution for the starter-kit missions, so
its documented behavior must hold exactly: the optional Bearer gate on
/v1/*, model validation, OpenAI-shaped translations, upstream error
pass-through, the 401 re-login retry, signed-mode request signing, and
SSE reassembly for streaming calls.

Standard library only. Run from the repo root:

    python3 -m unittest discover -s starter-kit/workbench/bridge -v
"""
import importlib.util
import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BRIDGE_DIR = os.path.dirname(os.path.abspath(__file__))


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bridge = load_module("workbench_bridge", os.path.join(BRIDGE_DIR, "bridge.py"))
mock_webchat = load_module(
    "mock_webchat_for_bridge",
    os.path.join(BRIDGE_DIR, "..", "..", "playground", "mock-webchat",
                 "mock_webchat.py"))


class RunningServer:
    """Run a handler class in-process on an ephemeral port."""

    def __init__(self, handler, **attrs):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        for key, value in attrs.items():
            setattr(self.server, key, value)
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       daemon=True)

    @property
    def base_url(self):
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()


def request(base_url, method, path, body=None, headers=None, raw=None):
    data = raw if raw is not None else (
        json.dumps(body).encode("utf-8") if body is not None else None)
    req = urllib.request.Request(base_url + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.headers, resp.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        return err.code, err.headers, err.read().decode("utf-8")


def request_json(base_url, method, path, body=None, headers=None, raw=None):
    status, headers, text = request(base_url, method, path, body, headers, raw)
    return status, headers, json.loads(text)


class ParseBodyTests(unittest.TestCase):
    def test_json_object_passes_through(self):
        self.assertEqual(bridge._parse_body(b'{"error": "down"}'),
                         {"error": "down"})

    def test_non_object_json_is_wrapped(self):
        self.assertEqual(bridge._parse_body(b'[1, 2]'), {"data": [1, 2]})
        self.assertEqual(bridge._parse_body(b'"oops"'), {"data": "oops"})
        self.assertEqual(bridge._parse_body(b'42'), {"data": 42})

    def test_non_json_becomes_error_text_truncated(self):
        body = bridge._parse_body(b"x" * 900)
        self.assertEqual(body, {"error": "x" * 500})

    def test_invalid_utf8_does_not_raise(self):
        body = bridge._parse_body(b"\xff\xfe not json")
        self.assertIn("error", body)
        self.assertIn("not json", body["error"])

    def test_upstream_error_carries_status_and_body(self):
        err = bridge.UpstreamError(503, {"error": "down"})
        self.assertEqual(err.status, 503)
        self.assertEqual(err.body, {"error": "down"})
        self.assertIn("503", str(err))


class BridgeIntegrationTests(unittest.TestCase):
    """Bridge in front of the real mock web chat, both in-process."""

    def setUp(self):
        self._saved = (bridge.BASE_URL, bridge.BRIDGE_API_KEY,
                       bridge.SIGNING_SECRET, bridge._session_cookie)
        self.addCleanup(self._restore)
        bridge.BRIDGE_API_KEY = ""
        bridge.SIGNING_SECRET = ""
        bridge._session_cookie = None

    def _restore(self):
        (bridge.BASE_URL, bridge.BRIDGE_API_KEY,
         bridge.SIGNING_SECRET, bridge._session_cookie) = self._saved

    def start(self, mode="honest", secret="mock-signing-secret"):
        upstream = RunningServer(mock_webchat.Handler, mode=mode,
                                 signing_secret=secret)
        self.addCleanup(upstream.__exit__)
        upstream.__enter__()
        bridge.BASE_URL = upstream.base_url
        front = RunningServer(bridge.Handler)
        self.addCleanup(front.__exit__)
        front.__enter__()
        return front.base_url

    def chat(self, base_url, model="mock-echo-1", prompt="ping the harbor",
             headers=None, **extra):
        body = {"model": model,
                "messages": [{"role": "user", "content": prompt}], **extra}
        return request_json(base_url, "POST", "/v1/chat/completions",
                            body, headers)

    def test_models_translated_to_openai_list(self):
        base = self.start()
        status, _, body = request_json(base, "GET", "/v1/models")
        self.assertEqual(status, 200)
        self.assertEqual(body["object"], "list")
        self.assertEqual([m["id"] for m in body["data"]],
                         ["mock-echo-1", "mock-verse-2"])
        for model in body["data"]:
            self.assertEqual(model["object"], "model")
            self.assertEqual(model["owned_by"], "mock-webchat")
            self.assertIsInstance(model["created"], int)

    def test_auth_gate_when_key_set(self):
        base = self.start()
        bridge.BRIDGE_API_KEY = "mission-key"
        status, _, body = request_json(base, "GET", "/v1/models")
        self.assertEqual(status, 401)
        self.assertEqual(body["error"]["type"], "bridge_error")
        self.assertEqual(body["error"]["code"], 401)

        status, _, _ = request_json(
            base, "GET", "/v1/models",
            headers={"Authorization": "Bearer wrong-key"})
        self.assertEqual(status, 401)

        status, _, _ = self.chat(base)  # chat is gated too
        self.assertEqual(status, 401)

        status, _, body = request_json(
            base, "GET", "/v1/models",
            headers={"Authorization": "Bearer mission-key"})
        self.assertEqual(status, 200)
        self.assertEqual(len(body["data"]), 2)

    def test_open_when_no_key_configured(self):
        base = self.start()
        status, _, _ = self.chat(base)
        self.assertEqual(status, 200)

    def test_chat_completion_shape_and_usage(self):
        base = self.start()
        status, _, body = self.chat(base)
        self.assertEqual(status, 200)
        self.assertEqual(body["object"], "chat.completion")
        self.assertEqual(body["model"], "mock-echo-1")  # served == requested
        choice = body["choices"][0]
        self.assertEqual(choice["message"]["role"], "assistant")
        self.assertIn("ping the harbor", choice["message"]["content"])
        self.assertEqual(choice["finish_reason"], "stop")
        usage = body["usage"]
        self.assertEqual(usage["total_tokens"],
                         usage["prompt_tokens"] + usage["completion_tokens"])
        self.assertGreater(usage["completion_tokens"], 0)

    def test_unknown_model_404_and_invalid_json_400(self):
        base = self.start()
        status, _, body = self.chat(base, model="mock-nope-9")
        self.assertEqual(status, 404)
        self.assertIn("mock-nope-9", body["error"]["message"])

        status, _, body = request_json(base, "POST", "/v1/chat/completions",
                                       raw=b"{not json")
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["type"], "bridge_error")

        status, _, _ = request_json(base, "GET", "/nope")
        self.assertEqual(status, 404)

    def test_streaming_reassembles_to_non_streaming_content(self):
        base = self.start()
        _, _, plain = self.chat(base, prompt="stream this please")
        body = {"model": "mock-echo-1", "stream": True,
                "messages": [{"role": "user",
                              "content": "stream this please"}]}
        status, headers, text = request(base, "POST", "/v1/chat/completions",
                                        body)
        self.assertEqual(status, 200)
        self.assertIn("text/event-stream", headers.get("Content-Type", ""))
        chunks = [json.loads(line[6:]) for line in text.splitlines()
                  if line.startswith("data: ") and "[DONE]" not in line]
        self.assertTrue(text.rstrip().endswith("data: [DONE]"))
        self.assertEqual(chunks[0]["choices"][0]["delta"].get("role"),
                         "assistant")
        streamed = "".join(c["choices"][0]["delta"].get("content", "")
                           for c in chunks)
        # Upstream tokens carry their trailing space; the non-streaming
        # text is the same content without the final one.
        self.assertEqual(streamed.rstrip(),
                         plain["choices"][0]["message"]["content"])
        self.assertEqual(chunks[-1]["choices"][0]["finish_reason"], "stop")
        self.assertTrue(all(c["model"] == "mock-echo-1" for c in chunks))

    def test_signed_mode_signs_upstream_requests(self):
        base = self.start(mode="signed", secret="test-secret")
        bridge.SIGNING_SECRET = "test-secret"
        status, _, body = self.chat(base, model="mock-verse-2",
                                    prompt="sign me")
        self.assertEqual(status, 200)
        self.assertEqual(body["model"], "mock-verse-2")

    def test_wrong_signing_secret_maps_upstream_403(self):
        base = self.start(mode="signed", secret="test-secret")
        bridge.SIGNING_SECRET = "wrong-secret"
        status, _, _ = self.chat(base, model="mock-verse-2", prompt="sign me")
        self.assertEqual(status, 403)


class StubUpstream:
    """Configurable stub: /login sets a cookie; /api/models is scripted."""

    def __init__(self, models_script):
        # models_script: list of (status, body_bytes) consumed in order;
        # the last entry repeats.
        self.models_script = list(models_script)
        self.logins = 0
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, status, raw, headers=None):
                self.send_response(status)
                for key, value in (headers or {}).items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                self.rfile.read(length)
                if self.path == "/login":
                    outer.logins += 1
                    self._send(200, b'{"ok": true}',
                               {"Set-Cookie": "session=stub; Path=/"})
                else:
                    self._send(404, b'{"error": "not found"}')

            def do_GET(self):
                if self.path == "/api/models":
                    if len(outer.models_script) > 1:
                        status, raw = outer.models_script.pop(0)
                    else:
                        status, raw = outer.models_script[0]
                    self._send(status, raw)
                else:
                    self._send(404, b'{"error": "not found"}')

        self.handler = Handler


class UpstreamErrorMappingTests(unittest.TestCase):
    def setUp(self):
        self._saved = (bridge.BASE_URL, bridge.BRIDGE_API_KEY,
                       bridge.SIGNING_SECRET, bridge._session_cookie)
        self.addCleanup(self._restore)
        bridge.BRIDGE_API_KEY = ""
        bridge.SIGNING_SECRET = ""
        bridge._session_cookie = None

    def _restore(self):
        (bridge.BASE_URL, bridge.BRIDGE_API_KEY,
         bridge.SIGNING_SECRET, bridge._session_cookie) = self._saved

    def start(self, stub):
        upstream = RunningServer(stub.handler)
        self.addCleanup(upstream.__exit__)
        upstream.__enter__()
        bridge.BASE_URL = upstream.base_url
        front = RunningServer(bridge.Handler)
        self.addCleanup(front.__exit__)
        front.__enter__()
        return front.base_url

    def test_upstream_error_status_and_body_pass_through(self):
        stub = StubUpstream([(503, b'{"error": "upstream down"}')])
        base = self.start(stub)
        status, _, body = request_json(base, "GET", "/v1/models")
        self.assertEqual(status, 503)
        self.assertEqual(body, {"error": "upstream down"})

    def test_non_json_upstream_error_is_wrapped(self):
        stub = StubUpstream([(502, b"bad gateway, plain text")])
        base = self.start(stub)
        status, _, body = request_json(base, "GET", "/v1/models")
        self.assertEqual(status, 502)
        self.assertEqual(body, {"error": "bad gateway, plain text"})

    def test_401_triggers_one_relogin_and_retry(self):
        ok = json.dumps({"models": [{"id": "mock-echo-1"}]}).encode()
        stub = StubUpstream([(401, b'{"error": "session expired"}'),
                             (200, ok)])
        base = self.start(stub)
        status, _, body = request_json(base, "GET", "/v1/models")
        self.assertEqual(status, 200)
        self.assertEqual([m["id"] for m in body["data"]], ["mock-echo-1"])
        self.assertEqual(stub.logins, 2)  # initial login + one re-login

    def test_second_401_is_not_retried_again(self):
        stub = StubUpstream([(401, b'{"error": "session expired"}')])
        base = self.start(stub)
        status, _, body = request_json(base, "GET", "/v1/models")
        self.assertEqual(status, 401)
        self.assertEqual(body, {"error": "session expired"})
        self.assertEqual(stub.logins, 2)  # exactly one retry


if __name__ == "__main__":
    unittest.main()

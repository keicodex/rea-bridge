#!/usr/bin/env python3
"""Tests for the starter-kit playground mock servers.

The playground is the ground truth for the practice missions, so its
gates must behave exactly as documented: the lane server rejects
requests without the recovered client headers, and the web chat
enforces login (and, in signed mode, the HMAC signature).

Standard library only. Run from the repo root:

    python3 -m unittest discover -s starter-kit/playground -v
"""
import hashlib
import hmac
import importlib.util
import json
import os
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

PLAYGROUND_DIR = os.path.dirname(os.path.abspath(__file__))


def load_module(name, *parts):
    path = os.path.join(PLAYGROUND_DIR, *parts)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


lane_server = load_module("lane_server", "mock-client-app", "lane_server.py")
mock_webchat = load_module("mock_webchat", "mock-webchat", "mock_webchat.py")

LANE_HEADERS = dict(lane_server.REQUIRED_HEADERS)


class RunningServer:
    """Run a handler class in-process on an ephemeral port."""

    def __init__(self, handler, **attrs):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        for key, value in attrs.items():
            setattr(self.server, key, value)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def base_url(self):
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()


def request(base_url, method, path, body=None, headers=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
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


def request_json(base_url, method, path, body=None, headers=None):
    status, headers, text = request(base_url, method, path, body, headers)
    return status, headers, json.loads(text)


class LaneServerTests(unittest.TestCase):
    def setUp(self):
        self.ctx = RunningServer(lane_server.LaneHandler)
        self.srv = self.ctx.__enter__()
        self.addCleanup(self.ctx.__exit__)

    def chat(self, model="lane-flash-1", prompt="hello lane", headers=LANE_HEADERS, **extra):
        body = {"model": model,
                "messages": [{"role": "user", "content": prompt}], **extra}
        return request_json(self.srv.base_url, "POST", "/v1/chat/completions",
                            body, headers)

    def test_models_requires_client_headers(self):
        status, _, body = request_json(self.srv.base_url, "GET", "/v1/models")
        self.assertEqual(status, 403)
        self.assertEqual(body["error"]["type"], "forbidden")

    def test_models_with_headers_lists_lane_models(self):
        status, _, body = request_json(self.srv.base_url, "GET", "/v1/models",
                                       headers=LANE_HEADERS)
        self.assertEqual(status, 200)
        self.assertEqual([m["id"] for m in body["data"]],
                         ["lane-flash-1", "lane-pro-2"])

    def test_wrong_header_value_rejected(self):
        bad = dict(LANE_HEADERS, **{"X-Lane-Version": "6"})
        status, _, _ = self.chat(headers=bad)
        self.assertEqual(status, 403)

    def test_chat_completion_shape_and_fingerprint(self):
        status, _, body = self.chat(model="lane-pro-2")
        self.assertEqual(status, 200)
        self.assertEqual(body["model"], "lane-pro-2")
        self.assertEqual(body["system_fingerprint"], "fp-lane-pro")
        self.assertEqual(body["choices"][0]["finish_reason"], "stop")
        self.assertIn("hello lane", body["choices"][0]["message"]["content"])
        usage = body["usage"]
        self.assertEqual(usage["total_tokens"],
                         usage["prompt_tokens"] + usage["completion_tokens"])

    def test_chat_is_deterministic_per_model_and_prompt(self):
        _, _, first = self.chat()
        _, _, second = self.chat()
        _, _, other_model = self.chat(model="lane-pro-2")
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(first["choices"][0]["message"]["content"],
                         second["choices"][0]["message"]["content"])
        self.assertNotEqual(first["id"], other_model["id"])

    def test_unknown_model_is_model_not_found(self):
        status, _, body = self.chat(model="lane-nope-9")
        self.assertEqual(status, 404)
        self.assertEqual(body["error"]["code"], "model_not_found")

    def test_streaming_reassembles_to_non_streaming_content(self):
        _, _, plain = self.chat(prompt="stream this please")
        body = {"model": "lane-flash-1", "stream": True,
                "messages": [{"role": "user", "content": "stream this please"}]}
        status, headers, text = request(self.srv.base_url, "POST",
                                        "/v1/chat/completions", body, LANE_HEADERS)
        self.assertEqual(status, 200)
        self.assertIn("text/event-stream", headers.get("Content-Type", ""))
        chunks = [json.loads(line[6:]) for line in text.splitlines()
                  if line.startswith("data: ") and "[DONE]" not in line]
        self.assertTrue(text.rstrip().endswith("data: [DONE]"))
        streamed = "".join(c["choices"][0]["delta"].get("content", "")
                           for c in chunks)
        self.assertEqual(streamed, plain["choices"][0]["message"]["content"])
        self.assertEqual(chunks[-1]["choices"][0]["finish_reason"], "stop")


class MockWebChatTests(unittest.TestCase):
    def run_server(self, mode="honest", secret="mock-signing-secret"):
        ctx = RunningServer(mock_webchat.Handler, mode=mode, signing_secret=secret)
        srv = ctx.__enter__()
        self.addCleanup(ctx.__exit__)
        return srv

    def login(self, srv):
        status, headers, body = request_json(
            srv.base_url, "POST", "/login",
            {"username": "demo", "password": "demo"})
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        cookie = headers.get("Set-Cookie", "").split(";")[0]
        self.assertTrue(cookie.startswith("session="))
        return {"Cookie": cookie}

    def test_models_and_chat_require_login(self):
        srv = self.run_server()
        status, _, _ = request_json(srv.base_url, "GET", "/api/models")
        self.assertEqual(status, 401)
        status, _, _ = request_json(srv.base_url, "POST", "/api/chat",
                                    {"model": "mock-echo-1", "messages": []})
        self.assertEqual(status, 401)

    def test_login_rejects_empty_credentials(self):
        srv = self.run_server()
        status, _, _ = request_json(srv.base_url, "POST", "/login",
                                    {"username": "", "password": ""})
        self.assertEqual(status, 400)

    def test_honest_chat_round_trip(self):
        srv = self.run_server()
        auth = self.login(srv)
        status, _, body = request_json(srv.base_url, "GET", "/api/models",
                                       headers=auth)
        self.assertEqual(status, 200)
        self.assertEqual([m["id"] for m in body["models"]],
                         ["mock-echo-1", "mock-verse-2"])
        payload = {"model": "mock-echo-1",
                   "messages": [{"role": "user", "content": "ping the harbor"}]}
        status, _, first = request_json(srv.base_url, "POST", "/api/chat",
                                        payload, auth)
        self.assertEqual(status, 200)
        self.assertEqual(first["model_id"], "mock-echo-1")
        self.assertIn("ping the harbor", first["text"])
        _, _, second = request_json(srv.base_url, "POST", "/api/chat",
                                    payload, auth)
        self.assertEqual(first["text"], second["text"])  # deterministic

    def test_unknown_model_404(self):
        srv = self.run_server()
        auth = self.login(srv)
        status, _, _ = request_json(srv.base_url, "POST", "/api/chat",
                                    {"model": "mock-nope-9", "messages": []}, auth)
        self.assertEqual(status, 404)

    def test_signed_mode_requires_valid_signature(self):
        srv = self.run_server(mode="signed", secret="test-secret")
        auth = self.login(srv)
        payload = {"model": "mock-verse-2",
                   "messages": [{"role": "user", "content": "sign me"}]}
        status, _, _ = request_json(srv.base_url, "POST", "/api/chat",
                                    payload, auth)
        self.assertEqual(status, 403)

        timestamp = str(int(time.time()))
        canonical = mock_webchat.canonical_string("mock-verse-2", "sign me", timestamp)
        signature = hmac.new(b"test-secret", canonical.encode("utf-8"),
                             hashlib.sha256).hexdigest()
        signed = dict(auth, **{"X-Timestamp": timestamp, "X-Signature": signature})
        status, _, body = request_json(srv.base_url, "POST", "/api/chat",
                                       payload, signed)
        self.assertEqual(status, 200)
        self.assertEqual(body["model_id"], "mock-verse-2")

        stale = str(int(time.time()) - 3600)
        canonical = mock_webchat.canonical_string("mock-verse-2", "sign me", stale)
        signature = hmac.new(b"test-secret", canonical.encode("utf-8"),
                             hashlib.sha256).hexdigest()
        expired = dict(auth, **{"X-Timestamp": stale, "X-Signature": signature})
        status, _, _ = request_json(srv.base_url, "POST", "/api/chat",
                                    payload, expired)
        self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()

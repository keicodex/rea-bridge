#!/usr/bin/env python3
"""Tests for the rea-bridge tools: the verifier must pass an honest endpoint
and catch both lying modes of the masking simulator.

Standard library only. Run from the repo root:

    python3 -m unittest discover -s tools -v
"""
import importlib.util
import os
import subprocess
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))


def load_module(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(TOOLS_DIR, name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


verify_bridge = load_module("verify_bridge")
masking_simulator = load_module("masking_simulator")

API_KEY = "sim-test-key"


class SimulatorServer:
    """Run the masking simulator in-process on an ephemeral port."""

    def __init__(self, mode):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), masking_simulator.Handler)
        self.server.sim_mode = mode
        self.server.sim_api_key = API_KEY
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


def run_verifier(base_url, models):
    proc = subprocess.run(
        [sys.executable, os.path.join(TOOLS_DIR, "verify_bridge.py"),
         "--base-url", base_url, "--api-key", API_KEY, "--models", models],
        capture_output=True, text=True, timeout=60,
    )
    return proc.returncode, proc.stdout


class VerifierUnitTests(unittest.TestCase):
    def test_chat_url(self):
        self.assertEqual(verify_bridge.chat_url("http://x:1"), "http://x:1/v1/chat/completions")
        self.assertEqual(verify_bridge.chat_url("http://x:1/"), "http://x:1/v1/chat/completions")
        self.assertEqual(verify_bridge.chat_url("http://x:1/v1"), "http://x:1/v1/chat/completions")
        self.assertEqual(verify_bridge.chat_url("http://x:1/v1/"), "http://x:1/v1/chat/completions")

    def test_model_matches(self):
        self.assertTrue(verify_bridge.model_matches("sim-alpha-1", "sim-alpha-1"))
        self.assertTrue(verify_bridge.model_matches("sim-alpha-1", "sim-alpha-1-20260101"))
        self.assertFalse(verify_bridge.model_matches("sim-alpha-1", "sim-beta-2"))
        self.assertFalse(verify_bridge.model_matches("sim-alpha-1", None))
        self.assertFalse(verify_bridge.model_matches("sim-alpha-1", 42))


class SimulatorUnitTests(unittest.TestCase):
    def test_resolve_serving(self):
        self.assertEqual(masking_simulator.resolve_serving("honest", "sim-beta-2"),
                         ("sim-beta-2", "sim-beta-2"))
        self.assertEqual(masking_simulator.resolve_serving("masking", "sim-beta-2"),
                         ("sim-alpha-1", "sim-beta-2"))
        self.assertEqual(masking_simulator.resolve_serving("slugswap", "sim-delta-4"),
                         ("sim-beta-2", "sim-beta-2"))
        self.assertEqual(masking_simulator.resolve_serving("slugswap", "sim-alpha-1"),
                         ("sim-alpha-1", "sim-alpha-1"))

    def test_listed_models(self):
        self.assertNotIn("sim-delta-4", masking_simulator.listed_models("honest"))
        self.assertIn("sim-delta-4", masking_simulator.listed_models("slugswap"))


class VerifierAgainstSimulatorTests(unittest.TestCase):
    def test_honest_passes(self):
        with SimulatorServer("honest") as sim:
            code, out = run_verifier(sim.base_url, "sim-alpha-1,sim-beta-2,sim-gamma-3")
        self.assertEqual(code, 0, out)
        self.assertIn("VERDICT: PASS", out)

    def test_masking_caught(self):
        with SimulatorServer("masking") as sim:
            code, out = run_verifier(sim.base_url, "sim-alpha-1,sim-beta-2")
        self.assertEqual(code, 1, out)
        self.assertIn("[FAIL] replay", out)
        self.assertIn("[FAIL] fingerprint", out)

    def test_slugswap_caught(self):
        with SimulatorServer("slugswap") as sim:
            code, out = run_verifier(sim.base_url, "sim-alpha-1,sim-delta-4")
        self.assertEqual(code, 1, out)
        self.assertIn("[FAIL] served-model", out)
        self.assertIn("served=sim-beta-2", out)

    def test_unreachable_endpoint_fails(self):
        code, out = run_verifier("http://127.0.0.1:9", "sim-alpha-1,sim-beta-2")
        self.assertEqual(code, 1, out)
        self.assertIn("VERDICT: FAIL", out)


if __name__ == "__main__":
    unittest.main()

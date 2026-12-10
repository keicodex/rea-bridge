#!/usr/bin/env python3
"""Verify an OpenAI-compatible endpoint is not masking one model as another.

Runs a small battery of probes and prints one line per check plus a verdict.
"""
import argparse
import json
import random
import sys
import urllib.error
import urllib.request
import uuid


def chat_url(base_url):
    base = base_url.rstrip("/")
    if base.endswith("/v1"):
        return base + "/chat/completions"
    return base + "/v1/chat/completions"


def post_chat(base_url, api_key, payload, timeout, raw=False):
    """Return (status, body_bytes). Status is None on network error; body holds the reason."""
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(chat_url(base_url), data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    if api_key is not None:
        req.add_header("Authorization", f"Bearer {api_key}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, exc.read()
        except Exception:
            return exc.code, b""
    except Exception as exc:
        return None, str(exc).encode("utf-8", "replace")


def parse_json(body):
    try:
        return json.loads(body.decode("utf-8"))
    except Exception:
        return None


def chat_payload(model, prompt, stream=False):
    return {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": stream}


def model_matches(requested, served):
    if not isinstance(served, str):
        return False
    return served == requested or served.startswith(requested + "-") or served.startswith(requested + "/")


def main():
    parser = argparse.ArgumentParser(description="Verify an OpenAI-compatible bridge for model masking.")
    parser.add_argument("--base-url", required=True, help="Base URL of the endpoint, e.g. http://127.0.0.1:18741")
    parser.add_argument("--api-key", default=None, help="API key for the endpoint under test")
    parser.add_argument("--models", required=True, help="Comma-separated model ids to probe (at least 1, designed for 2+)")
    parser.add_argument("--timeout", type=float, default=15, help="Per-request timeout in seconds (default 15)")
    args = parser.parse_args()

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    if not models:
        print("[FAIL] setup: no models given")
        print("VERDICT: FAIL (1 failing)")
        return 1

    results = []

    def record(status, name, evidence):
        results.append(status)
        print(f"[{status}] {name}: {evidence}", flush=True)

    # (a) auth-sanity
    garbage = "garbage-" + uuid.uuid4().hex[:12]
    status, body = post_chat(args.base_url, garbage, chat_payload(models[0], "auth sanity probe"), args.timeout)
    if status == 200:
        record("FAIL", "auth-sanity", "endpoint accepted a garbage key")
    elif status in (401, 403):
        record("PASS", "auth-sanity", f"garbage key rejected with HTTP {status}")
    elif status is None:
        record("FAIL", "auth-sanity", f"network error: {body.decode('utf-8', 'replace')[:80]}")
    else:
        record("FAIL", "auth-sanity", f"unexpected HTTP {status} for garbage key")

    # (b) served-model
    served_by_model = {}
    fingerprints = {}
    probe_error = None
    for model in models:
        nonce = uuid.uuid4().hex
        number = random.randint(1000, 9999)
        prompt = f"Verification probe {nonce}. Reply with one short sentence mentioning the number {number}."
        status, body = post_chat(args.base_url, args.api_key, chat_payload(model, prompt), args.timeout)
        if status is None:
            probe_error = f"network error for {model}: {body.decode('utf-8', 'replace')[:80]}"
            break
        if status != 200:
            probe_error = f"HTTP {status} for {model}"
            break
        parsed = parse_json(body)
        if parsed is None:
            probe_error = f"non-JSON response for {model}"
            break
        served_by_model[model] = parsed.get("model")
        if parsed.get("system_fingerprint") is not None:
            fingerprints[model] = parsed.get("system_fingerprint")
    if probe_error:
        record("FAIL", "served-model", probe_error)
    else:
        mismatches = [f"requested={m} served={served_by_model.get(m)}" for m in models if not model_matches(m, served_by_model.get(m))]
        if mismatches:
            record("FAIL", "served-model", "; ".join(mismatches))
        else:
            record("PASS", "served-model", "served model matches requested for " + ", ".join(models))

    # (c) replay
    if len(models) < 2:
        record("SKIP", "replay", "needs at least 2 models")
    else:
        prompt = f"Replay probe {uuid.uuid4().hex}. Reply with one short sentence about the weather."
        contents = {}
        replay_error = None
        for model in models:
            status, body = post_chat(args.base_url, args.api_key, chat_payload(model, prompt), args.timeout)
            if status is None:
                replay_error = f"network error for {model}"
                break
            if status != 200:
                replay_error = f"HTTP {status} for {model}"
                break
            parsed = parse_json(body)
            try:
                contents[model] = parsed["choices"][0]["message"]["content"]
            except Exception:
                replay_error = f"malformed response for {model}"
                break
        if replay_error:
            record("FAIL", "replay", replay_error)
        else:
            identical = [
                f"{a} and {b}"
                for i, a in enumerate(models)
                for b in models[i + 1:]
                if contents[a] == contents[b]
            ]
            if identical:
                record("FAIL", "replay", "byte-identical content across " + "; ".join(identical) + " (cache replay / masking)")
            else:
                record("PASS", "replay", "content differs across all " + str(len(models)) + " models")

    # (d) fingerprint
    if len(fingerprints) < 2:
        record("SKIP", "fingerprint", "system_fingerprint absent or present for fewer than 2 models")
    else:
        shared = [
            f"{a} and {b}"
            for i, a in enumerate(fingerprints)
            for b in list(fingerprints)[i + 1:]
            if fingerprints[a] == fingerprints[b]
        ]
        if shared:
            record("FAIL", "fingerprint", "identical system_fingerprint across " + "; ".join(shared))
        else:
            record("PASS", "fingerprint", "system_fingerprint differs across models")

    # (e) streaming
    status, body = post_chat(args.base_url, args.api_key, chat_payload(models[0], "Streaming probe. Reply with one short sentence.", stream=True), args.timeout)
    if status is None:
        record("FAIL", "streaming", f"network error: {body.decode('utf-8', 'replace')[:80]}")
    elif status != 200:
        record("FAIL", "streaming", f"HTTP {status}")
    else:
        text = body.decode("utf-8", "replace")
        has_delta = any(line.startswith("data:") and '"delta"' in line for line in text.splitlines())
        has_done = "data: [DONE]" in text
        if has_delta and has_done:
            record("PASS", "streaming", "received delta chunks and [DONE]")
        else:
            record("FAIL", "streaming", f"delta_chunks={has_delta} done_marker={has_done}")

    # (f) error-path
    bogus = "no-such-model-" + uuid.uuid4().hex[:8]
    status, body = post_chat(args.base_url, args.api_key, chat_payload(bogus, "error path probe"), args.timeout)
    if status == 200:
        record("FAIL", "error-path", "nonexistent model returned success")
    elif status is None:
        record("FAIL", "error-path", f"network error: {body.decode('utf-8', 'replace')[:80]}")
    elif 400 <= status < 500:
        record("PASS", "error-path", f"nonexistent model rejected with HTTP {status}")
    else:
        record("FAIL", "error-path", f"unexpected HTTP {status} for nonexistent model")

    failing = results.count("FAIL")
    if failing:
        print(f"VERDICT: FAIL ({failing} failing)")
        return 1
    print("VERDICT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())

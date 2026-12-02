# Mission 2 — Signed requests

## Goal

The target now rejects unsigned chat requests. Recover the signing
scheme from captured traffic, extend your Mission 1 bridge to sign
every upstream chat request, and pass the verifier again — this time
against a target that actively checks your work.

Skill: [web chat to OpenAI](../../skills/webchat-to-openai/SKILL.md) for
the signing pattern; the gate is
[bridge verification](../../skills/bridge-verification/SKILL.md).

## Setup

Stop the honest-mode mock and restart it in signed mode:

```bash
cd playground/mock-webchat
python3 mock_webchat.py --port 18751 --mode signed --signing-secret mock-signing-secret
```

## The recovered scheme

Analysis of captured traffic between a working client and this target
establishes the following ground truth:

- Signing applies to `POST /api/chat` only. Login and the model list
  are unsigned.
- Two headers are required: `X-Timestamp` and `X-Signature`.
- `X-Timestamp` is the current Unix time in seconds, as a decimal
  string. The server rejects timestamps more than ±300 seconds from
  its own clock.
- `X-Signature` is the hex-encoded HMAC-SHA256 of a canonical string,
  keyed with the signing secret.
- The canonical string is exactly three lines joined by `\n`, with no
  trailing newline — `<model>`, then `<last user message content>`,
  then `<timestamp>`. That is:
  `model + "\n" + last_user_content + "\n" + timestamp`, where
  `timestamp` is the exact string sent in `X-Timestamp`.

- Any missing, stale, or incorrect signature is answered with
  `403 {"error": "bad signature"}`.

The maintainer's ground-truth document for the target states the same
scheme: [playground/mock-webchat/README.md](../playground/mock-webchat/README.md).

## Task steps

1. **Confirm the wall.** Log in, then send a raw unsigned
   `POST /api/chat`. Observe the `403` and record it in
   `workbench/recon/`.
2. **Confirm the key.** With a short script, sign one request by hand
   using the scheme above and the secret `mock-signing-secret`. A
   `200` proves you have the canonical string exactly right — field
   order, separator, and timestamp format all matter.
3. **Extend your bridge.** When a signing secret is configured (the
   reference uses the `WEBCHAT_SIGNING_SECRET` environment variable),
   compute a fresh timestamp and signature for every upstream chat
   request and attach both headers.
4. **Verify.** Restart your bridge with signing configured and run the
   acceptance command below.

## Acceptance criteria

- [ ] A raw unsigned `POST /api/chat` to the signed-mode mock returns
      `403 {"error": "bad signature"}`.
- [ ] A hand-signed raw request returns `200`, proving the scheme
      before any bridge code changes.
- [ ] The verifier passes (exit 0, `PASS`) against your signing bridge:

```bash
python3 ../tools/verify_bridge.py --base-url http://127.0.0.1:18762 --api-key <BRIDGE_API_KEY> --models mock-echo-1,mock-verse-2
```

- [ ] With signing not configured, the same bridge still passes
      Mission 1 against the honest-mode mock.

## What you learned

- Signing schemes are recovered from evidence, not guessed: one
  captured valid request plus a candidate canonical layout is a
  testable hypothesis, and a `200` is the proof.
- Canonicalization is the fragile part — field selection, order,
  separators, and timestamp format must match byte for byte.
- A timestamp window makes signatures single-purpose: a captured
  signature cannot be replayed later, which is exactly why the next
  mission's replay check matters.

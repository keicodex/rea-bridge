# Mission 1 — Bridge a web chat

## Goal

Recon a small web chat service that speaks its own JSON dialect, then
build a bridge that exposes it as an OpenAI-compatible API. The bridge
is done when the verifier passes against it — not before.

Skills: [triage](../../skills/rea-bridge-triage/SKILL.md) first, then
[web chat to OpenAI](../../skills/webchat-to-openai/SKILL.md), and
[bridge verification](../../skills/bridge-verification/SKILL.md) for the gate.

## Setup

```bash
cd playground/mock-webchat
python3 mock_webchat.py --port 18751 --mode honest
```

Leave it running. Work in a second terminal from the starter-kit root.

## Task steps

1. **Recon the target.** With `curl` or a short script, find the login
   flow, the model list endpoint, and the chat endpoint. Note the exact
   request and response shapes, the auth mechanism, and how streaming
   works. Record everything in `workbench/recon/` — endpoint inventory,
   shapes, and the evidence for each claim.
2. **Classify it.** Run the triage skill's questions against your recon
   notes and write the verdict (target class, auth class, signing:
   none) into the same recon file.
3. **Build the bridge** in `workbench/bridge/`. Start from
   [../../templates/bridge-skeleton/bridge.py](../../templates/bridge-skeleton/bridge.py)
   or write your own. It must:
   - Log in upstream lazily and cache the session cookie.
   - Serve `GET /v1/models` in the OpenAI list shape, translated from
     the upstream model list.
   - Serve `POST /v1/chat/completions` for both mock models, in
     non-stream and `stream: true` forms, translated to and from the
     upstream dialect.
   - Reject an unknown model with a `404` JSON error.
4. **Verify.** Run the acceptance command below and fix what it flags
   until it passes.

A reference solution exists at `workbench/bridge/bridge.py` (see its
[README](../workbench/bridge/README.md)). Try the mission before
reading it — comparing your working bridge against it teaches more
than starting from it.

## Acceptance criteria

- [ ] Recon notes in `workbench/recon/` cover login, models, and chat,
      with request/response shapes.
- [ ] The bridge runs on `http://127.0.0.1:18762` against the honest-mode mock.
- [ ] The verifier passes (exit 0, `PASS`) against your bridge:

```bash
python3 ../tools/verify_bridge.py --base-url http://127.0.0.1:18762 --api-key <BRIDGE_API_KEY> --models mock-echo-1,mock-verse-2
```

Use the key you started the bridge with; drop `--api-key` if you set none.

- [ ] An unknown model requested through the bridge returns a `404`
      JSON error, not a crash or a silent fallback.

## What you learned

- A real target rarely speaks the shape you want to expose; translation
  — models, completions, streaming events, usage — is the bridge's job.
- Cookie-session auth can be held by the bridge so downstream callers
  only ever see a clean bearer-key API.
- "It responds" is not verification. Deterministic upstream replies let
  a verifier prove each model id reaches a distinct backend behavior.

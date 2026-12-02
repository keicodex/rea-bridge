# rea-bridge starter kit

A hands-on playground for learning to bridge a service's native chat
surface into an OpenAI-compatible API — and to verify, with evidence,
that the bridge (and the upstream) actually serves the models it claims
to serve. You work against local mock targets, build a real bridge, and
gate every claim on an executable verifier.

## Prerequisites

- Python 3.10 or newer. Everything here is standard library only;
  there is nothing to install.
- A terminal and an editor. That is the whole toolchain.

## Start in 5 minutes

Three commands, three terminals.

## Run the playground locally

Terminal 1 — the mock web chat target:

```bash
cd playground/mock-webchat
python3 mock_webchat.py --port 18751 --mode honest
```

## Run the reference bridge

Terminal 2 — an OpenAI-compatible bridge in front of the target:

```bash
cd workbench/bridge
BRIDGE_API_KEY=mission-key python3 bridge.py
```

## Verify the bridge

Terminal 3 — the verification gate:

```bash
python3 ../tools/verify_bridge.py --base-url http://127.0.0.1:18762 --api-key mission-key --models mock-echo-1,mock-verse-2
```

A passing run prints `PASS` and exits 0. Until it does, the bridge is
not done — that rule is the point of the kit. Agents: read
[AGENTS.md](AGENTS.md) before starting.

## Your first mission: bridge a web chat

Work the missions in order. Each one adds exactly one new difficulty.

| Mission | Goal |
| --- | --- |
| [Mission 1 — webchat](missions/mission-1-webchat.md) | Recon a cookie-login web chat and bridge it to OpenAI-compatible `/v1` endpoints until the verifier passes. |
| [Mission 2 — signed](missions/mission-2-signed.md) | Recover a request-signing scheme from captured traffic and extend your bridge to sign every chat request. |
| [Mission 3 — masking](missions/mission-3-masking.md) | Point the verifier at a target that claims one model and serves another, and produce an evidence-backed masking verdict. |

## Skills this kit teaches

- [Triage a bridge target](../skills/rea-bridge-triage/SKILL.md) — classify
  the surface before writing code.
- [Web chat to OpenAI-compatible API](../skills/webchat-to-openai/SKILL.md) —
  the pattern Mission 1 and Mission 2 build.
- [Bridge verification](../skills/bridge-verification/SKILL.md) — the
  checks behind the gate, including the masking verdict in Mission 3.

## Layout

- `playground/` — local mock targets, safe to probe.
- `missions/` — the three guided missions.
- `workbench/` — your recon notes, captures, and bridge code.

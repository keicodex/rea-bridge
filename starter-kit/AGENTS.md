# AGENTS.md — rea-bridge starter kit

Operating config for an agent working the starter-kit missions. Read
this first; it overrides generic habits where they conflict.

## Mission order

Work in this order, one phase at a time:

1. **Triage** — classify the target with
   [../skills/rea-bridge-triage/SKILL.md](../skills/rea-bridge-triage/SKILL.md).
   Write the inventory to `workbench/recon/` before touching code.
2. **Pattern skill** — load the skill that matches the target class.
   For a web chat, that is
   [../skills/webchat-to-openai/SKILL.md](../skills/webchat-to-openai/SKILL.md).
   Load only that skill and the one reference file the current phase
   needs.
3. **Build** — write the bridge in `workbench/bridge/`, starting from
   [../templates/bridge-skeleton/bridge.py](../templates/bridge-skeleton/bridge.py)
   when it fits.
4. **Verify** — run the verification gate below. No exceptions.

Missions, in order: [mission-1-webchat.md](missions/mission-1-webchat.md),
[mission-2-signed.md](missions/mission-2-signed.md),
[mission-3-masking.md](missions/mission-3-masking.md).

## The verification gate (mandatory)

A bridge is never "done" on your say-so. It is done when:

```bash
python3 ../tools/verify_bridge.py --base-url <bridge-url> --api-key <key> --models <id1,id2>
```

prints `PASS` and exits 0 — see
[../skills/bridge-verification/SKILL.md](../skills/bridge-verification/SKILL.md).
Report the verifier output verbatim in your summary. A failing check is
a finding to fix or to report, never a step to skip or soften.

## Rules

- Practice targets are local mocks. Everything in `playground/` runs on
  localhost and exists to be probed.
- With real services: your own accounts only, used within their terms.
  No account farming, no credential sharing, no bypassing a control you
  do not own the other side of.
- Never publish a live lane you depend on. A bridge that works is
  operational knowledge; keep endpoints, keys, and captures private.
- Captures live in `workbench/captures/`, mode 600, and never leave the
  machine.
- Secrets come from environment variables, never from files you commit
  and never from your own output.

## Token discipline

- Load only the reference file for the current phase. Do not read a
  whole skill tree "just in case".
- Prefer running a tool over reading prose about what the tool does.
  One verifier run settles arguments that pages of reasoning cannot.
- Keep notes in `workbench/recon/` terse: facts, shapes, evidence —
  not narration.

## Where things live

| Thing | Path |
| --- | --- |
| Skills | `../skills/` (triage, per-pattern skills, bridge-verification) |
| Tools | `../tools/` (`verify_bridge.py`, `masking_simulator.py`) |
| Datasets | `../data/` (masking cases and dead ends, JSONL) |
| Bridge template | `../templates/bridge-skeleton/` |
| Playground targets | `playground/` |
| Missions | `missions/` |
| Your work | `workbench/` (`recon/`, `captures/`, `bridge/`) |

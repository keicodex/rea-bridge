# Mission 3 — Detect a masking upstream

## Goal

Some upstreams claim to serve a model and quietly serve a cheaper one
instead — masking. In this mission there is nothing to build: the
target is an OpenAI-compatible API that masks, and your job is to
catch it with the verifier and produce an evidence-backed verdict.

Skill: [bridge verification](../../skills/bridge-verification/SKILL.md) —
read its masking section before running anything.

## Setup

Start the masking simulator from the starter-kit root:

```bash
python3 ../tools/masking_simulator.py --mode masking --port 18741 --api-key sim-key
```

Leave it running. It advertises more than one model; at least one of
them is not what it claims to be.

## Task steps

1. **Inventory the claim.** List the models the simulator advertises
   (`GET /v1/models` with the API key) and record the claim in
   `workbench/recon/`.
2. **Run the verifier against it**, exactly as you would against an
   honest bridge:

```bash
python3 ../tools/verify_bridge.py --base-url http://127.0.0.1:18741 --api-key sim-key --models <advertised model ids, comma-separated>
```

3. **Read the failures as evidence.** Identify which checks fired and
   what each one proves. The two that matter here:
   - **Replay check** — the same prompt sent to two different claimed
     models returns byte-identical replies, which distinct models do
     not produce.
   - **Fingerprint check** — a model's replies carry the behavioral
     fingerprint of a different model than the one named in the
     response.
4. **Write the finding** as one new line in the masking dataset (next
   section). A verdict without recorded evidence does not count.

## Acceptance criteria

- [ ] The verifier exits with code 1 against the masking simulator.
- [ ] Its output flags both the replay check and the fingerprint check.
- [ ] Your verdict names the claimed model, the model the evidence
      points to, and the checks that fired — in `workbench/recon/`.
- [ ] One new line in the dataset format below is added to
      [../../data/masking-cases.jsonl](../../data/masking-cases.jsonl).

## Recording the case

`../../data/masking-cases.jsonl` is JSON Lines: one JSON object per
line, one line per confirmed case, matching the existing entries.
Fields:

| Field | Meaning |
| --- | --- |
| `id` | Next case id in sequence, e.g. `mc-005` — check the last line first |
| `class` | Target class, e.g. `reseller-upstream` or `client-lane`; for this mission use `simulator` |
| `pattern` | Short name for the masking pattern you proved, naming the claimed and served models |
| `observed` | The concrete observation: which checks fired and what they showed |
| `verdict` | The verdict, e.g. `Masking confirmed: cache replay` |
| `dated` | Month of the finding, `YYYY-MM` |

## What you learned

- A model list and a `model` field in a response are claims, not
  evidence. Masking is invisible to callers who never compare behavior
  across models.
- Deterministic comparison beats vibes: identical replies to identical
  prompts across claimed-distinct models is a mechanical proof.
- The verifier failing is sometimes the correct outcome. Reporting
  `FAIL` with evidence is a successful mission; forcing a pass would
  be the failure.

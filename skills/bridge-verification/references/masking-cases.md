# Masking cases — the shared dataset

Masking = a bridge or upstream serving one model under another
model's name. Cases are shared so one detection teaches every
later verification.

- Dataset: [../../../data/masking-cases.jsonl](../../../data/masking-cases.jsonl)
- One JSON object per line. Append-only; dated, not edited away.
- Cases are generic by design: no live endpoints, credentials,
  or service names ever go in a case.

## Schema

Every line has exactly these six fields (same shape as the
dead-ends dataset):

| Field | Meaning |
|---|---|
| `id` | Stable identifier (`mc-001`, `mc-002`, …), cited in verification reports |
| `class` | Target class where the masking was observed: `webchat`, `api-lane`, `app-born`, `client-lane`, `guest-tier`, or `reseller-upstream` |
| `pattern` | The masking pattern phrase, e.g. `Prompt-cache replay across model names` |
| `observed` | The evidence in one sentence: requested vs served values, replay counts, fingerprint comparison |
| `verdict` | Short outcome phrase, e.g. `Masking confirmed: cache replay` |
| `dated` | Month the entry was filed, `YYYY-MM` (e.g. `2026-12`) |

## Query examples

```bash
# All recorded cases
cat ../../../data/masking-cases.jsonl

# Cases for one pattern (pattern is a phrase — match a distinctive substring)
grep -i 'prompt-cache replay' ../../../data/masking-cases.jsonl

# Cases for one target class
grep '"class": "reseller-upstream"' ../../../data/masking-cases.jsonl

# Compact review with jq
jq -r '[.id, .class, .pattern, .verdict] | @tsv' ../../../data/masking-cases.jsonl
```

## The canonical masking patterns

The `pattern` values recorded so far, and how each is proven:

| Pattern | Signature | Decisive test |
|---|---|---|
| Prompt-cache replay across model names | Identical prompt returns one cached answer regardless of the model name requested | Send the same prompt to ≥2 model names; byte-identical bodies confirm it. (Unique-nonce probes are still required for every other check — identical prompts alone cannot distinguish a cache from genuine serving.) |
| Slug outlives its model, silently substituted | A listed slug remains after its real model is retired and is silently served by a different model | Served `model` field differs from the slug while the catalog still lists the slug |
| Served model field disagrees with requested model | Response `model` field names a different model than requested, outside the allowed suffix family | Exact / `-` / `/` suffix match rule applied to every probe |
| Identical generation fingerprints across distinct models | Different model names produce identical generation fingerprints (id shape, system fingerprint, usage shape) across distinct nonce probes | Compare fingerprints across ≥3 models on distinct nonce prompts |
| Silent fallback serves different model without signal | Primary leg fails and a fallback leg serves a different model without any error or notice | Force or observe primary failure; compare served `model` before and after |
| Usage inflated by constant across all models | Usage counters are inflated by the same constant for every model (a shared hidden system prompt), proving a common serving path | Compare reported prompt-token counts for a fixed tiny prompt across models |

Notes:

- The slug and fallback patterns are time bombs: both pass
  verification on the day the bridge is built and start masking
  later — after a model retirement or a leg outage.
  Re-verification catches them.
- The fingerprint pattern catches masking even when the served
  `model` field is rewritten to match: the field can be forged,
  fingerprints are harder to align across genuinely different
  models.

## Adding a new case

Append one line to
[../../../data/masking-cases.jsonl](../../../data/masking-cases.jsonl)
when verification finds masking or a new variant, using the
six schema fields. The `observed` sentence must carry the
evidence — a case missing any of these is not filed:

1. Requested and served values, copied from the raw response.
2. Probe shape: the unique-nonce prompt design used (not the
   nonce values themselves).
3. Replay evidence, when applicable: how many responses were
   compared and how many were byte-identical.
4. Conditions: streaming or not, which leg was active, any error
   observed before the masked response, for the fallback
   pattern.

Rules:

- Generalise: describe the pattern and evidence shape; strip
  live endpoints, keys, account identifiers, and service names.
- One case per distinct pattern occurrence per bridge shape;
  repeat occurrences of an identical case get a dated note in
  the verification report, not duplicate lines.
- IF a suspected case cannot supply the required evidence, THEN
  record it as `inferred` in the report and keep probing — do
  not file it as a case yet.

# Dead ends — the shared dataset

Pointer reference. The data lives in one shared file and is never
copied into skills, so it can grow without going stale in prose:

- Dataset: [../../../data/dead-ends.jsonl](../../../data/dead-ends.jsonl)
- One JSON object per line. Append-only; entries are dated, not
  edited away.

## Schema

Every line has exactly these six fields:

| Field | Meaning |
|---|---|
| `id` | Stable identifier (`de-001`, `de-002`, …), cited in verdicts |
| `class` | Target class: `webchat`, `api-lane`, `app-born`, `client-lane`, `guest-tier`, or `reseller-upstream` |
| `pattern` | Short phrase naming the approach or blocker, e.g. `Captcha solver tokens rejected by behavior scoring` |
| `observed` | The evidence in one sentence: the quota, gate, or error actually measured |
| `verdict` | Short outcome phrase, e.g. `Dead end: quota too small` |
| `dated` | Month the entry was filed, `YYYY-MM` (e.g. `2026-12`) |

## Query before starting

Run these against the dataset **before** a GO verdict, filtered
to the class you are about to attempt and a keyword for the
blocker you expect. Replace the example values with yours.

```bash
# All entries for one target class
grep '"class": "webchat"' ../../../data/dead-ends.jsonl

# Entries for one class + a blocker keyword in the pattern phrase
grep '"class": "app-born"' ../../../data/dead-ends.jsonl | grep -i 'attestation'

# Just id, class, pattern, verdict — compact review with jq
jq -r '[.id, .class, .pattern, .verdict] | @tsv' ../../../data/dead-ends.jsonl

# Entries filed in a given month
jq -r 'select(.dated == "2026-12") | [.id, .class, .verdict] | @tsv' ../../../data/dead-ends.jsonl
```

IF `jq` is unavailable, THEN the `grep` forms alone are
sufficient — the schema is one object per line by design.

## The rule

- A GO verdict **must name which dataset entries were checked**:
  list the `id`s consulted, or state "dataset queried for
  class = X, keyword = Y — no matching entries" with the command
  used.
- IF a checked entry's blocker matches your target and its
  conditions are unchanged, THEN your verdict is NO-GO citing
  that `id`. New evidence (a changed auth flow, a new capture
  path) is the only reason to override, and the new evidence
  must be named.
- IF a checked entry is older than 90 days, THEN treat it as a
  warning, not a verdict — services change; re-verify the
  specific blocker cheaply inside the 30-minute budget.

## Filing a new entry

When triage or build work hits a genuine dead end:

1. Append one line to
   [../../../data/dead-ends.jsonl](../../../data/dead-ends.jsonl)
   with all six schema fields — no more, no fewer.
2. State the blocker in `observed` as a measurable fact (a quota
   number, a gate type, an error observed), not an impression.
3. Date it (`dated`, `YYYY-MM`). An undated dead end will be
   re-tried by someone else at full cost.

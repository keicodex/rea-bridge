# Release checklist — the pre-release gate

Complete every box, in order, for the exact bridge build being
released. Any unchecked box = not released; the status word is
"unverified". Copy the filled checklist into the release record.

## Tool gate

- [ ] `verify_bridge.py` run against the release build:
      `python3 ../../tools/verify_bridge.py --base-url <bridge-url> --key <test-key>`
- [ ] Tool verdict is PASS, with full output saved (not a summary).
- [ ] Bridge version / commit and run date recorded
      (`observed YYYY-MM` format, e.g. `observed 2026-12`).

## Per-model probe table

- [ ] Every slug from `/v1/models` appears as a row — 100%
      coverage, 0 skipped.
- [ ] Each row records: requested slug | served `model` | match
      result under the exact / `-` suffix / `/` suffix rule |
      status code.
- [ ] Every probe used a unique-nonce prompt; nonces are distinct
      across all rows.
- [ ] Every failing row is resolved or the slug is removed from
      the catalog before release — no known-mismatch slug ships.

| Requested slug | Served `model` | Match? | Status |
|---|---|---|---|
| _(one row per slug, filled from probe output)_ | | | |

## Replay battery

- [ ] Same probe set sent across ≥ 3 differently-named models.
- [ ] Response bodies compared byte-for-byte.
- [ ] Fewer than 3 byte-identical bodies across different names
      (≥ 3 identical = masking verdict = release blocked).
- [ ] Generation fingerprints compared across models (id shape,
      reasoning shape, token accounting) — no identical set.

## Streaming

- [ ] One streamed request per primary model family completed.
- [ ] SSE chunks arrived incrementally (not one buffered dump).
- [ ] Served `model` present in the stream matches the slug under
      the match rule.
- [ ] Stream terminated cleanly (final chunk / done marker seen).

## Error path

- [ ] Malformed request returns a structured error, not a 200.
- [ ] Nonexistent model returns an error and serves nothing.
- [ ] No error body leaks a different upstream identity than the
      claimed served model.
- [ ] Forced / observed fallback (if a fallback leg exists)
      serves the same model, or the fallback is documented as a
      different-model risk and blocked from silent use.

## Auth sanity

- [ ] Chat probe with a garbage key is rejected (401 / 403).
- [ ] `/v1/models` behaviour with a garbage key is recorded as
      observed (200 there is not an auth check and not a PASS
      or FAIL by itself).

## Record & dataset

- [ ] Results dated and recorded with the release record:
      probe table, replay result, tool output, checklist.
- [ ] Each result labelled `verified` or `inferred`; the release
      rests only on `verified` rows.
- [ ] Masking dataset updated: any new pattern appended to
      `../../data/masking-cases.jsonl` with all required evidence
      fields, or the record states "no new patterns seen".
- [ ] Dead-end dataset updated if a lane died during release
      work, per the triage skill's filing rule.

## Sign-off rule

Release is allowed only when: tool PASS + probe table complete +
replay battery clear + streaming verified + error path verified +
garbage key rejected + record dated. IF any element is missing,
THEN do not release and do not describe the bridge as done.

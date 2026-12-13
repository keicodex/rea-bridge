# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `tools/test_tools.py`: a standard-library test suite for the tools. It runs the
  verifier against all three simulator modes (honest must PASS; masking and
  slugswap must FAIL on the expected checks) plus unit tests for the URL/model
  matching and serving-resolution helpers.
- `starter-kit/playground/test_playground.py`: a standard-library test suite for
  the playground mock servers — the lane server's client-header gate, model
  list, deterministic completions and streaming reassembly, and the web
  chat's login gate, deterministic replies, and signed-mode HMAC checks
  (valid, missing, and stale signatures).

- `starter-kit/workbench/bridge/test_bridge.py`: a standard-library test
  suite for the reference bridge — `_parse_body` edge cases, the optional
  Bearer gate, OpenAI-shaped model/chat translation, unknown-model and
  invalid-JSON errors, streaming SSE reassembly, signed-mode request
  signing (and wrong-secret 403 pass-through), upstream error status/body
  mapping, and the single 401 re-login retry.

### Fixed

- `tools/verify_bridge.py`: the replay and fingerprint checks now compare every
  pair of probed models. Before, replay only compared the first two models and
  the fingerprint check only failed when *all* fingerprints were identical, so
  masking between later models could slip through a 3+ model probe.
- `tools/masking_simulator.py`: a malformed or negative `Content-Length` now
  gets a clean 400 instead of crashing the request handler, and the masking
  replay cache is capped so long training runs cannot grow it without bound.

## [1.1.0] - 2026-12-05

### Added

- Five new [INTEL.md](INTEL.md) entries from December field work, generalized by
  target class: attestation proofs that are never verified server-side, daily
  free-credit grants budgeted as a shared per-egress window, revocation sweeps
  keyed to the signup mail domain, upstream credit metering that diverges
  sharply from bridge-visible token counts, and a client agent-mode toggle that
  is a stub over a chat API with no tool-calling surface.
- Six new dead-end records (`de-017`–`de-022`) and three new masking-case
  records (`mc-007`–`mc-009`) in the field datasets, in the existing schema.
- A multi-account variant of the bridge skeleton
  (`templates/bridge-skeleton/multi_account.py`): one standard-library process
  serving many account slots — one port and one credential file per slot — for
  pools that outgrow the one-process-per-account shape.
- A Roadmap section in the README.

### Changed

- README dataset counts updated to the grown datasets (22 dead ends,
  9 masking cases, 31 incidents).

## [1.0.0] - 2026-12-02

### Added

- Initial release: six agent skills (`rea-bridge-triage`, `webchat-to-openai`,
  `cli-ide-to-openai`, `app-session-bridge`, `signature-and-captcha`,
  `bridge-verification`), each self-contained with per-phase references and a
  Step 0 pack-version update check.
- Executable tools on stock Python 3: `tools/verify_bridge.py` (the
  anti-masking verification battery) and `tools/masking_simulator.py` (a
  practice server that deliberately lies about its model, in honest, masking,
  and slugswap modes).
- Field datasets seeded from verified incidents: 16 dead ends and 6 masking
  cases, one JSON object per line.
- [INTEL.md](INTEL.md), a dated living log of upstream-behavior changes that
  break bridges, seeded with three entries.
- A generic single-file bridge skeleton in `templates/bridge-skeleton/`
  (standard library only, three marked adapt points, bring-your-own-key).
- An agent starter kit (`starter-kit/`) with local mock targets and four
  graded missions, each passed or failed by the verifier.

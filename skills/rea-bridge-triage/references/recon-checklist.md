# Recon checklist — the 30-minute pass

Timed phases. Record evidence as you go; memory is not evidence.
Every item is either recorded with a value or marked `not seen`.

## Phase 1 — Inventory (0–5 min)

- [ ] Surfaces present: web UI / official API / desktop client /
      mobile app — yes or no for each.
- [ ] Entry points: base URLs, client download source, app package
      identifier — as observed, not searched from memory.
- [ ] Account state used: own account, tier, age of account.
- [ ] Egress: your IP class (residential / datacenter / other) and
      whether the service loads at all from it.
- [ ] Signup path: open / invite / waitlist; email-only or
      SMS / phone verification required.

Stop rule: IF no surface loads from your environment, THEN record
that and skip to the verdict as PARK (blocked environment).

## Phase 2 — Auth (5–15 min)

Capture one real, complete session. Preferred evidence: HAR export
for web surfaces, client traffic capture for desktop / mobile.

- [ ] Endpoints seen: list every host + path called during login
      and during one chat round-trip.
- [ ] Token types: cookie / JWT / opaque / API key — decode any JWT
      and record `exp`, issuer, and claim names (never values of
      secrets beyond your own test account).
- [ ] Credential birth: which call creates the credential, and
      what it requires (password, attestation, signed payload).
- [ ] Refresh behaviour: is there a refresh call? Does refresh
      rotate the refresh credential? What lifetime is observed —
      record access lifetime in minutes.
- [ ] Client-lane signals: static headers the client adds
      (client name / version / platform), and whether removing
      each one changes the response.
- [ ] Signing: are payloads signed (e.g. HMAC)? Over what fields?
      Is a timestamp / nonce included, and what replay window?
- [ ] Session death: what invalidates the session (logout,
      password change, device limit, time)?

Stop rule: IF no capture is possible on any surface, THEN auth
class is `unclassifiable` — the verdict cannot be GO.

## Phase 3 — Quota & catalog (15–25 min)

- [ ] Quota counters: read the numbers the service itself shows
      (requests/day, messages/day, tokens, credits) — record the
      figure and where it was displayed.
- [ ] Rate limits: requests per minute / concurrent requests, from
      headers, error bodies, or docs shown in-client.
- [ ] Reset behaviour: when quota resets (daily time, rolling
      window) and whether unused quota rolls over.
- [ ] Model catalog source: the endpoint, page, or client payload
      that lists models. Record it — a catalog quoted from memory
      or marketing copy does not count.
- [ ] Catalog contents: model slugs exactly as listed, count of
      models, any tier split between free and paid.
- [ ] Value estimate: quota × catalog quality in one line
      (e.g. "≈200 req/day, 3 usable models" — `observed 2026-12`).

Threshold reminder: free quota < 50 requests/day per IP or per
account is a kill criterion. Record the number either way.

## Phase 4 — Verdict (25–30 min)

- [ ] Kill criteria checked one by one (quota, SMS gate,
      attestation, per-message captcha, egress block) — each
      marked hit / clear with evidence.
- [ ] Dead-end dataset queried for this class + pattern; entry
      `id`s checked are named.
- [ ] Pattern selected via the decision tree.
- [ ] Auth hypothesis written: credential type, birth, refresh,
      lifetime, what kills it.
- [ ] Verdict written: GO / NO-GO / PARK, each claim labelled
      `verified` or `inferred`, each observation dated.

## What a complete recon record contains

| Field | Example shape |
|---|---|
| Surfaces | web UI yes; API no; desktop yes; mobile no |
| Endpoints seen | host + path list from the capture |
| Token type + lifetime | JWT, access 60 min, refresh rotates |
| Quota | number + unit + where displayed + reset rule |
| Catalog source | endpoint / payload that listed the slugs |
| Kill criteria | five rows, hit / clear, with evidence |
| Dataset check | dead-end entry `id`s consulted |

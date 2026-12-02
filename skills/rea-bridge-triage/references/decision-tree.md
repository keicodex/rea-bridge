# Decision tree — surface × auth → pattern

Use at classification time (minutes 25–30 of recon), after the
kill criteria in the triage skill have been checked. One pattern
is selected, or the verdict is NO-GO / PARK.

## Nested tree

```text
START
├─ IF any kill criterion holds
│  └─ THEN verdict = NO-GO, pattern = none, cite the criterion.
├─ IF an official API exists for the account tier you hold
│  ├─ IF auth is an API key AND quota ≥ 50 requests/day
│  │  └─ THEN pattern = official-API-lane.
│  └─ IF quota < 50 requests/day
│     └─ THEN verdict = NO-GO (quota kill criterion).
├─ IF only a web UI exists (no API, no installable client)
│  ├─ IF auth is a cookie session or JWT + refresh
│  │  ├─ IF a fresh interactive captcha gates every message
│  │  │  └─ THEN verdict = NO-GO (captcha kill criterion).
│  │  └─ ELSE pattern = webchat.
│  └─ IF auth cannot be captured from browser traffic
│     └─ THEN verdict = PARK (missing capture named).
├─ IF a desktop client exists
│  ├─ IF the client is Electron or otherwise inspectable AND
│  │   auth is JWT + refresh, signed payloads, or static
│  │   client-lane headers
│  │  └─ THEN pattern = client-lane.
│  ├─ IF requests are signed payloads (e.g. HMAC over body +
│  │   timestamp) AND the signing code is recoverable from the
│  │   client bundle
│  │  └─ THEN pattern = client-lane, first move = extract signer.
│  └─ IF signing happens in opaque native code with no capture
│      or replay path
│     └─ THEN verdict = PARK (signer unproven), not NO-GO.
├─ IF only a mobile app exists
│  ├─ IF the session is app-born and attested
│  │  ├─ IF attestation requires a genuine device with no
│  │  │   capture path
│  │  │  └─ THEN verdict = NO-GO (attestation kill criterion).
│  │  └─ IF a session can be captured once and replayed
│  │     └─ THEN pattern = app-session, expect short lifetimes.
│  └─ IF auth is a plain JWT + refresh with no attestation
│     └─ THEN pattern = app-session (treat like client-lane).
└─ IF no surface fits any branch above
   └─ THEN pattern = none, verdict = PARK with the gap stated.
```

## Mapping table

| Surface | Auth class | Pattern | First move | Expected blocker |
|---|---|---|---|---|
| Web UI | Cookie session | webchat | HAR capture of one full chat round-trip | Session expiry; per-message captcha |
| Web UI | JWT + refresh | webchat | Record token birth + refresh call | Short access lifetime; refresh rotation |
| Official API | API key | official-API-lane | Read quota counters + catalog endpoint | Quota < 50/day; paid-tier gate |
| Desktop client | JWT + refresh | client-lane | Inspect client traffic; find token store | Pinned transport; auto-update changing auth |
| Desktop client | Client-lane headers | client-lane | Diff requests with / without each header | Header set tied to client version |
| Desktop client | Signed payloads | client-lane | Locate signing code in the client bundle | Obfuscated or native signer |
| Mobile app | App-born attested session | app-session | Capture one session; test replay from a second environment | Attestation binding session to device |
| Mobile app | JWT + refresh | app-session | Extract refresh flow from captured traffic | Refresh rejected outside the app context |
| Any | Unclassifiable from captures | none | PARK; name the missing capture | Unknown — do not guess |

## Rules

- Exactly one pattern per verdict. IF two patterns look viable,
  THEN pick the one with the simpler auth lifecycle and note the
  other as a fallback in the verdict.
- `official-API-lane` always wins over a scraped lane for the same
  models: less breakage, clearer quota.
- A pattern names a later skill by name only — webchat work follows
  the webchat-to-openai skill; client-lane and app-session skills
  are applied when available. Do not improvise a pattern outside
  the four listed.
- IF the tree lands on PARK twice for the same missing evidence,
  THEN escalate to NO-GO review instead of a third recon.

# Client lane auth — patterns, versioning, egress

How desktop client lanes authenticate, how their config must be stored,
and how to tell an egress refusal from a dead key. Load this reference
during auth recovery and during any "the lane stopped working" diagnosis.

## 1. Auth scheme patterns

Client lanes reuse a small set of patterns. Identify which one you have
from bundle evidence before writing any bridge code.

| Pattern | Shape | Bridge implication |
|---|---|---|
| Static API key, custom header | Key sent in a named header (for example an `api-key`-style header) on every request | Header injection in the bridge; key stored once |
| Static API key, bearer | Key sent as `Authorization: Bearer <key>` | Same, with the standard header |
| Key + lane-version header | Key header plus a header carrying the client/lane version | Both headers mandatory; version pinned to the dissected client |
| Key + client-identity headers | Key plus user-agent / client-name / platform headers | Reproduce the full header set, in order where feasible |
| Per-request signature | A signature header that changes with body and timestamp | Out of scope for a pass-through bridge; needs a signature assessment first |
| OS-keychain key | Key absent from config files; read from the OS credential store at runtime | Extract via the client's own settings/export surface on your machine, or read your own keychain entry; never another user's |

### Where the key is stored locally

Check, in order:

1. The app's config/settings file in its user-data directory (JSON or
   similar; the key may sit beside the lane base URL).
2. An environment variable the CLI documents or reads (check the bundle
   for `process.env` reads near the auth code).
3. The OS keychain / credential manager, under the app's service name.

Rules:

- Record the storage location and format, never the key value, in notes.
- Store the recovered key in bridge config with file mode `600`.
- IF the key is obfuscated in local storage (encoded, split, encrypted
  with a machine-bound key) THEN prefer signing in and copying the key
  from the client's own account/settings surface over reversing the
  obfuscation; note which route you used.

## 2. Lane-version header semantics

Many client lanes gate on a version header: the server accepts only
versions belonging to released clients, sometimes only a recent window.

| Observation | Meaning | Action |
|---|---|---|
| Requests succeed with the dissected version | Header matches a released client | Pin it; record client version + date |
| HTTP 426 (Upgrade Required) or an explicit version-mismatch error body | Your header no longer matches any accepted client version | Re-dissect the current client bundle; update from evidence |
| HTTP 401/403 with a current version header | Not a version problem | Diagnose auth or egress (sections 4–5); do not touch the version |
| Version error appears right after a client update | Expected churn | Same as 426: the new bundle is the only source of truth |

Hard rules:

- Never guess, increment, or fuzz version values. A guessed value that
  happens to work is unverifiable and breaks silently.
- The bridge's version header and the dissected client version move
  together: one change without the other is a defect.
- Record the accepted version with its observation date; it is a
  perishable fact, not a constant.

## 3. Per-connection config mirroring

Routers and bridges commonly read upstream settings from a connection
record: base URL, headers, and key travel together as one object.

Consequences:

- Store base URL + full header set + key reference in a single connection
  record in the bridge config. Splitting them across files or defaults is
  the classic silent-failure setup.
- IF any field is missing from the record THEN some stacks fall back to a
  default upstream (often a well-known public API base) and send your
  client key to the wrong host. The symptom is an auth error naming an
  issuer you never configured.
- After creating or editing a connection record, prove mirroring with one
  probe and confirm from the response (served model, generation id shape)
  that the request reached the client lane, not a fallback.
- When adding a second lane or account, clone the whole record; never
  share a header block by reference between records with different keys.

## 4. Header spoofing risk assessment

A pass-through bridge imitates a first-party client. Be honest about how
detectable that is, and record the assessment before operating the lane.

| Signal | What the server can see | Risk note |
|---|---|---|
| TLS fingerprint (client hello shape) | A server-side stack can distinguish a browser/Electron TLS stack from a scripting HTTP client | High detectability; a common silent gate |
| Header order and casing | Proxies preserve or normalise order; first-party clients have a characteristic order | Medium; reproduce order where your stack allows |
| Header completeness | Missing client-identity or version headers stand out | Low if you mirror the full set from evidence |
| Request cadence and concurrency | Bridge traffic rarely matches interactive client cadence | Medium; keep rates near your own client use |
| Egress class | Datacenter/VPN exits are classifiable | See section 5; often the decisive signal |

Assessment outcomes:

- IF the lane checks only headers THEN a faithful header mirror is
  proportionate for your own account use.
- IF evidence shows TLS or attestation-level checks THEN a plain HTTPS
  pass-through will fail or be flagged; stop and record it as a limit,
  rather than escalating to fingerprint forgery.
- Either way, state the residual risk in your notes: imitation may breach
  the service's terms even on your own account.

## 5. Egress classification

Some lanes refuse service by egress class — datacenter or VPN exits are
rejected — while the account and key remain fully healthy. Misreading
this as dead keys wastes keys and corrupts your evidence.

Symptoms consistent with egress refusal:

- Same key, same headers: success from a residential/office exit, refusal
  (often 401/403 or a generic error) from a datacenter exit.
- The official client works on the same account from the clean exit.
- Refusals start immediately, not after a quota-shaped usage pattern.

### Proof procedure (same key, two egress classes)

1. Fix every variable: same key, same headers, same request body, same
   model, within a few minutes.
2. Probe from exit A (your normal, possibly datacenter/VPN exit). Record
   status and error body.
3. Probe from exit B (a clean exit of a different class and provider).
   Record status and error body.
4. IF B succeeds and A fails THEN egress classification is verified;
   record both exit classes and the date.
5. IF both fail identically THEN egress is not the differentiator; go back
   to auth (section 1) and version (section 2) diagnosis.
6. IF both succeed THEN the earlier failure was transient; record it as
   such instead of building a theory on it.

Operating rule: run the bridge only from an egress class the lane accepts
for your own account, or park the lane. Do not cycle exits, rotate IPs,
or chain proxies to defeat an egress policy — that is evasion, not
diagnosis, and it voids the evidence value of the test.

# INTEL — upstream changes that break bridges

A dated log of upstream-behavior changes relevant to bridging. Entries are generalized by
target class (web chat, client lane, app-born service, reseller upstream) and never name a
specific service, account, or live lane: the class of change is what transfers to your
target, and naming a service would date the entry the moment it is written. If you operate
a bridge, watch this file; if you hit a change that is not here, a generalized entry with
dates and observed evidence is a welcome contribution.

## Entry format

Each entry is a level-3 heading — `### YYYY-MM-DD — <event-shaped title>` — followed by
two or three lines covering: what changed, what it breaks, and what to do about it.

## Entries

### 2026-12-05 — Attestation proof is never verified server-side; a static digest keeps working

An app-born lane requires a signed attestation proof in request headers, but the server
never actually validates it: a captured, static digest — sent with a once-per-day
proof-shaped call — keeps the lane serving indefinitely. Lesson: before investing in
proof generation or attestation bypass machinery, test whether the proof is verified at
all (stale digest, wrong digest, replayed digest). And the standing rule still applies:
never re-login a harvested account to "refresh" anything — re-login rotates the
credential and invalidates the copy that works.

### 2026-12-05 — Daily free-credit grants are a shared per-egress window, first-come-first-served

An api-lane's daily free-credit grant turned out to be a window budget shared across an
egress, not a per-account entitlement: after the window opened, only the first few
accounts probed received grants (roughly five per window), and the rest stayed at zero
until the next window regardless of account age or health. Lesson: time grant-dependent
probes just after the window opens, and size any pool from measured window inflow —
per-account rate × account count badly overestimates what a pool actually receives.

### 2026-12-04 — Whole account batch revoked in one sweep keyed to the signup mail domain

Every account created on one disposable mail domain was revoked inside a single
~25-minute window, while accounts on sibling domains — and on the provider's
best-known domain — kept serving. Identify checks against the flagged domain returned a
bare 403 while the surviving domains returned 200. Lesson: revocation can be keyed to
the signup domain rather than the account, so a batch's lifetime is a property of its
mail domain (observed: one to three days). Spread signups across domains and treat a
single-domain batch as one failure unit.

### 2026-12-04 — Upstream credit metering diverges sharply from visible token counts

A webchat lane's credit burn could not be explained by the tokens visible to the bridge:
a pool of 11,000 credits drained in under four hours on ~99 successful requests carrying
~640K router-visible prompt tokens — an effective ~111 credits per request, where the
visible tokens suggested ~1 credit per 1K. The gap is upstream-side: injected platform
context, the platform's own tokenization, and per-model multipliers the bridge cannot
see. Lesson: measure burn empirically per model before sizing a pool or promising
capacity; token logs from your side of the bridge understate upstream cost by an order
of magnitude.

### 2026-12-03 — The client's agent-mode toggle is a stub; the chat API has no tool-calling surface

A webchat client's UI shows a Chat/Agent mode toggle, but the Agent button is wired to a
"coming soon" modal and never changes request state — and the full frontend bundle
contains no tool-calling surface at all (no tools field, no tool-call event type). The
model answers from a platform-fixed toolset and client-supplied tool definitions are
silently ignored. Lesson: search the client bundle for an actual tool surface before
designing around native function calling. Where none exists, a prompt-level shim
(schema in the system prompt, calls parsed from text, refusal retries) is the only
route — a compatibility layer, not native tools, and it should be documented as such.

### 2026-12-02 — Reseller upstream catalog shrank overnight; legacy model ids now return 403

A reseller upstream cut its model catalog without notice: legacy model ids that worked the
day before now return 403, and several downstream combinations lose one or more of their
legs while a few single-source models fail outright. Lesson: diff the upstream catalog on
a schedule, alert on removals, and re-run served-model probes on every exposed slug after
any catalog change — a list endpoint that still returns 200 tells you nothing about which
ids still serve.

### 2026-12-02 — Client-lane provider activated egress classification; healthy keys look dead

A client-lane provider began classifying VPN and datacenter egress: every key checks out,
the model list still returns 200, but chat requests are refused with a "not available with
a VPN"-style error. Declaring the keys dead would have been the wrong call — the lane was
healthy from a differently classified egress. Lesson: before writing off a lane, test it
from a second egress class (residential vs datacenter), and record egress class alongside
every failure report so the two failure modes are never confused.

### 2026-12-01 — Desktop client release added a flagship model and silently re-pointed a free slug

A desktop client update shipped a new flagship model and removed one free model — but the
removed model's slug stayed in the catalog and now silently serves a different model
(masking by slug reuse). Bridges exposing the old slug kept returning 200 while serving
the wrong model. Lesson: after every client update, re-dissect the bundle, diff the
internal catalog, and re-run served-model probes on every listed slug; a slug can outlive
the model it originally named.

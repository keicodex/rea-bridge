# Token lifecycle — refresh rotation and the single-writer rule

Lifecycle discipline for a captured app session. Load this reference when
building the bridge's refresh logic and whenever a session dies. The
refresh token is the bridge's one durable credential; everything in this
file follows from that.

## 1. Refresh-token rotation mechanics

Common shape for app-born sessions:

| Element | Behaviour |
|---|---|
| Access token | Short-lived (minutes to hours); sent on API calls; disposable |
| Refresh token | Long-lived (days to months); exchanged at the refresh endpoint for a new access token |
| Rotation | Each refresh returns a NEW refresh token and invalidates the previous one |
| Chain | Access/refresh pairs form a single chain anchored to the original app enrolment |

Consequences of rotation:

- Whoever refreshes last owns the only valid next refresh token. Every
  other stored copy is silently stale.
- A stale copy does not fail loudly at storage time; it fails at its next
  refresh attempt, with a generic invalid/expired error.
- The app and the bridge start with the same chain. The moment either
  side refreshes, the other side's copy is dead — it just does not know
  it yet. An app that keeps running and refreshing will kill the bridge's
  chain; a refreshing bridge will eventually sign the app out or force it
  to re-enrol.

Plan for the divergence at ingest time: decide which side owns the
session. For an operable bridge, the bridge owns it, and the app is
opened again only to re-capture.

## 2. The single-writer rule

Exactly one component may refresh. No exceptions, no "just this once".

- [ ] One refresher: the bridge's scheduler. Not the request path, not a
      health check, not a second bridge instance, not the app.
- [ ] Refresh is serialised: a lock or single-threaded refresh job, so
      two near-simultaneous expiries cannot trigger two refreshes.
- [ ] Refresh writes are atomic: persist the new refresh token to config
      (mode `600`) BEFORE the new access token is used for traffic, so a
      crash mid-refresh cannot strand the chain in memory only.
- [ ] Refresh happens on a schedule with margin: refresh when the access
      token enters its final ~20% of lifetime, or on a fixed interval
      comfortably inside the lifetime — never reactively after a burst of
      expiry errors.
- [ ] Every refresh is logged with timestamp and outcome (values never
      logged). A gap or double entry in that log is diagnostic gold.

Failure mode this prevents: two refreshers race; both present the same
refresh token; one wins, one is rejected — and on strict services the
rejected replay can invalidate the whole chain as token theft, killing
the winning copy too.

## 3. Detecting a dead chain

| Signal | Interpretation | Action |
|---|---|---|
| Refresh rejected: invalid/expired refresh token | Chain is dead (rotated elsewhere, revoked, or replay-flagged) | Re-capture from the app (section 4) |
| Refresh succeeds but API calls return session errors | Chain alive, session context broken (device/app-version drift, companion header change) | Diff against a fresh capture's header set before touching tokens |
| Access calls fail near expiry, refresh works | Schedule margin too thin | Shorten the refresh interval; not a chain problem |
| App reports signed-out after bridge operation | Expected divergence: the bridge refreshed and rotated the app's copy away | Accept it, or re-capture if the app session matters more — one side owns the session |
| Refresh rejected immediately after ingest | Capture was stale or incomplete at ingest | Re-capture a full cold-start session; do not retry the same token |

Hard rules:

- A rejected refresh is never retried with the same token more than once:
  repeated presentation of a dead rotating token can trip theft
  detection and revoke the enrolment itself.
- Do NOT attempt web re-login as a repair. On an app-born service the web
  path cannot restore an app session, and a fresh login can invalidate
  the surviving app session, converting one dead copy into zero.
- Never re-login an account whose captured session is still working, for
  any reason — not to "refresh the capture", not to test. Working chains
  are left alone.

## 4. Recovery: re-capture, not repair

1. Open the app on your own device. IF the app session is still valid
   THEN capture as-is. IF the app was signed out by divergence THEN sign
   in normally in the app — this starts a new chain legitimately.
2. Capture a full cold-start session (per the capture procedure) so the
   new record contains a complete, consistent field set.
3. Replace the bridge config record wholesale: base URL, headers, refresh
   token, expiry, provenance. Never merge fields across chains.
4. Probe once, then run one forced refresh to prove the new chain rotates
   and persists, then resume normal scheduling.
5. Record the incident: date, dead-chain signal, which side had refreshed
   last (if known). Repeated unexplained deaths mean the app is still
   refreshing in the background — find and stop that before re-capturing
   again.

## 5. Storage & backup of the one durable credential

- The refresh token lives in exactly one primary store: the bridge config,
  file mode `600`, on the machine that runs the bridge.
- One backup copy is justified (config loss = session loss): encrypted or
  in a credential store, mode-restricted, and clearly labelled with
  `captured_at` so a stale backup is never mistaken for current.
- A backup is a restore point, not a second writer: restoring a backup
  whose chain has since rotated will fail at first refresh. After any
  restore, refresh once immediately to learn whether the chain is alive.
- Never store the refresh token in: the repo, notes, evidence bundles,
  chat messages, issue trackers, or screenshots.
- Rotation on suspicion: if the token may have leaked (shared capture,
  lost backup), the only safe remedy is a fresh app sign-in and capture —
  there is no "change the refresh token" endpoint on this pattern.

## 6. Expiry bookkeeping

Maintain a small ledger per captured account:

| Field | Updated when |
|---|---|
| `captured_at` | At ingest and each re-capture |
| `access_expires_at` | At ingest and each refresh |
| `last_refresh_at` + outcome | Each refresh attempt |
| `refresh_count` | Each successful refresh |
| `chain_born_at` (app enrolment / last app sign-in) | At ingest and each app sign-in |
| `observed_lifetime` (typical access-token life seen) | When a refresh reveals a new expiry |
| App version / OS at capture | At ingest and each re-capture |

Review triggers:

- Access lifetime shrinking across refreshes (for example hours becoming
  minutes) = the service is tightening; expect the pattern to degrade
  and say so in your notes with dates.
- Refresh interval approaching the access lifetime = scheduling risk;
  shorten the interval before it causes an outage.
- No successful refresh for longer than one full access lifetime =
  treat the chain as presumed dead and verify with a single refresh,
  not a traffic probe.

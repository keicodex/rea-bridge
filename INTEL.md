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

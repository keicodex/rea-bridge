# Bundle dissection — desktop code-assistant app

Procedure for finding a client lane inside a desktop CLI/IDE client:
base URL, auth headers, and model catalog. Load this reference only during
the dissection phase. Every finding is recorded with file path and offset;
a string you cannot point to is not evidence.

## 1. Locate the app resources

| Client shape | Where to look first |
|---|---|
| Electron app (desktop IDE) | Resources directory beside the executable; look for `app.asar` and an `app.asar.unpacked/` sibling |
| Electron app (packaged CLI) | Resources directory or the install `lib/` / `dist/` folder; look for `.asar`, bundled `.js`, or a single-file binary |
| Plain JS CLI | Global package directory; entry file named by the package manifest's `bin` field |
| Single binary with embedded JS | The binary itself; treat it as a string-search target, not an archive |

Checklist:

- [ ] Record: install path, client version (from the app manifest or
      `--version`), file sizes, and dissection date.
- [ ] Work on a copy in a scratch directory; never edit the installed app.
- [ ] Note any `.asar.unpacked/` files separately — native modules and
      spawned helpers often live there and may hold their own endpoints.

## 2. Extract the asar archive

Preferred path, using the standard asar tool:

```bash
npx @electron/asar list app.asar | head -100
npx @electron/asar extract app.asar ./app-extracted
```

Fallback — manual header parse, when the tool is unavailable:

1. Read the first 16 bytes: three little-endian uint32 values (header
   pickle size, header string size, JSON size) precede the header JSON.
2. Parse the header JSON: it is a tree of `{files: {name: {offset, size}}}`
   where offsets are relative to the end of the header.
3. Slice each file out by offset/size with `dd` or a short script; verify
   the first bytes look like the expected file type before trusting it.

Acceptance checks:

- Extracted file count matches the `list` output count.
- At least one known file (entry JS, `package.json`) opens as valid text.
- IF extraction yields mostly empty or truncated files THEN the header
  parse is wrong; redo it — do not search a corrupt extraction.

## 3. Search strategy

Search the extracted tree (or the raw binary) in this order. Use fixed
strings first; widen to patterns only when a pass returns nothing.

| Priority | Search for | What it proves |
|---|---|---|
| 1 | `https://` occurrences, filtered to API-shaped hosts | Candidate lane base URLs |
| 2 | `/v1/`, `/chat/completions`, `/models` path fragments | Lane shape; OpenAI-shaped or proprietary |
| 3 | `api-key`, `apikey`, `x-api-key` (case-insensitive) | API-key header name candidates |
| 4 | Header-shaped literals: `x-*-version`, `*-lane-*`, `*-client-*` | Lane-version and client-identity headers |
| 5 | `authorization`, `Bearer` construction sites | Whether the key travels as a bearer token instead |
| 6 | Model-id shaped strings (vendor prefixes, version numbers) | Where the catalog or fallback model list lives |

Rules:

- Use `grep -a` (or `rg -a`) on binaries so matches are not suppressed.
- Record for each hit: file, byte offset (`grep -abo` or `rg --byte-offset`),
  and a ±200-byte context window.
- A base URL found in a telemetry, update, or docs string is not the lane.
  The lane URL is the one referenced by request-construction code.
- IF a string appears only in a sourcemap or a test fixture THEN mark it
  inferred, not verified, until a probe confirms it.

## 4. Reading minified bundles

Minified JS is searchable, not readable end-to-end. Work from anchors:

1. Start from a known anchor: a base URL, header name, or model id found
   in section 3.
2. Extract a slice around the anchor (±2–5 KB) and pretty-print only that
   slice (any JS formatter) — never format a multi-MB bundle whole.
3. In the slice, identify: who builds the request (function), which
   variables feed the URL and headers, and where those variables are set.
4. Follow assignments backwards: header values are usually set once, near
   a config object or a constants block. Record that location as evidence.
5. IF a value is computed (concatenated, decoded, read from config at
   runtime) THEN note the computation; the static string alone will not
   reproduce the header.

Watch for: string arrays with an index-decoder (common obfuscation) —
search for the decoder call sites of your anchor index instead of the
literal string.

## 5. Finding the model catalog

The catalog is the highest-value artifact: it decides whether a lane is
worth bridging at all.

Shapes to search for:

- A JSON blob or JS array of objects containing model ids plus fields such
  as cost, price, credits, premier, paid, free, tier, or quota.
- A fetched catalog: a URL path containing `models` or `catalog` requested
  at startup, with the response cached in a local file — check the app's
  user-data/config directory for that cache after one normal client run.
- A fallback list baked into the bundle, used when the fetch fails; it may
  be stale — prefer the fetched/cached copy when both exist.

Per model, record:

| Field | Why |
|---|---|
| Model id exactly as the lane expects it | The bridge must send this string verbatim |
| Per-request cost field (name and value) | Zero/absent cost is the unmetered signal |
| Premier / paid / tier flag | A paid flag overrides a zero-looking cost |
| Context or capability fields | Useful for the bridge's model metadata; not a gate |

Classification rule: a model is unmetered for your tier only when the
catalog metadata for your tier shows no per-request charge and no
premier/paid gate. When the two signals conflict, treat the model as
metered until a live probe on your own account shows a zero charge.

## 6. Recording findings as evidence

One evidence entry per finding, kept outside the repo if it contains
anything account-specific:

```text
finding: lane base URL
value: <redacted host shape, full value in local config only>
source: <file path inside extraction>
offset: <byte offset>
context: <what code references it — request builder, config, telemetry>
client version: <version>
observed: <YYYY-MM>
confidence: verified | inferred
```

Exit criteria for dissection:

- [ ] Lane base URL: verified, with offset.
- [ ] Auth header names: verified, with the code that sets them.
- [ ] Lane-version value or its source: verified, or explicitly unknown.
- [ ] Catalog: located, with per-model cost/premier classification.
- [ ] Anything not meeting the above is listed as open, not assumed.

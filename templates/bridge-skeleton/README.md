# Bridge skeleton

A single-file, standard-library-only OpenAI-compatible bridge in Python
([bridge.py](bridge.py)). No third-party packages, no build step: copy the file, set the
environment, run it, adapt it, verify it.

## What the skeleton assumes

- The upstream is **already OpenAI-shaped**: it exposes `GET /v1/models` and
  `POST /v1/chat/completions`, accepts OpenAI-style request JSON, and answers with
  OpenAI-style response JSON and `data:`-prefixed server-sent events when streaming.
- Any difference between your upstream and that shape is small enough to express as a
  field rename, an injected field or header, or an event-shape translation. If the
  upstream is a browser chat UI or an app session instead, this skeleton is the *last*
  layer, not the first: work through the matching skill in `../../skills/` to reach an
  OpenAI-shaped surface, then adapt here.
- One upstream, one bridge process. Pooling, failover, and rate limiting belong to the
  router in front of the bridge, not to the bridge itself.

## Configuration

| Environment variable | Required | Default | Purpose |
|---|---|---|---|
| `UPSTREAM_BASE_URL` | No | `http://127.0.0.1:9000/v1` | Upstream base URL, including its version prefix. |
| `UPSTREAM_API_KEY` | No | — | Sent upstream as `Authorization: Bearer <key>`. |
| `UPSTREAM_HEADERS` | No | `{}` | JSON object of extra static headers sent on every upstream request, e.g. client-lane headers. |
| `UPSTREAM_MODELS` | No | — | Comma-separated model ids used to synthesize `/v1/models` only when the upstream call fails. |
| `BRIDGE_API_KEY` | No | — | If set, `/v1/*` requests must carry a matching Bearer key or receive 401. |
| `BRIDGE_PORT` | No | `18761` | Port the bridge listens on. |

## Run it

```bash
UPSTREAM_BASE_URL=http://127.0.0.1:9000/v1 \
UPSTREAM_API_KEY=your-upstream-key \
BRIDGE_API_KEY=your-bridge-key \
BRIDGE_PORT=18761 \
python3 bridge.py
```

Then call it like any OpenAI-compatible endpoint:

```bash
curl http://127.0.0.1:18761/v1/models -H "Authorization: Bearer your-bridge-key"
curl http://127.0.0.1:18761/v1/chat/completions \
  -H "Authorization: Bearer your-bridge-key" \
  -H "Content-Type: application/json" \
  -d '{"model": "lane-flash-1", "messages": [{"role": "user", "content": "ping"}]}'
```

## The three adapt points

Everything target-specific lives in three functions in `bridge.py`, each introduced by an
`ADAPT POINT` comment banner that explains what to change and shows a small generic
example. Out of the box all three are the identity function, which is correct for a
perfectly OpenAI-shaped upstream.

1. **`adapt_request(payload) -> payload`** — runs on the parsed chat request before it is
   forwarded. Rename or drop fields, inject fields the upstream requires (a session id, a
   signature computed over the payload, a lane identifier), or rewrite the requested model
   id into the upstream's own slug.
2. **`adapt_response(obj) -> obj`** — runs on a non-streaming completion before it is
   returned. Rename fields back, rebuild `choices` from a different structure, normalize
   finish reasons. Never use it to disguise which model actually served the request: the
   served `model` field is evidence, and verification depends on it staying truthful.
3. **`adapt_stream_line(line) -> str | None`** — runs on each line of a streaming
   response as it is relayed. Translate a foreign event shape into
   `chat.completion.chunk` lines, rename fields inside events, or return `None` to drop
   heartbeat and comment lines.

Static differences do not need code: extra upstream headers go in `UPSTREAM_HEADERS`, and
upstream authentication goes in `UPSTREAM_API_KEY`.

## Multi-account variant

When one account becomes a *pool* of accounts against the same upstream class,
one process per account stops scaling: dozens of single-account bridges idle at
gigabytes of interpreter overhead. [`multi_account.py`](multi_account.py) is the
same skeleton consolidated — one standard-library process binding one port per
slot, each slot with its own upstream credential and its own bridge key, so the
router in front sees exactly the failure units it saw before.

- Slots are declared in a JSON file (see
  [`slots.example.json`](slots.example.json)): name, port, bridge key,
  upstream base URL, and either a static upstream key or a `credential_file`.
- A slot's `credential_file` is **re-read on every request**, so rotating a
  pooled account's credential is a file swap with no restart — the property
  that makes re-minting a drained pool cheap.
- The three adapt points are shared by all slots: a pool is one upstream
  class, so its shape translation is one translation. An account whose
  upstream genuinely differs in shape does not belong in the pool — give it
  its own `bridge.py` instance.

```bash
SLOTS_FILE=slots.json python3 multi_account.py
```

Verify **each slot** with the verifier, exactly as below — a pool is not done
until every slot passes.

## The mandatory final step: verify

A bridge is not done when it returns 200. It is done when the verifier passes against it:

```bash
python3 ../../tools/verify_bridge.py \
  --base-url http://127.0.0.1:18761 \
  --api-key your-bridge-key \
  --models lane-flash-1,lane-pro-2
```

The verifier probes every model with unique prompts, compares the served `model` field on
each response, and checks for byte-identical replay across models — the checks that catch
masking. If it fails, the bridge is not finished, whatever the status codes say. See
`../../skills/bridge-verification/SKILL.md` for the full release gate this step belongs to.

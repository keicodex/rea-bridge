# Reference bridge — mock web chat to OpenAI-compatible API

`bridge.py` is the reference solution for Mission 1 and Mission 2. It
sits in front of the mock web chat, logs in with a session cookie,
translates the model list and chat calls, and exposes an
OpenAI-compatible `/v1` surface. Standard library only.

Try the missions yourself first; read this code when you are stuck or
when you want to compare approaches.

## Configuration

| Environment variable | Default | Purpose |
| --- | --- | --- |
| `WEBCHAT_BASE_URL` | `http://127.0.0.1:18751` | Where the mock web chat listens |
| `WEBCHAT_USERNAME` | `demo` | Login username (any non-empty value works) |
| `WEBCHAT_PASSWORD` | `demo` | Login password (any non-empty value works) |
| `WEBCHAT_SIGNING_SECRET` | unset | When set, chat requests are signed (Mission 2) |
| `BRIDGE_API_KEY` | unset | When set, `/v1/*` requires `Authorization: Bearer <key>` |
| `BRIDGE_PORT` | `18762` | Port the bridge listens on |

## Mission 1: honest mode

Terminal 1 — start the target:

```bash
cd ../../playground/mock-webchat
python3 mock_webchat.py --port 18751 --mode honest
```

Terminal 2 — start the bridge and verify it:

```bash
cd ../../workbench/bridge
BRIDGE_API_KEY=mission-key python3 bridge.py
```

```bash
python3 ../../tools/verify_bridge.py --base-url http://127.0.0.1:18762 --api-key mission-key --models mock-echo-1,mock-verse-2
```

The verifier command, in general form:

```bash
python3 ../../tools/verify_bridge.py --base-url http://127.0.0.1:18762 --api-key <BRIDGE_API_KEY> --models mock-echo-1,mock-verse-2
```

Use the same value for `<BRIDGE_API_KEY>` that you started the bridge
with; if you started it without one, drop the `--api-key` argument.
A passing run ends with `PASS` and exit code 0.

## Mission 2: signed mode

Terminal 1 — start the target in signed mode:

```bash
cd ../../playground/mock-webchat
python3 mock_webchat.py --port 18751 --mode signed --signing-secret mock-signing-secret
```

Terminal 2 — start the bridge with the matching signing secret:

```bash
cd ../../workbench/bridge
WEBCHAT_SIGNING_SECRET=mock-signing-secret BRIDGE_API_KEY=mission-key python3 bridge.py
```

Then run the same verify command as in Mission 1. The bridge adds
`X-Timestamp` and `X-Signature` headers to every upstream chat request,
computed as hex HMAC-SHA256 over
`model + "\n" + last user content + "\n" + timestamp`, keyed with
`WEBCHAT_SIGNING_SECRET`.

## Behavior notes

- Login is lazy: the first `/v1` call logs in upstream and caches the
  session cookie. A `401` from upstream triggers one re-login and retry.
- `GET /v1/models` translates the upstream model list into the OpenAI
  list shape.
- `POST /v1/chat/completions` validates the model against the upstream
  list (unknown models get a `404` JSON error), translates both
  non-stream and streaming (`stream: true`) calls, and maps the upstream
  usage count into `prompt_tokens` / `completion_tokens` / `total_tokens`.
- Other upstream errors pass through as JSON with the same status code.

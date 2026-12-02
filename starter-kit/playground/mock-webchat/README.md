# Mock Web Chat — playground target

A small, self-contained web chat service used as the practice target for
the starter-kit missions. It deliberately speaks its own JSON dialect —
not the OpenAI shape — so a bridge has real translation work to do:
cookie login, a custom model list, a custom chat response, and custom
streaming events.

Standard library only. Python 3.10+.

## Run it

Honest mode (no request signing):

```bash
python3 mock_webchat.py --port 18751 --mode honest
```

Signed mode (chat requests must be HMAC-signed):

```bash
python3 mock_webchat.py --port 18751 --mode signed --signing-secret mock-signing-secret
```

Then open `http://127.0.0.1:18751/` for the login page, or drive the API
directly as described below.

## Demo credentials

Any non-empty username and password pair logs in successfully, for
example `demo` / `demo`. An empty username or password returns `400`.

Login returns a `session` cookie (`HttpOnly`, `Path=/`). Every `/api/*`
request must carry that cookie; without a valid one the service returns
`401 {"error": "login required"}`.

## Endpoints

| Method | Path | Auth | Request | Success response |
| --- | --- | --- | --- | --- |
| GET | `/` | none | — | HTML login page and endpoint list |
| POST | `/login` | none | JSON `{"username": "...", "password": "..."}` | `200 {"ok": true}` plus a `Set-Cookie: session=...` header |
| GET | `/api/models` | session cookie | — | `200 {"models": [{"id": "mock-echo-1", "name": "Mock Echo 1"}, {"id": "mock-verse-2", "name": "Mock Verse 2"}]}` |
| POST | `/api/chat` | session cookie (+ signature in signed mode) | JSON `{"model": "...", "messages": [{"role": "user", "content": "..."}], "stream": false}` | See below |

`POST /api/chat` responses:

- Unknown model: `404 {"error": "unknown model"}`.
- Non-stream: `200 {"model_id": "<model>", "text": "<generated reply>", "usage": {"tokens": <int>}}`.
- Stream (`"stream": true`): Server-Sent Events, one
  `data: {"token": "<word> "}` line per word, ending with
  `data: {"done": true}`.

Replies are deterministic: the same model and the same last user message
always produce the same text, and different models or prompts produce
different text. That property is what lets a verifier tell models apart.

## Signing scheme (signed mode)

In signed mode, `POST /api/chat` additionally requires two headers.
Requests with a missing, stale, or incorrect signature return
`403 {"error": "bad signature"}`. Honest mode ignores both headers.

| Header | Value |
| --- | --- |
| `X-Timestamp` | Current Unix time in seconds, as a decimal string. Must be within ±300 seconds of the server clock. |
| `X-Signature` | Hex-encoded HMAC-SHA256 of the canonical string, keyed with the signing secret. |

Canonical string layout — exactly three lines joined by `\n`, no trailing
newline:

```
<model>
<last user message content>
<timestamp>
```

That is: `model + "\n" + last_user_content + "\n" + timestamp`, where
`timestamp` is the exact string sent in `X-Timestamp`.

Signature: `hex(HMAC-SHA256(key = signing_secret, message = canonical_string))`.

The default signing secret is `mock-signing-secret`; override it with
`--signing-secret`. The reference bridge in
[../../workbench/bridge/README.md](../../workbench/bridge/README.md)
signs requests this way when `WEBCHAT_SIGNING_SECRET` is set.

## Where this fits

- [Mission 1: bridge a web chat](../../missions/mission-1-webchat.md) — honest mode.
- [Mission 2: signed requests](../../missions/mission-2-signed.md) — signed mode.

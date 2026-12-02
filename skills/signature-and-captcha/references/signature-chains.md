# Signature Chains — Anatomy and Tracing Method

Load this reference during workflow steps 1–4 of the parent skill. All values in the worked example are invented.

## Common chain anatomy

Most webchat request signatures are a keyed hash over a canonical string assembled from request fields. Variations combine these elements:

| Element | Common form | What to pin down from captures |
|---|---|---|
| Algorithm | HMAC-SHA256 (hex or base64), occasionally plain SHA-256 over `secret + string` | Output length: 64 hex chars = SHA-256 family |
| Canonical string | Ordered field concatenation, e.g. `fieldA + "." + fieldB + "." + timestamp + "." + nonce` | Field set, order, separator, encoding, empty-field handling |
| Timestamp | Unix seconds or milliseconds; sometimes an ISO string | Unit, and the acceptance window (typically ±300 s) |
| Nonce | Random hex/UUID per request | Length, charset, whether the server enforces uniqueness |
| Key / secret | Session-derived token, app-level key in the bundle, or device-bound secret | Where it lives; whether it rotates with the session |
| Binding | Signature may cover the body hash, the path, the model name, or a device/session id | Change-one-field captures reveal the covered set |

## Binding classes and what they imply

- **Static + timestamp only** — implementable once reproduced; the bridge mints nonce and timestamp itself.
- **Body-bound** — implementable; the canonical string must be built after the final payload is serialised, byte-exact (key order and whitespace in JSON can matter if the raw body is hashed).
- **Session-bound** — implementable while the session lives; signature dies with the session.
- **Device-bound** — the key derives from a device fingerprint or stored device secret. IF you cannot extract it from your own session THEN the page must sign: browser-driven workaround.
- **Challenge-bound** — a captcha-issued token is a signed input. The signature is the easy half; the gate is the captcha. Go to the parent skill step 5.

## Tracing procedure

1. **Capture pairs.** Collect at least 3 requests from your own session with full inputs and their signatures. Vary something small between them (message text, then model, then wait 60 s) so field sensitivity is observable.
2. **Bundle search.** In the shipped JS bundle, search for the signature field name first (it is the least ambiguous string), then for `sign`, `hmac`, `createHmac`, `sha256`, `digest` near the chat request builder. Minified bundles: follow the request-construction call site, not global search hits — crypto helpers are everywhere.
3. **Hook or breakpoint.** In devtools, set a breakpoint (or logpoint) in the signing function during one live send from your own session. Record the exact canonical string and key identifier at the moment of signing. This is the ground truth the offline work must match.
4. **Offline reproduction.** Implement the candidate chain in a local script with the captured inputs. Compare byte-for-byte:
   - IF equal THEN the chain is understood; re-run on the other captures to confirm (3/3 expected).
   - IF unequal THEN diff systematically: field order, separator, timestamp unit, encoding of the output (hex vs base64), body serialisation. Change one hypothesis at a time.
5. **Window and nonce tests.** From your own session only: submit with a timestamp offset to find the acceptance window; resubmit an identical (timestamp, nonce, signature) triple to learn whether replay is rejected. Record both results — they shape the bridge's clock and nonce design.
6. **Record.** Write down: algorithm, canonical string template, key source class, window, nonce rules, reproduction evidence (capture count, match count), labelled `verified` with an `observed 2026-12` style date.

## Worked generic example (invented values)

Captured request fields (invented):

```
model    = preview-l
message  = "hello"
ts       = 1765000000          (unix seconds)
nonce    = "9f2ac41b"
sig      = "3d7f…c21a"         (64 hex chars → HMAC-SHA256, hex)
```

Bundle hook shows the canonical string at signing time:

```
canonical = model + "." + ts + "." + nonce + "." + sha256_hex(body_json)
key       = session token (the JWT access token string itself)
sig       = HMAC_SHA256_HEX(key, canonical)
```

Offline check with the captured inputs reproduces `3d7f…c21a` byte-for-byte on 3/3 captures → `verified`.

Assessment of this example chain:

- Covers model + timestamp + nonce + body hash; key is session-derived → class: body-bound + session-bound.
- No challenge token among the inputs → implementable while the session lives.
- Window measured at ±300 s → bridge needs clock sync within ~60 s to leave margin.
- Replay of the same triple rejected → bridge must mint a fresh nonce per request (it would anyway).

## Failure patterns while tracing

| Symptom | Likely cause |
|---|---|
| Signature length is not a standard hash length | Encoding differs (base64 of raw bytes vs hex), or the field is an encrypted blob, not a hash |
| Reproduction matches for one capture, fails for others | A field you treat as constant actually varies (conversation id, device id, body hash) |
| Reproduction never matches despite a plausible canonical string | Key is not what you assumed — re-check the hook output for the actual key argument |
| Signature changes when only the user-agent changes | Fingerprint fields are signed inputs; extraction class drops to device-bound |
| No signing function found in the bundle | Signing happens in a worker, a WASM module, or server-side via a token-issuing endpoint — look for a "prepare"/"token" request before the chat request |

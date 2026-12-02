# Capture & ingest — your own app session

How to capture the session of your own mobile app install and turn it
into bridge config. Load this reference during the capture phase. The
capture contains your own live credentials: handle it like a key file
from the first second.

## 1. Capture methods for your own device

Use the least invasive method that yields a complete session start.

| Method | When it fits | Limits |
|---|---|---|
| In-app HAR export / debug share sheet | The app (or its embedded web layer) offers traffic export or a debug menu | Rare; often partial — may omit native API calls |
| System proxy + mitmproxy with a user-installed CA | Default method: your phone, your network, your CA | Fails where the app pins certificates; modern OS versions restrict user CAs for app traffic — expect partial visibility and plan around what you can see |
| OS-level traffic capture (VPN-based recorder on your own device) | Proxy route is blocked but the OS recorder still logs hosts/metadata | Often metadata-only (hosts, timing) without bodies; enough for base URL, not for headers |
| Emulator proxying | Only for studying request shapes | Attestation often fails in emulators, so an emulator-born account or session may be invalid on the real service — never treat emulator capture as an operable session |

Procedure (proxy method):

1. Put the capture host and the phone on a network you control.
2. Start mitmproxy; install its CA on your phone as a user CA, following
   the OS prompts. Remove the CA when capture work is done.
3. Set the phone's proxy to the capture host. Confirm ordinary traffic
   from the phone appears before opening the app.
4. Cold-start the app and sign in (only if not already signed in — a
   working session should be captured as-is, not re-created).
5. Perform one representative action that reaches the service (load the
   main surface, send one request), so the capture contains a known-good
   call and its response.
6. Save the flow file immediately; stop the proxy; clear the phone proxy.

Caveats, stated plainly:

- Certificate pinning may hide the interesting calls entirely. A capture
  showing only telemetry hosts is a failed capture, not a partial success.
- IF no method yields the session-bearing requests THEN stop: an
  uncapturable session cannot be bridged by this pattern.

## 2. What to extract

From the capture, extract exactly these items — no more, no less:

| Item | Where it appears | Why the bridge needs it |
|---|---|---|
| API base URL (scheme + host + path prefix) | Host/path of the known-good call | All bridge requests target it |
| Session cookie(s) or session token | `Cookie` header or a token field in the sign-in/session response | The session identity itself |
| Auth header shape | Header names carrying the access token on API calls | Bridge must reproduce names exactly |
| Access-token expiry | `exp` on a JWT, an `expires_in` field, or response metadata | Drives the refresh schedule |
| Refresh endpoint + payload shape | The call that exchanges a refresh token for a new access token | The bridge's only renewal path |
| Refresh token | Session/refresh response body or a `Set-Cookie` | The durable credential (see section 4) |
| Required companion headers | Device/app-version headers present on every API call | Missing one is the usual cause of an instant probe failure |
| Attestation evidence | Attestation token/assertion fields, and on which calls they appear (enrolment only vs every call) | Decides whether this pattern is viable at all |

Record the extraction with flow timestamps. Values go to bridge config
only; the extraction notes record field names and locations, not values.

## 3. Redaction discipline before storing

The raw capture is a credential bundle: it holds your session token,
refresh token, and often account identifiers and device ids.

- [ ] Store the raw capture outside the repo, file mode `600`, in one
      named location. No copies in downloads folders, chats, or issues.
- [ ] Before any excerpt leaves the machine (evidence notes, bug reports,
      shared analysis), replace every token, cookie, and account/device
      identifier with a fixed redaction marker that preserves shape only
      (header name, length class, JWT claim names without values).
- [ ] Never commit a capture, a flow file, or an unredacted HAR to any
      repository — including a private one you "will clean later".
- [ ] Delete working copies of the capture once ingest is verified and
      the one archived original is stored.
- [ ] IF a capture is ever shared unredacted by accident THEN treat the
      session as compromised: let it expire or revoke it in the app, and
      capture a fresh session.

## 4. Ingest checklist into bridge config

Bridge config holds one record per captured account:

- [ ] `base_url` — from the known-good call, verbatim.
- [ ] `auth_headers` — header names and the current access token value,
      stored together with `base_url` in the same record (never split
      across files or defaults).
- [ ] `session_cookie` — if the service is cookie-based rather than
      header-based; note which of the two the probe actually used.
- [ ] `refresh_token` — flagged as the durable credential; this is the
      field whose loss ends the bridge.
- [ ] `refresh_endpoint` + payload template — from the captured refresh
      call, with a generic slot where the token value goes.
- [ ] `expires_at` — computed from the access-token expiry; plus the
      planned refresh margin (refresh before expiry, not after).
- [ ] `companion_headers` — app-version/device headers the API requires.
- [ ] `captured_at` + app version + OS version — provenance for the
      record; session mechanics are versioned facts.

Acceptance test, immediately after ingest:

1. One probe call from the bridge config (not from the capture tool) to a
   cheap authenticated endpoint.
2. IF the probe succeeds THEN ingest is verified; proceed to build.
3. IF the probe fails with an auth error THEN a required field is missing
   or stale: re-capture a full cold-start session and diff the field set.
   Do not guess values, reuse tokens from older captures, or mix fields
   from two different captures — a session is one atomic snapshot.

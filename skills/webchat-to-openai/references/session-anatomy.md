# Session Anatomy — Webchat Sessions

Load this reference during workflow steps 2 and 8 of the parent skill. It describes session classes, storage, expiry signals, and what a capture must record.

## Session classes

| Class | Auth carrier | Minted by | Typical storage | Lifetime signal |
|---|---|---|---|---|
| Cookie session | Session cookie(s), often `HttpOnly` | Login POST | Browser cookie jar | Cookie `Expires`/`Max-Age`; server-side idle timeout |
| JWT access/refresh pair | `Authorization: Bearer <access>` | Login or token endpoint | `localStorage`, memory, or cookie | `exp` claim on access token; refresh endpoint behaviour |
| Guest token | Bearer token or cookie, no account | Guest/bootstrap endpoint on page load | Cookie or page state | Short; often minutes; tied to browser fingerprint |

A single webchat service may combine classes: e.g. a cookie for the site plus a JWT for the chat API. Record each carrier separately; the chat endpoint decides which one matters.

## Where each is stored — inspection checklist

- [ ] Cookies: devtools → Application → Cookies. Note name, domain, path, `HttpOnly`, `Secure`, expiry.
- [ ] `localStorage` / `sessionStorage`: look for keys containing `token`, `auth`, `session`, `user`. Note which key the chat request actually uses — presence is not use.
- [ ] Page state: bootstrap JSON embedded in HTML or an early config request often carries the guest token and the model list.
- [ ] Network: filter to the chat endpoint; the `Authorization` header, custom token header, or cookie set on that request is the authoritative carrier.

## Expiry signals

| Signal | Meaning | Action |
|---|---|---|
| `401` on chat endpoint, login endpoint still reachable | Access credential expired | Attempt refresh (JWT) or re-auth (cookie) once |
| `403` with a challenge/login payload | Session downgraded or challenge required | Stop replay; reassess with `signature-and-captcha` |
| `200` but served model is the preview model regardless of selection | Silent downgrade — session lost its tier | Mark session degraded; do not serve |
| Redirect to login page on a data endpoint | Cookie session dead | Re-auth deliberately |
| Refresh returns a new pair and the old pair stops working | Rotation is active | Store the new pair atomically; discard the old |

Silent downgrade is the dangerous case: the lane looks alive while serving a lesser model. Only a served-model check catches it — which is why the verification gate exists.

## Refresh rotation danger

- Many JWT systems rotate the refresh token on every use, and some rotate on every login.
- Re-logging in can invalidate the captured session you were operating — including a session still working in another browser.
- Rules:
  1. Never re-login a working captured session "just to refresh it."
  2. Capture once, store the credential set as one unit, and record its capture time.
  3. IF a refresh succeeds THEN persist the new pair before making any further request.
  4. IF a refresh fails with `invalid_grant` or equivalent THEN assume rotation already happened elsewhere; a fresh deliberate login is the only recovery.
  5. Keep exactly one writer per credential set. Two processes refreshing the same pair will invalidate each other.

## Guest sessions

- A guest token is minted by a bootstrap/guest endpoint, usually on first page load, and bound loosely to the browser profile and egress.
- Guest tier is commonly locked to a single preview model; the model picker may be visible but inert, or sign-in-gated.
- Record the minting request (URL, payload, response field carrying the token) — replaying the mint is usually more durable than replaying one minted token.
- Do not design around minting guest identities in bulk; that is farming (see parent skill Guardrails).

## What to record in a capture

Record these fields for every capture; omit secrets themselves, keep shapes and lifetimes.

| Field | Example of what to note |
|---|---|
| Capture date | `observed 2026-12` plus local timestamp in private notes |
| Chat endpoint | Method + path (host kept in private notes) |
| Auth carrier | Class (cookie / JWT / guest), header or cookie name |
| Token lifetime | `exp - iat` for JWT; cookie expiry; measured time-to-401 |
| Refresh behaviour | Endpoint, rotation yes/no, old credential validity after refresh |
| Model list source | Endpoint or page-state key that carries model names |
| Tier limits observed | Models actually servable, quota text, picker gating |
| Conversation state | Whether a conversation id must be created first, and by which call |
| Required headers | Non-standard headers the chat request carries (names only in shared notes) |

## Decision summary

- IF the carrier is a long-lived cookie (>= 30 min observed) with no per-message token THEN raw-HTTP replay is a candidate.
- IF the carrier is a short-lived guest token (< 5 min) THEN prefer minting per job or a browser-driven lane.
- IF refresh rotation is active THEN the bridge must own the credential exclusively; no manual logins on the side.
- IF expiry presents as silent downgrade THEN add a served-model assertion to every health check, not just a status-code check.

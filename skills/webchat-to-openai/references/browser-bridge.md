# Browser-Driven Bridge Pattern

Load this reference when the parent skill's decision step selects the browser-driven lane, and during workflow steps 7–9.

## When this pattern is the answer

- Every message needs a fresh per-message token, signature, or challenge parameter that the page itself generates.
- Session lifetime is < 5 min, making raw-HTTP replay fragile.
- The chat provider's risk checks reject non-browser clients even with a valid session.

The core idea: do not reproduce the page's secrets. Drive the page and let it produce its own signatures and challenge parameters through its own send path.

## Architecture

```
OpenAI request
  -> bridge HTTP layer (auth, model check, queue)
  -> serialized job queue (one job at a time per profile)
  -> browser driver (Playwright / Chromium, warmed profile)
  -> page's own UI or page-context send function
  -> response observed from page network / DOM stream
  -> SSE translation -> OpenAI response
```

## Profile rules

- One warmed browser profile per account. The profile holds the login; the bridge never extracts and replays its cookies elsewhere.
- Never share a profile directory between two browser instances. Two Chromium processes on one profile directory corrupt storage and cross sessions. This is a hard rule, not a tuning tip.
- One profile = one account = one queue. A second account means a second profile and a second queue.
- Keep the profile on persistent local disk; a profile rebuilt from scratch on every start re-triggers login challenges and fingerprint drift.
- Record per profile: account label, creation date (`observed 2026-12` style), last healthy check, last rebuild.

## Driving the send path

Preference order:

1. **Page-context send function** — call the same internal function the UI calls, from within the page. It produces signatures/challenge parameters itself and returns or streams the response in-page.
2. **UI automation** — type into the composer and click send; read the streamed reply from the DOM or from the page's network responses.
3. **Network observation** — whichever send method is used, capture the chat response from the page's own network traffic where possible; DOM scraping is the fallback (slower, breaks on UI changes).

Rules:

- Select the model through the page's own picker/state, then read back the selected model before sending.
- Start each job in a fresh conversation unless the request explicitly continues one; leaked context contaminates probes and user requests alike.
- Wait on a completion signal from the page (stream end event, stop button disappearing, network done), not on a fixed sleep.

## Serialized queue and timeouts

| Parameter | Value | Notes |
|---|---|---|
| Concurrency per profile | 1 | Hard limit; parallelism comes from more accounts/profiles, not more jobs per profile |
| Job timeout | ~300 s | Covers slow generations plus page overhead |
| Queue wait signalling | Return `429`/`503` with retry hint when the queue is saturated | Do not silently queue unboundedly |
| Job states | `queued -> running -> done / failed / timeout` | Log transitions with timestamps |

- On timeout: fail the job, then run the self-healing check before accepting the next job.
- Never let a second job touch the page while a timed-out job's generation may still be running — the streams will interleave.

## Self-healing

Detect a wedged state when any of these hold:

- Page fails to load the chat UI after 2 reload attempts.
- Send path produces no first token within the job's first-token window (set from observation; 60 s is a sane starting bound).
- Session shows logged-out UI or a silent downgrade to the preview model.
- The browser process is alive but the page context is unresponsive.

Recovery ladder:

1. Reload the page; re-check login state and selected model.
2. Restart the browser process on the same profile.
3. IF login is lost THEN stop and require a deliberate manual re-login. Do not automate credential entry in a loop.
4. IF the profile is corrupt (storage errors, repeated wedge after restart) THEN rebuild the profile from a fresh login and record the rebuild date.

After any recovery step, run one known-good probe message and check the served model before reopening the queue.

## Served-model enforcement

- The UI can silently serve a different model than the one selected (tier downgrade, picker reset after reload, guest lock).
- For every job: read the served model from the response's own metadata (network payload preferred over UI labels).
- IF served model != requested model THEN fail the job, emit no content downstream, and re-roll once with a fresh conversation and re-selected model.
- IF the re-roll also mismatches THEN mark the lane degraded and stop serving that model until a manual check passes.
- Never return the wrong model's output under the requested model's name. That is masking, even when accidental.

## Operational notes

- Headed vs headless: use whichever mode the provider tolerates for your own account; if headless is challenged and headed is not, that observation is evidence about behavior scoring — record it, do not engineer around it at scale.
- Resource budget: one Chromium profile idles at hundreds of MB RAM; size the host for profiles you actually run, and close idle profiles.
- Keep the browser and driver versions pinned together; an unpinned upgrade is a common cause of sudden wedges.
- Log job id, requested model, served model, duration, and outcome for every job. These logs are the evidence base for the verification gate and for dating claims.

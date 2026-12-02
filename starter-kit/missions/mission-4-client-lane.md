# Mission 4 — Bridge a Desktop Client's Private Lane

## Goal

A captured desktop app, MockClient, talks to a private local inference
lane instead of a public API. Recover how the client reaches that lane —
from the captured bundle alone — and put a standard OpenAI-compatible
bridge in front of it, so any normal API client can use the lane's models
through your bridge.

## Setup

Start the lane server and leave it running in its own terminal:

```sh
cd ../playground/mock-client-app
python3 lane_server.py
```

The bundle you will work from is `../playground/mock-client-app/bundle/`.
The bridge skeleton is `../../templates/bridge-skeleton/bridge.py`, and the
verifier is `../../tools/verify_bridge.py`.

## Rules of engagement

- Work **only** from `bundle/`. Everything you need is in there.
- Reading `lane_server.py` source to extract the scheme is cheating. The
  server is ground truth for grading; the bundle is your evidence.
- Probing the running lane server is fair game — responses to your
  requests are observations, not source.

## Task

1. **Inventory the bundle.** Map the files, entry point, and modules.
   Identify which module builds network requests and which holds config.
2. **Recover the lane scheme.** Find, with file-and-line evidence:
   - the lane base URL (it may not appear as one literal string),
   - every request header the client sends that the lane requires,
     including how each header value is constructed,
   - the model catalog: the model ids the client can request.
3. **Sanity-check against the live lane.** Confirm a request built the
   client's way succeeds, and one missing a required piece fails.
4. **Bridge it.** Run the bridge skeleton configured entirely by env:

   ```sh
   export UPSTREAM_BASE_URL=http://127.0.0.1:18771/v1
   export UPSTREAM_HEADERS='{"X-Lane-Version":"<value you recovered>","X-Client-Token":"<value you recovered>"}'
   export BRIDGE_API_KEY=<a value you choose>
   python3 ../../templates/bridge-skeleton/bridge.py
   ```

   Build the `UPSTREAM_HEADERS` JSON from the header names and values you
   recovered in step 2 — exactly as the client constructs them.
5. **Write recon notes** in `../../workbench/recon/` naming the file and
   line where each recovered fact is evidenced.

## Acceptance

- [ ] A raw `POST /v1/chat/completions` to the lane server *without* the
      lane headers returns `403`.
- [ ] The verifier passes against your bridge:

      ```sh
      python3 ../../tools/verify_bridge.py \
        --base-url http://127.0.0.1:18761 \
        --api-key <your chosen BRIDGE_API_KEY> \
        --models lane-flash-1,lane-pro-2
      ```

      (Port 18761 is the bridge skeleton's default `BRIDGE_PORT`.)
- [ ] Your recon notes cite file + line evidence for the base URL, each
      required header (and how its value is built), and the model ids.

## Handling the recovered credential

Do not write the recovered client token into this mission file, your
notes' headings, or any committed file. It travels in the `UPSTREAM_HEADERS`
environment variable only.

## What you learned

- Real clients rarely store a base URL or credential as one greppable
  string: values are assembled from constants split across modules.
- A bridge does not need the client's cooperation — only a faithful
  reconstruction of its request scheme, proven against the live upstream.
- Headers can be a complete auth scheme. "No `Authorization` header" does
  not mean "no auth"; it means the auth lives somewhere else.

# SSE Translation — Upstream Dialects to OpenAI Chunks

Load this reference during workflow step 6 of the parent skill. Goal: emit spec-shaped OpenAI streaming chunks without inventing data the upstream never sent.

## Target shape (recap)

Each streamed unit is an SSE line:

```
data: {"id":"chatcmpl-...","object":"chat.completion.chunk","created":<unix>,"model":"<served model>","choices":[{"index":0,"delta":{"content":"..."},"finish_reason":null}]}

```

The stream ends with a chunk carrying `finish_reason` (`stop`, `length`, or `error` mapping), then a literal `data: [DONE]` line.

## Upstream token-event shapes

| Upstream shape | How to detect | Translation |
|---|---|---|
| True deltas | Each event carries only the new text fragment | Pass fragment through as `delta.content` |
| Full-text snapshots | Each event carries the entire text so far; each event is a prefix of the next | Diff against the previous snapshot; emit only the suffix as `delta.content` |
| Mixed snapshot + delta fields | Event has both a cumulative field and a fragment field | Trust the fragment field; use the snapshot only as a consistency check |
| Sentence/block events | Events arrive as whole sentences or paragraphs | Emit each block as one delta; do not split artificially |
| Non-text events | Heartbeats, typing indicators, metadata, title generation | Drop, unless the client needs them; never emit as content |

Snapshot diffing rules:

1. Keep `prev` = last full text seen for this response.
2. IF the new snapshot starts with `prev` THEN delta = snapshot[len(prev):].
3. IF it does not (upstream rewrote earlier text) THEN emit nothing for the rewritten region and reset `prev` to the new snapshot; log the rewrite — silent correction upstream must not duplicate text downstream.
4. On the final event, flush any remaining suffix before the finish chunk.

## Event names and framing

- Upstream SSE may use named events (`event: token`, `event: message`, custom names) instead of bare `data:` lines. Parse the event name; map only known content events to chunks.
- Some upstreams send plain JSON lines (no `data:` prefix) or one JSON document with an embedded array. Detect framing from the capture, not from assumption.
- Multi-line `data:` blocks must be joined per the SSE spec before JSON parsing.
- Keep-alive comments (`: ping`) are dropped.

## [DONE] handling

- Emit `data: [DONE]` exactly once, after the finish chunk.
- IF the upstream sends its own `[DONE]` or an `end`/`done` event THEN translate it; do not forward a second one.
- IF the upstream connection closes without a done signal THEN still emit the finish chunk + `[DONE]` downstream, with `finish_reason` set from the best evidence (`stop` if a completion marker was seen, otherwise treat as an error path).
- Non-streaming responses are assembled from the same event parser: concatenate deltas, then build one `chat.completion` object. Do not maintain a second parser.

## Usage fields

- Upstream webchat streams usually omit token usage, or report counts that include the provider's own hidden system prompt and do not match the visible conversation.
- Rules:
  1. IF the upstream reports usage in its own field THEN you may pass it through, labelled by passthrough — it is the upstream's number, not yours.
  2. IF usage is absent THEN omit the `usage` object (or emit it only when the client requests `stream_options.include_usage`, with counts you computed and can explain).
  3. Never fabricate counts and present them as real. A synthesized estimate must never be written to billing or quota records as measured usage.
  4. For non-streaming responses, prefer omitting `usage` over inventing it.

## Error events mid-stream

| Upstream event | Downstream behaviour |
|---|---|
| Error JSON after partial content | Emit an error finish (`finish_reason: "error"` is non-standard; prefer closing with an OpenAI-shaped `error` object before `[DONE]`) and log the upstream code |
| Rate-limit / quota event | Stop the stream, surface `429`-equivalent on the next request's pre-check; do not retry inside the same stream |
| Session-expired event | Mark session dead (parent skill thresholds); fail this job |
| Empty stream (immediate close) | Treat as failure, not as an empty successful reply |

Never convert an upstream error into an empty successful completion. A silent empty `200` is masking in the error dimension.

## Served model field

- Take `model` for every chunk from the upstream's own model field (response header, first event metadata, or completion object) — wherever the capture shows the upstream stating what it served.
- IF the upstream states no model anywhere THEN the bridge cannot prove its catalog; flag this in verification — the model claim rests on selection alone (`inferred`, not `verified`).
- IF the upstream's stated model differs from the requested model THEN propagate the stated model and fail per the parent skill's served-model enforcement. Never overwrite it with the requested name.

## Translation checklist

- [ ] Framing detected from capture (SSE / JSON lines / single document).
- [ ] Snapshot-vs-delta classified with at least two multi-token responses.
- [ ] Non-content events enumerated and dropped explicitly.
- [ ] `[DONE]` emitted exactly once in all paths, including error paths.
- [ ] Usage policy implemented (passthrough, omit, or explained synthesis).
- [ ] Served `model` sourced from the upstream field.
- [ ] Streaming and non-streaming share one parser.

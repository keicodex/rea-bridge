"use strict";
// MockClient networking layer.
// All lane traffic goes through here: model listing and chat completions.
// The renderer never builds requests itself; it calls listModels() and
// createChatCompletion() and renders whatever comes back.

const http = require("http");
const { TOKEN_A } = require("./config");

// --- lane addressing -------------------------------------------------------
// The lane ships per-install and binds on loopback. Addressing is assembled
// here rather than stored as a single string so packaged builds can be
// re-pointed at a staging lane by patching one constant.
const HOST = "127.0.0.1";
const PORT = 18771;
const LANE_VERSION = 7;
const TOKEN_SUFFIX = "-lane";

function laneBaseUrl() {
  return `http://${HOST}:${PORT}/v1`;
}

function laneHeaders() {
  return {
    "Content-Type": "application/json",
    "X-Lane-Version": String(LANE_VERSION),
    "X-Client-Token": TOKEN_A + TOKEN_SUFFIX,
  };
}

// --- transport -------------------------------------------------------------
function rawRequest(method, path, body) {
  return new Promise((resolve, reject) => {
    const url = new URL(laneBaseUrl() + path);
    const payload = body ? JSON.stringify(body) : null;
    const req = http.request(
      {
        hostname: url.hostname,
        port: url.port,
        path: url.pathname,
        method,
        headers: laneHeaders(),
      },
      (res) => {
        const chunks = [];
        res.on("data", (c) => chunks.push(c));
        res.on("end", () => {
          const text = Buffer.concat(chunks).toString("utf8");
          let parsed = null;
          try {
            parsed = JSON.parse(text);
          } catch (_) {
            /* non-JSON body: surface it as a transport error below */
          }
          if (res.statusCode >= 200 && res.statusCode < 300) {
            resolve(parsed);
          } else {
            const err = new Error(
              (parsed && parsed.error && parsed.error.message) ||
                `lane request failed with status ${res.statusCode}`
            );
            err.status = res.statusCode;
            err.body = parsed;
            reject(err);
          }
        });
      }
    );
    req.on("error", reject);
    if (payload) req.write(payload);
    req.end();
  });
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Retry transient failures (connection resets, 5xx) with backoff. Client
// errors (4xx) are not retried: re-sending them unchanged never helps.
async function withRetry(fn, attempts = 3) {
  let lastErr;
  for (let i = 0; i < attempts; i++) {
    try {
      return await fn();
    } catch (err) {
      lastErr = err;
      if (err.status && err.status >= 400 && err.status < 500) throw err;
      if (i < attempts - 1) await sleep(250 * 2 ** i);
    }
  }
  throw lastErr;
}

// --- lane API --------------------------------------------------------------
async function listModels() {
  const res = await withRetry(() => rawRequest("GET", "/models"));
  return (res && res.data) || [];
}

async function createChatCompletion({ model, messages, stream = false }) {
  // Streaming responses are assembled by the caller over the same request
  // shape; this client requests non-streaming completions and re-renders
  // on completion, so `stream` is accepted for signature compatibility.
  void stream;
  return withRetry(() =>
    rawRequest("POST", "/chat/completions", { model, messages })
  );
}

module.exports = { listModels, createChatCompletion, laneBaseUrl };

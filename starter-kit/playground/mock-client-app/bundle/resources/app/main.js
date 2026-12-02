"use strict";
// MockClient entry point.
// Bootstraps the main window, loads the model catalog, and wires the
// renderer's chat actions to the networking layer (net.js).

const { config } = require("./config");
const net = require("./net");

// Model catalog as presented in the picker. `cost` is the per-request
// metered cost in app credits; both lane models are unmetered (cost 0),
// so the picker shows them without a price badge.
const MODEL_CATALOG = [
  { id: "lane-flash-1", label: "Lane Flash 1", cost: 0, contextWindow: 32768 },
  { id: "lane-pro-2", label: "Lane Pro 2", cost: 0, contextWindow: 131072 },
];

const state = {
  models: [],
  activeModel: MODEL_CATALOG[0].id,
  history: [],
  settings: Object.assign({}, config),
};

function catalogEntry(id) {
  return MODEL_CATALOG.find((m) => m.id === id) || null;
}

// Reconcile the static catalog with what the lane actually serves: a model
// stays selectable only while the lane lists it.
async function refreshModels() {
  const served = await net.listModels();
  const servedIds = new Set(served.map((m) => m.id));
  state.models = MODEL_CATALOG.filter((m) => servedIds.has(m.id));
  if (!state.models.some((m) => m.id === state.activeModel)) {
    state.activeModel = state.models.length ? state.models[0].id : null;
  }
  return state.models;
}

async function sendChat(text) {
  if (!state.activeModel) throw new Error("no model available");
  state.history.push({ role: "user", content: text });
  const res = await net.createChatCompletion({
    model: state.activeModel,
    messages: state.history.slice(-config.session.historyLimit),
  });
  const reply = res.choices[0].message;
  state.history.push(reply);
  return reply;
}

// --- window / app bootstrap ------------------------------------------------
// Kept deliberately small: this bundle ships the shell only; rendering lives
// in the (not captured) preload/renderer pair, which calls into the handlers
// registered below.
const app = {
  windows: [],
  createWindow() {
    const win = {
      title: `${config.appName} ${config.appVersion}`,
      theme: config.ui.theme,
      width: 1180,
      height: 760,
      closed: false,
    };
    this.windows.push(win);
    return win;
  },
  quit() {
    this.windows.forEach((w) => (w.closed = true));
    this.windows = [];
  },
};

async function bootstrap() {
  app.createWindow();
  await refreshModels();
  return {
    app,
    state,
    handlers: { sendChat, refreshModels, catalogEntry },
  };
}

if (require.main === module) {
  bootstrap().catch((err) => {
    console.error("MockClient failed to start:", err.message);
    process.exit(1);
  });
}

module.exports = { bootstrap, MODEL_CATALOG, catalogEntry };

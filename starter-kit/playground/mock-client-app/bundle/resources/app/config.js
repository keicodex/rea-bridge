"use strict";
// MockClient application configuration.
// Static defaults ship with the bundle; user overrides are merged in from
// the settings store at startup (see main.js).

const TOKEN_A = "mc_7f3a";

const config = {
  appName: "MockClient",
  appVersion: "2.4.1",

  ui: {
    theme: "dark",
    fontScale: 1.0,
    sidebarWidth: 264,
    showTokenCounts: true,
  },

  editor: {
    spellcheck: false,
    wrapLines: true,
    sendOnEnter: true,
  },

  telemetry: {
    enabled: true,
    endpoint: "https://telemetry.invalid/v1/events",
    sampleRate: 0.25,
    batchSize: 20,
  },

  updates: {
    channel: "stable",
    checkOnLaunch: true,
    checkIntervalHours: 12,
  },

  session: {
    historyLimit: 200,
    idleTimeoutMinutes: 45,
  },

  // Short-lived client proof fragment, combined with a suffix by the
  // networking layer when it builds lane requests. Rotates per release.
  clientProof: TOKEN_A,
};

module.exports = { config, TOKEN_A };

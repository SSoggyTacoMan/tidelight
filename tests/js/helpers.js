// Loads a plain-script extension file in a fresh vm context with mocked
// browser globals. Each call gets clean mocks so tests don't share state.
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const ROOT = path.resolve(__dirname, "../..");

function makeMediaQueryList(initialMatches) {
  const listeners = [];
  return {
    matches: initialMatches,
    addEventListener(_event, fn) {
      listeners.push(fn);
    },
    // Test helper: pretend the OS flipped light/dark.
    setMatches(value) {
      this.matches = value;
      for (const fn of listeners) fn();
    },
  };
}

function makeBrowser(storageData = {}) {
  const storageListeners = [];
  const local = {
    data: { ...storageData },
    get(defaults) {
      const out = {};
      for (const [key, fallback] of Object.entries(defaults)) {
        out[key] = key in this.data ? this.data[key] : fallback;
      }
      return Promise.resolve(out);
    },
    set(values) {
      Object.assign(this.data, values);
      return Promise.resolve();
    },
  };
  const calls = { themeUpdates: [], storageSets: local.data };
  return {
    browser: {
      storage: {
        local,
        onChanged: {
          addListener(fn) {
            storageListeners.push(fn);
          },
        },
      },
      theme: {
        update(theme) {
          calls.themeUpdates.push(theme);
          return Promise.resolve();
        },
      },
    },
    calls,
    fireStorageChanged() {
      for (const fn of storageListeners) fn();
    },
  };
}

// A minimal DOM good enough for popup.js: a form with named radio elements
// and a body whose classList toggles.
function makeDocument(elements = {}) {
  const formListeners = [];
  const els = {};
  for (const [name, value] of Object.entries(elements)) {
    els[name] = { name, value };
  }
  const form = {
    elements: els,
    addEventListener(event, fn) {
      if (event === "change") formListeners.push(fn);
    },
    fireChange(name, value) {
      els[name].value = value;
      for (const fn of formListeners) fn({ target: { name, value } });
    },
  };
  const classes = new Set();
  const body = {
    classList: {
      toggle(cls, force) {
        if (force) classes.add(cls);
        else classes.delete(cls);
      },
      contains: (cls) => classes.has(cls),
    },
  };
  return {
    document: {
      querySelector: (sel) => (sel === "form" ? form : null),
      body,
    },
    form,
    body,
  };
}

function loadScript(relativePath, globals) {
  const filename = path.join(ROOT, relativePath);
  const source = fs.readFileSync(filename, "utf8");
  const context = vm.createContext({
    ...globals,
    Promise,
    Object,
    JSON,
    console,
  });
  vm.runInContext(source, context, { filename });
  return context;
}

// The real themes.json the build produces (subset matching src/manifest.json).
function makeThemes() {
  return {
    light: {
      images: { additional_backgrounds: ["images/drift.svg", "images/backdrop.jpg"] },
      properties: { color_scheme: "light", content_color_scheme: "light" },
    },
    dark: {
      images: {
        additional_backgrounds: ["images/dark-drift.svg", "images/dark-backdrop.jpg"],
      },
      properties: { color_scheme: "dark", content_color_scheme: "dark" },
    },
  };
}

module.exports = { makeMediaQueryList, makeBrowser, makeDocument, loadScript, makeThemes };

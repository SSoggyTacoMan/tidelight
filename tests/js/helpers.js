// Loads a plain-script extension file with mocked browser globals. Each call
// gets clean mocks so tests don't share state.
const fs = require("node:fs");
const path = require("node:path");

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

// The extension scripts only read browser globals, so install the mocks on
// globalThis and require a fresh copy of the file each time.
function loadScript(relativePath, globals) {
  const filename = path.join(ROOT, relativePath);
  Object.assign(globalThis, globals);
  delete require.cache[filename];
  require(filename);
}

// themes.json exactly as scripts/build.py's switcher_files() derives it from
// src/manifest.json, freshly parsed so background.js can't mutate a shared copy.
function makeThemes() {
  const manifest = JSON.parse(fs.readFileSync(path.join(ROOT, "src/manifest.json"), "utf8"));
  return { light: manifest.theme, dark: manifest.dark_theme };
}

module.exports = { ROOT, makeMediaQueryList, makeBrowser, makeDocument, loadScript, makeThemes };

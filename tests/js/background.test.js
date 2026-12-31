const test = require("node:test");
const assert = require("node:assert/strict");
const { makeMediaQueryList, makeBrowser, loadScript, makeThemes } = require("./helpers");

function setup({ storage = {}, systemDark = false } = {}) {
  const { browser, calls, fireStorageChanged } = makeBrowser(storage);
  const media = makeMediaQueryList(systemDark);
  const fetched = [];
  const fetch = (url) => {
    fetched.push(url);
    return Promise.resolve({ json: () => Promise.resolve(makeThemes()) });
  };
  loadScript("switcher/background.js", { browser, matchMedia: () => media, fetch });
  return { calls, media, fetched, fireStorageChanged, storage: browser.storage.local };
}

const settle = () => new Promise((resolve) => setTimeout(resolve, 0));
const backgrounds = (calls, i = 0) => calls.themeUpdates[i].images.additional_backgrounds;

test("auto + light system applies the light theme following the system", async () => {
  const { calls, fetched } = setup({ systemDark: false });
  await settle();
  assert.deepEqual(fetched, ["themes.json"]);
  assert.equal(calls.themeUpdates.length, 1);
  assert.equal(backgrounds(calls)[0], "images/drift.svg");
  assert.equal(calls.themeUpdates[0].properties.color_scheme, "system");
  assert.equal(calls.themeUpdates[0].properties.content_color_scheme, "system");
});

test("auto + dark system applies the dark theme", async () => {
  const { calls } = setup({ systemDark: true });
  await settle();
  assert.equal(backgrounds(calls)[0], "images/dark-drift.svg");
});

test("colours=light forces light on a dark system and keeps a fixed color_scheme", async () => {
  const { calls } = setup({ storage: { colours: "light" }, systemDark: true });
  await settle();
  assert.equal(backgrounds(calls)[0], "images/drift.svg");
  assert.equal(calls.themeUpdates[0].properties.color_scheme, "light");
  assert.equal(calls.themeUpdates[0].properties.content_color_scheme, "system");
});

test("colours=dark forces dark on a light system", async () => {
  const { calls } = setup({ storage: { colours: "dark" }, systemDark: false });
  await settle();
  assert.equal(backgrounds(calls)[0], "images/dark-drift.svg");
});

test("shapes=slight rewrites art paths with the -slight suffix", async () => {
  const { calls } = setup({ storage: { shapes: "slight" } });
  await settle();
  assert.deepEqual(backgrounds(calls), ["images/drift-slight.svg", "images/backdrop-slight.jpg"]);
});

test("shapes=hex rewrites dark art paths with the -hex suffix", async () => {
  const { calls } = setup({ storage: { shapes: "hex" }, systemDark: true });
  await settle();
  assert.deepEqual(backgrounds(calls), ["images/dark-drift-hex.svg", "images/dark-backdrop-hex.jpg"]);
});

test("shapes=soft leaves art paths untouched", async () => {
  const { calls } = setup({ storage: { shapes: "soft" } });
  await settle();
  assert.deepEqual(backgrounds(calls), ["images/drift.svg", "images/backdrop.jpg"]);
});

test("a system dark-mode flip re-applies the theme", async () => {
  const { calls, media } = setup({ systemDark: false });
  await settle();
  media.setMatches(true);
  await settle();
  assert.equal(calls.themeUpdates.length, 2);
  assert.equal(backgrounds(calls, 1)[0], "images/dark-drift.svg");
});

test("a storage change re-applies the theme", async () => {
  const { calls, fireStorageChanged, storage } = setup();
  await settle();
  storage.data.shapes = "hex";
  fireStorageChanged();
  await settle();
  assert.equal(calls.themeUpdates.length, 2);
  assert.equal(backgrounds(calls, 1)[0], "images/drift-hex.svg");
});

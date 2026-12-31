const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const assert = require("node:assert/strict");
const { ROOT, makeMediaQueryList, makeBrowser, makeDocument, loadScript } = require("./helpers");

// The DOM mock trusts that popup.html has these radios; check the real file.
test("popup.html has a radio for every choice popup.js and background.js handle", () => {
  const html = fs.readFileSync(path.join(ROOT, "switcher/popup.html"), "utf8");
  const radios = {};
  for (const [, name, value] of html.matchAll(/type="radio" name="(\w+)" value="(\w+)"/g)) {
    (radios[name] ??= []).push(value);
  }
  assert.deepEqual(radios, { shapes: ["soft", "slight", "hex"], colours: ["auto", "light", "dark"] });
});

function setup({ storage = {}, systemDark = false } = {}) {
  const { browser, calls } = makeBrowser(storage);
  const media = makeMediaQueryList(systemDark);
  const { document, form, body } = makeDocument({ shapes: "", colours: "" });
  loadScript("switcher/popup.js", { browser, document, matchMedia: () => media });
  return { calls, media, form, body };
}

const settle = () => new Promise((resolve) => setTimeout(resolve, 0));

test("fills the form from defaults when nothing is saved", async () => {
  const { form } = setup();
  await settle();
  assert.equal(form.elements.shapes.value, "soft");
  assert.equal(form.elements.colours.value, "auto");
});

test("fills the form from saved choices", async () => {
  const { form, body } = setup({ storage: { shapes: "hex", colours: "dark" } });
  await settle();
  assert.equal(form.elements.shapes.value, "hex");
  assert.equal(form.elements.colours.value, "dark");
  assert.equal(body.classList.contains("dark"), true);
});

test("auto previews follow the system", async () => {
  const { body, media } = setup({ systemDark: true });
  await settle();
  assert.equal(body.classList.contains("dark"), true);
  media.setMatches(false);
  assert.equal(body.classList.contains("dark"), false);
});

test("colours=light ignores a dark system", async () => {
  const { body } = setup({ storage: { colours: "light" }, systemDark: true });
  await settle();
  assert.equal(body.classList.contains("dark"), false);
});

test("changing a choice saves it and repaints the previews", async () => {
  const { form, body, calls } = setup();
  await settle();
  form.fireChange("colours", "dark");
  assert.equal(calls.storageSets.colours, "dark");
  assert.equal(body.classList.contains("dark"), true);
  form.fireChange("shapes", "slight");
  assert.equal(calls.storageSets.shapes, "slight");
});

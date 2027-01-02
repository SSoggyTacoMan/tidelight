const test = require("node:test");
const assert = require("node:assert/strict");
const { loadScript } = require("./helpers");

function initOptions(granted) {
  let options;
  loadScript("switcher/sentry-init.js", {
    Sentry: { init: (value) => (options = value) },
    browser: {
      runtime: { getManifest: () => ({ version: "1.2" }) },
      permissions: { getAll: async () => granted },
    },
  });
  return options;
}

test("sends a crash report only when the user allows it", async () => {
  const event = {};
  const send = (granted) => initOptions(granted).beforeSend(event);
  assert.equal(await send({ data_collection: ["technicalAndInteraction"] }), event);
  assert.equal(await send({ data_collection: [] }), null);
  assert.equal(await send({}), null); // Firefox before 140
});

test("leaves out the session ping", () => {
  const defaults = [{ name: "BrowserSession" }, { name: "GlobalHandlers" }];
  assert.deepEqual(initOptions({}).integrations(defaults), [{ name: "GlobalHandlers" }]);
});

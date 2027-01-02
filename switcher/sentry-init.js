// Crash reports only. The DSN is public: it can only send reports.
Sentry.init({
  dsn: "https://956b0785471e9fab5586d81bd0ab3b1f@o4512544192856064.ingest.de.sentry.io/4512621609484368",
  environment: "production",
  release: `tidelight-addon@${browser.runtime.getManifest().version}`,
  // BrowserSession would ping Sentry every time the add-on loads.
  integrations: (defaults) => defaults.filter(({ name }) => name !== "BrowserSession"),
  dataCollection: { userInfo: false },
});

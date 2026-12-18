(function initSentry() {
  const SentryGlobal = globalThis.Sentry;
  const config = globalThis.TIDELIGHT_SENTRY || {};
  if (!SentryGlobal || typeof SentryGlobal.init !== 'function' || !config.dsn) return;

  const integrations =
    typeof SentryGlobal.browserTracingIntegration === 'function'
      ? [SentryGlobal.browserTracingIntegration()]
      : [];

  SentryGlobal.init({
    dsn: config.dsn,
    environment: config.environment || 'production',
    release: config.release || 'tidelight-addon@1.1',
    tracesSampleRate:
      typeof config.tracesSampleRate === 'number' ? config.tracesSampleRate : 0.1,
    integrations,
    dataCollection: { userInfo: false },
  });
})();

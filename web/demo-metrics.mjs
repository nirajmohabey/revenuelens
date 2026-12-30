// Only the portfolio frame loads the Google tag. Never send report values or URLs.
const receiver = 'https://portfolio-niraj-mohabeys-projects.vercel.app';
let started = false;
const actions = new Set([
  'overview','drivers','trends','trust','memo','source','dictionary','export','pdf','audit','trend-data','print',
  'powerbi_preview','powerbi_download','filter','cohorts','invoice','sensitivity','fx','audit-export','cohort-export','trend-table','all-invoices'
]);

export function startDemoMetrics(report) {
  if (started || location.origin !== 'https://revenuelens-five.vercel.app' ||
      navigator.doNotTrack === '1' || navigator.globalPrivacyControl) return;
  if (report !== 'market' && report !== 'lab') return;
  if (location.pathname && !(report === 'lab' ? location.pathname === '/lab.html'
      : ['/', '/index.html'].includes(location.pathname))) return;
  let clientId;
  try {
    const excluded = 'portfolio.analytics.excluded';
    if (location.hash === '#analytics-excluded') sessionStorage.setItem(excluded, '1');
    if (sessionStorage.getItem(excluded) === '1' || localStorage.getItem(excluded) === '1') return;
    clientId = localStorage.getItem('portfolio.demo.client');
    if (!clientId || !/^[a-f0-9-]{36}$/.test(clientId)) {
      clientId = crypto.randomUUID();
      localStorage.setItem('portfolio.demo.client', clientId);
    }
  } catch { return; }

  // Read only the two approved test campaigns after the existing privacy checks.
  // A malformed tag is ordinary traffic, never an opt-out or a way around one.
  function qaCampaign() {
    const query = new URLSearchParams(location.search || "");
    const sources = query.getAll("utm_source");
    const media = query.getAll("utm_medium");
    const explicit = sources.length === 1 && media.length === 1 && media[0] === "test"
      && (sources[0] === "portfolio_qa" || sources[0] === "context_route_qa");
    let source = explicit ? sources[0] : null;
    try {
      const key = "portfolio.demo.qa";
      const previous = sessionStorage.getItem(key);
      const internal = document.referrer.startsWith(location.origin + "/");
      if (source) sessionStorage.setItem(key, source);
      else if (previous === "portfolio_qa" || previous === "context_route_qa") {
        if (internal && !sources.length && !media.length) source = previous;
        else sessionStorage.removeItem(key);
      }
    } catch { /* Keep an explicit test marker even if temporary storage is full. */ }
    return source ? { qaSource: source, qaMedium: "test" } : {};
  }
  function externalReferral() {
    const ref = document.referrer;
    if (!ref || ref.startsWith(receiver + "/") || ref.startsWith(location.origin + "/")) return {};
    // A Google referrer is not proof of organic search. Keep no URL or query.
    const google = /^https:\/\/(?:www\.)?google\.(?:com|co\.uk|ca|co\.in|com\.au|de|fr|in)\//i.test(ref);
    return { externalReferrer: google ? "google" : "other" };
  }
  // Stop for the lifetime of this frame if a privacy preference changes.
  let disabled = false;
  function maySend() {
    if (disabled || frame.isConnected === false) return false;
    try {
      const excluded = "portfolio.analytics.excluded";
      if (location.hash === "#analytics-excluded") sessionStorage.setItem(excluded, "1");
      if (navigator.doNotTrack !== "1" &&
          !("globalPrivacyControl" in navigator && navigator.globalPrivacyControl === true) &&
          sessionStorage.getItem(excluded) !== "1" &&
          localStorage.getItem(excluded) !== "1") return true;
    } catch { /* Treat newly blocked app storage as an exclusion. */ }
    disabled = true;
    frame.remove();
    return false;
  }

  // Only the visible, focused top document can report active time.
  function startDemoClock() {
    const view = document.defaultView;
    if (!view || !frame.isConnected || view.top !== view) return () => {};
    const clock = () => view.performance.now();
    let suspended = false;
    const focused = () => !suspended && document.visibilityState === "visible" && document.hasFocus();
    let foreground = focused();
    let previous = clock();
    let idleAt = previous + 60000;
    let elapsed = 0;
    function accrue() {
      const now = clock();
      if (foreground) elapsed += Math.max(0, Math.min(idleAt, now) - previous);
      previous = now;
    }
    const stop = () => {
      view.clearInterval(timer);
      controller.abort();
    };
    function flush() {
      if (!maySend()) return stop();
      accrue();
      const seconds = Math.min(60, Math.floor(elapsed / 1000));
      if (seconds > 0) {
        elapsed -= seconds * 1000;
        frame.contentWindow?.postMessage({ channel: "portfolio-demo-v1", type: "active", seconds }, receiver);
      }
    }
    function pause() {
      flush();
      foreground = false;
    }
    function transition() {
      flush();
      const next = focused();
      if (next && !foreground) idleAt = previous + 60000;
      foreground = next;
    }
    function interact(event) {
      if (!event.isTrusted || !focused()) return;
      accrue();
      foreground = true;
      idleAt = previous + 60000;
    }
    const controller = new AbortController();
    const options = { signal: controller.signal, passive: true, capture: true };
    for (const name of ["pointerdown", "keydown", "wheel", "touchmove"]) {
      document.addEventListener(name, interact, options);
    }
    document.addEventListener("visibilitychange", transition, options);
    view.addEventListener("focus", transition, { signal: controller.signal });
    view.addEventListener("blur", pause, { signal: controller.signal });
    view.addEventListener("pagehide", () => { suspended = true; pause(); }, options);
    view.addEventListener("pageshow", () => { suspended = false; transition(); }, options);
    const timer = view.setInterval(flush, 20000);
    return () => {
      flush();
      stop();
    };
  }
  const frame = document.createElement('iframe');
  // A zero-height frame triggers GA's scroll threshold on load, before anyone scrolls.
  frame.width = frame.height = '1';
  frame.style.cssText = 'position:fixed;top:0;left:0;border:0;visibility:hidden;pointer-events:none';
  frame.tabIndex = -1;
  frame.ariaHidden = 'true';
  frame.title = 'Anonymous demo statistics';
  frame.referrerPolicy = 'no-referrer';
  frame.src = receiver + '/demo-metrics.html';
  const post = message => frame.contentWindow?.postMessage({channel:'portfolio-demo-v1', ...message}, receiver);
  let ready = false;
  const pending = [];
  function record(action) {
    if (!actions.has(action) || !maySend()) return;
    if (ready) post({type:'action', action});
    else if (pending.length < 20) pending.push(action);
  }
  frame.addEventListener('load', () => {
    if (!maySend()) return;
    post({type:'open', report, clientId, ...qaCampaign(), ...externalReferral(), fromPortfolio:document.referrer.startsWith(receiver + '/'),
      internal:document.referrer.startsWith(location.origin + '/')});
    ready = true;
    startDemoClock();
    pending.splice(0).forEach(record);
  }, {once:true});
  document.body.appendChild(frame);
  started = true;

  document.addEventListener('click', event => {
    if (event.isTrusted === false) return;
    const data = event.target.closest('button, a, [data-month], [data-chart-month]')?.dataset;
    if (!data) return;
    if (data.invoice) record('invoice');
    else if (data.sensitivity !== undefined) record('sensitivity');
    else if (data.month || data.chartMonth || data.sector) record('filter');
    else record(data.view || data.page || data.action);
  }, true);
  document.addEventListener('change', event => {
    if (event.isTrusted === false) return;
    if (['market-month','market-category','market-basis','period-filter','country-filter'].includes(event.target.id)) record('filter');
  });
}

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
    if (!actions.has(action)) return;
    if (ready) post({type:'action', action});
    else if (pending.length < 20) pending.push(action);
  }
  frame.addEventListener('load', () => {
    post({type:'open', report, clientId, fromPortfolio:document.referrer.startsWith(receiver + '/'),
      internal:document.referrer.startsWith(location.origin + '/')});
    ready = true;
    pending.splice(0).forEach(record);
  }, {once:true});
  document.body.appendChild(frame);
  started = true;

  document.addEventListener('click', event => {
    const data = event.target.closest('button, a, [data-month], [data-chart-month]')?.dataset;
    if (!data) return;
    if (data.invoice) record('invoice');
    else if (data.sensitivity !== undefined) record('sensitivity');
    else if (data.month || data.chartMonth || data.sector) record('filter');
    else record(data.view || data.page || data.action);
  }, true);
  document.addEventListener('change', event => {
    if (['market-month','market-category','market-basis','period-filter','country-filter'].includes(event.target.id)) record('filter');
  });
}

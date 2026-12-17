import test from 'node:test';
import assert from 'node:assert/strict';
import {startDemoMetrics} from '../web/demo-metrics.mjs';

test('demo metrics respect exclusions and queue only approved actions after a single open', () => {
  const origin = 'https://revenuelens-five.vercel.app';
  const receiver = 'https://portfolio-niraj-mohabeys-projects.vercel.app';
  const clientId = crypto.randomUUID();
  const handlers = {}, messages = [], frames = [];
  globalThis.location = {origin:'http://localhost:4317'};
  globalThis.sessionStorage = {
    setItem(key, value) { this[key] = value; },
    getItem(key) { return this[key]; }
  };
  globalThis.localStorage = {
    getItem(key) { return key === 'portfolio.demo.client' ? clientId : this.excluded; },
    excluded:'1'
  };
  globalThis.document = {
    referrer:receiver + '/?private=example',
    createElement:() => ({
      style:{},
      addEventListener(type, fn) { handlers[type] = fn; },
      contentWindow:{postMessage(message, target) { assert.equal(target, receiver); messages.push(message); }}
    }),
    body:{appendChild(frame) { frames.push(frame); }},
    addEventListener(type, fn) { handlers[type] = fn; }
  };
  startDemoMetrics('market');
  location.origin = origin;
  startDemoMetrics('market');
  assert.equal(frames.length, 0);
  localStorage.excluded = null;
  location.hash = '#analytics-excluded';
  startDemoMetrics('market');
  location.hash = '';
  startDemoMetrics('lab');
  assert.equal(frames.length, 0);
  delete sessionStorage['portfolio.analytics.excluded'];
  startDemoMetrics('lab');
  startDemoMetrics('lab');
  assert.equal(frames.length, 1);
  assert.equal(frames[0].src, receiver + '/demo-metrics.html');
  assert.equal(frames[0].referrerPolicy, 'no-referrer');
  assert.equal(frames[0].height, '1');
  assert.match(frames[0].style.cssText, /visibility:hidden/);
  assert.equal(frames[0].tabIndex, -1);
  const click = dataset => handlers.click({target:{closest:()=>({dataset})}});
  click({page:'cohorts'});
  click({action:'unknown'});
  assert.deepEqual(messages, []);
  handlers.load();
  click({invoice:'private invoice number'});
  handlers.change({target:{id:'country-filter', value:'private value'}});
  assert.deepEqual(messages.shift(), {channel:'portfolio-demo-v1', type:'open', clientId, report:'lab', fromPortfolio:true, internal:false});
  assert.deepEqual(messages, ['cohorts','invoice','filter'].map(action=>({channel:'portfolio-demo-v1',type:'action',action})));
});

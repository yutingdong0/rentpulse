const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');

const manifest = JSON.parse(fs.readFileSync('extension/manifest.json', 'utf8'));
const code = fs.readFileSync('extension/worker.js', 'utf8');

function browser() {
  const alarms = new Map(), listeners = {}, reloads = [], deliveries = [];
  const tab = {id:7, url:manifest.content_scripts[0].matches[0].slice(0, -1)};
  const hook = name => ({addListener:fn => { listeners[name] = fn; }});
  const storage = () => {
    const values = new Map();
    return {
      get: async key => ({[key]:values.get(key)}),
      set: async items => Object.entries(items).forEach(([key, value]) => values.set(key, value)),
      remove: async key => values.delete(key)
    };
  };
  const chrome = {
    runtime:{id:'local', getManifest:() => manifest,
      onStartup:hook('startup'), onInstalled:hook('installed'), onMessage:hook('message')},
    alarms:{get:async name => alarms.get(name),
      create:async (name, value) => alarms.set(name, {name, scheduledTime:value.when}),
      clear:async name => alarms.delete(name), onAlarm:hook('alarm')},
    tabs:{query:async () => [tab], get:async () => tab,
      reload:async id => reloads.push(id), onRemoved:hook('removed')},
    storage:{local:storage(), session:storage()},
    action:{setBadgeText:() => {}, setTitle:() => {}}
  };
  const context = {chrome, console, Date, URL, fetch:async (...args) => {
    deliveries.push(args); return {ok:true};
  }};
  vm.runInNewContext(code, context);
  return {alarms, listeners, reloads, deliveries, tab, context,
    message:(event, source = tab) => new Promise(resolve => listeners.message(event,
      {id:'local', tab:source, url:source.url}, resolve))};
}

test('observations schedule reloads; challenges defer without delivering inventory', async () => {
  const b = browser();
  await b.message({kind:'plans'});
  const name = 'rentpulse-refresh-7';
  assert.ok(Math.abs(b.alarms.get(name).scheduledTime - Date.now() - 120000) < 1000);
  assert.equal(await b.message({blocked:true}), true);
  const deadline = b.alarms.get(name).scheduledTime;
  assert.ok(Math.abs(deadline - Date.now() - 900000) < 1000);
  await b.message({blocked:true});
  await b.message({kind:'plans'});
  assert.equal(b.alarms.get(name).scheduledTime, deadline);
  const events = b.deliveries.map(([, options]) => JSON.parse(options.body));
  assert.deepEqual(events.filter(event => event.kind === 'plans').map(event => event.tab), [7, 7]);
  const blocked = events.filter(event => event.kind === 'monitor');
  assert.equal(blocked.length, 2);
  assert.ok(blocked.every(event => event.site === 'south' && event.view === 'plans' && event.deadline === deadline));
  vm.runInNewContext(code, {...b.context}); // Service-worker restart preserves alarms.
  await b.message({blocked:true});
  assert.equal(b.alarms.get(name).scheduledTime, deadline);
  await b.listeners.alarm(b.alarms.get(name));
  assert.deepEqual(b.reloads, [7]);
  assert.ok(Math.abs(b.alarms.get(name).scheduledTime - Date.now() - 120000) < 1000);
  await b.message({blocked:true});
  assert.ok(b.alarms.get(name).scheduledTime > Date.now() + 899000);
});

test('navigated tabs are not refreshed; closing a tab clears its alarm', async () => {
  const b = browser();
  await b.message({kind:'plans'});
  b.tab.pendingUrl = 'https://example.com/';
  await b.listeners.alarm(b.alarms.get('rentpulse-refresh-7'));
  assert.equal(b.reloads.length, 0);
  b.tab.url = 'https://example.com/';
  delete b.tab.pendingUrl;
  await b.listeners.alarm(b.alarms.get('rentpulse-refresh-7'));
  assert.equal(b.reloads.length, 0);
  await b.listeners.removed(7);
  assert.equal(b.alarms.size, 0);
  assert.deepEqual(JSON.parse(b.deliveries.at(-1)[1].body), {kind:'monitor', tab:7, closed:true});
});

test('challenge pages produce a blocked signal instead of inventory', async () => {
  for (const [text, widget] of [['Too many requests', null], ['Error 1015: You are being rate limited', null], ['', {}]]) {
    const messages = [];
    vm.runInNewContext(fs.readFileSync('extension/observe.js', 'utf8'), {
      location:{hostname:'thisisourdomain.securerc.co.uk'},
      document:{body:{innerText:text}, querySelector:() => widget},
      MutationObserver:class { observe() {} },
      chrome:{runtime:{sendMessage:async event => { messages.push(event); return true; }}},
      clearTimeout, setTimeout
    });
    assert.equal(messages.length, 1);
    assert.equal(messages[0].blocked, true);
    assert.equal(messages[0].kind, undefined);
  }
});

test('claims each list signal once across simultaneous tabs and restarts', async () => {
  const b = browser();
  const second = {...b.tab, id:8};
  const signal = (count, plan = "20") => ({
    kind:"resultSignal", signal:{key:"20", plan, count}
  });
  assert.deepEqual((await Promise.all([
    b.message(signal(null)), b.message(signal(null), second)
  ])).sort(), ["skip", "verify"]);
  vm.runInNewContext(code, {...b.context});
  assert.equal(await b.message(signal(null)), "skip");
  assert.equal(await b.message(signal("2")), "verify");
  assert.equal(await b.message(signal("2")), "skip");
  assert.equal(await b.message(signal(null, null)), "skip");
  assert.equal(await b.message(signal("2")), "verify");
  assert.equal(await b.message(signal("0")), "skip");
  assert.equal(await b.message(signal("2")), "verify");
});

test('cooldown defers a changed signal without consuming it', async () => {
  const b = browser();
  const event = {kind:"resultSignal", signal:{key:"20", plan:"20", count:"2"}};
  await b.message({blocked:true});
  assert.equal(await b.message(event), "defer");
  await b.listeners.alarm(b.alarms.get('rentpulse-refresh-7'));
  assert.equal(await b.message(event), "verify");
});

test('an opened unit results tab is observed without periodic reloading', async () => {
  const b = browser();
  await b.message({kind:'plans'});
  b.tab.url = b.tab.url.replace('floorplans.aspx', 'availableunits.aspx');
  await b.message({kind:'units'});
  await b.listeners.alarm(b.alarms.get('rentpulse-refresh-7'));
  assert.equal(b.reloads.length, 0);
  assert.equal(JSON.parse(b.deliveries.at(-1)[1].body).kind, 'units');
});

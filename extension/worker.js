const INTERVAL = 2 * 60 * 1000;
const BACKOFF = 15 * 60 * 1000;
const PREFIX = "rentpulse-refresh-";
const matches = chrome.runtime.getManifest().content_scripts[0].matches;

function supported(url) {
  return typeof url === "string" && matches.some(pattern => url.startsWith(pattern.slice(0, -1)));
}

let signalQueue = Promise.resolve();

function claimResult(site, signal) {
  const operation = signalQueue.then(async () => {
    const {key, plan, count} = signal;
    if (typeof key !== "string" || !key || key.length > 300 ||
        (plan !== null && !/^\d+$/.test(plan)) ||
        (count !== null && !/^\d+$/.test(count))) return "skip";
    const storageKey = `result-signal:${site}:${key}`;
    const saved = await chrome.storage.local.get(storageKey);
    const value = JSON.stringify([plan, count]);
    if (saved[storageKey] === value) return "skip";
    await chrome.storage.local.set({[storageKey]:value});
    return plan !== null && count !== "0" ? "verify" : "skip";
  });
  signalQueue = operation.catch(() => {});
  return operation;
}

function isPlanList(url) {
  return supported(url) && new URL(url).pathname.endsWith("/floorplans.aspx");
}

async function schedule(tabId, blocked = false) {
  const name = PREFIX + tabId;
  const alarm = await chrome.alarms.get(name);
  const saved = await chrome.storage.session.get(name);
  const now = Date.now();
  let deadline = saved[name] || 0;
  if (blocked && deadline <= now) {
    deadline = now + BACKOFF;
    await chrome.storage.session.set({[name]:deadline});
  }
  if (deadline > now && alarm?.scheduledTime !== deadline) {
    await chrome.alarms.create(name, {when:deadline});
    return deadline;
  }
  if (alarm) return alarm.scheduledTime;
  const when = now + INTERVAL;
  await chrome.alarms.create(name, {when});
  return when;
}

function post(event) {
  return fetch("http://127.0.0.1:8765/observe", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify(event), redirect: "error", credentials: "omit"
  });
}

async function recover() {
  for (const tab of await chrome.tabs.query({url:matches})) {
    if (isPlanList(tab.url)) await schedule(tab.id);
  }
}
chrome.runtime.onStartup.addListener(() => recover().catch(console.error));
chrome.runtime.onInstalled.addListener(() => recover().catch(console.error));
chrome.tabs.onRemoved.addListener(async tabId => {
  await chrome.storage.session.remove(PREFIX + tabId);
  if (await chrome.alarms.clear(PREFIX + tabId)) {
    await post({kind: "monitor", tab: tabId, closed: true}).catch(() => {});
  }
});
chrome.alarms.onAlarm.addListener(async alarm => {
  if (!alarm.name.startsWith(PREFIX)) return;
  const tabId = Number(alarm.name.slice(PREFIX.length));
  try {
    const tab = await chrome.tabs.get(tabId);
    if (!isPlanList(tab.url) || (tab.pendingUrl && !isPlanList(tab.pendingUrl))) return;
    await chrome.alarms.clear(alarm.name);
    await chrome.storage.session.remove(alarm.name);
    await schedule(tabId);
    await chrome.tabs.reload(tabId, {bypassCache:false});
  } catch (error) {
    console.warn("RentPulse refresh:", error);
  }
});

chrome.runtime.onMessage.addListener((event, sender, reply) => {
  if (!sender.tab || sender.id !== chrome.runtime.id) return;
  if (!supported(sender.url || sender.tab.url)) return;
  const tabId = sender.tab.id;
  function report(text, title) {
    chrome.action.setBadgeText({tabId, text});
    chrome.action.setTitle({tabId, title});
    reply(text === "OK" || text === "WAIT");
  }
  const url = new URL(sender.url || sender.tab.url);
  const site = url.hostname.startsWith("ourdomain-") ? "south" : "diemen";
  if (event.kind === "resultSignal") {
    if (!isPlanList(url.href)) return;
    const name = PREFIX + tabId;
    chrome.storage.session.get(name).then(saved => {
      if (saved[name] > Date.now()) return "defer";
      return claimResult(site, event.signal);
    }).then(reply, () => reply("defer"));
    return true;
  }
  const scheduled = isPlanList(url.href) || event.blocked === true
    ? schedule(tabId, event.blocked === true) : Promise.resolve();
  scheduled.then(async deadline => {
    if (event.blocked === true) {
      const view = url.pathname.endsWith("/availableunits.aspx") ? "units" : "plans";
      const plan = view === "units" ? url.searchParams.get("floorPlans") : null;
      const response = await post({kind: "monitor", tab: tabId, site, view, plan, deadline});
      report(response.ok ? "WAIT" : "OFF", "RentPulse: access challenge; retry in 15 minutes");
      return;
    }
    if (!event.kind) {
      if (isPlanList(url.href)) {
        await post({kind: "monitor", tab: tabId, site, view: "plans", unsupported: true});
      }
      report("?", "RentPulse: no supported table in view");
      return;
    }
    if (event.automatic || event.kind === "verification") {
      try {
        const response = await post(event);
        reply({ok: response.ok, status: response.status});
      } catch {
        reply({ok: false, status: 0});
      }
      return;
    }
    post({...event, tab: tabId}).then(r => r.ok ? report("OK", "RentPulse: observation received")
                       : report("!", "RentPulse: check failed (" + r.status + ")"))
      .catch(() => report("OFF", "Start the RentPulse local service"));
  }).catch(() => report("!", "RentPulse: refresh scheduling failed"));
  return true;
});

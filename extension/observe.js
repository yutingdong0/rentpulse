// Read displayed rental tables only. The worker schedules page reloads.
const site = location.hostname.startsWith("ourdomain-") ? "south" : "diemen";
const visible = el => el.getClientRects().length && getComputedStyle(el).visibility !== "hidden";
const shown = (root, selector) => [...root.querySelectorAll(selector)].filter(visible);
const property = site === "south" ? "187334" : "184283";
const challengeText = /access denied|too many requests|verify you are human|checking your browser|attention required|request blocked|captcha|rate limit exceeded|you are being rate limited|error 1015/i;
const challengeSelector = 'iframe[src*="challenges.cloudflare.com"], iframe[src*="recaptcha"], iframe[src*="hcaptcha"], #challenge-running, #challenge-form';

function availabilityPlan(button) {
  if (!/^check availability(?: \d+)?$/i.test((button.value || button.textContent).trim())) return null;
  const action = button.getAttribute("onclick") || "";
  const match = action.match(/^location\.href = 'availableunits\.aspx\?myOlePropertyId=(\d+)&MoveInDate=' \+ .*? \+ '&floorPlans=(\d+)';$/);
  return match?.[1] === property ? match[2] : null;
}

function shownWithinPanel(element, panel) {
  // An unselected floor-plan panel is hidden by the tab widget. Its rows
  // can still be read, while elements hidden inside the panel stay excluded.
  for (let node = element; node && node !== panel; node = node.parentElement) {
    if (node.hidden || node.getAttribute("aria-hidden") === "true" ||
        getComputedStyle(node).display === "none") return false;
  }
  return true;
}

// Rebuild only the text and control labels needed by the parser.
function fragment(root, isShown = visible) {
  const clean = root.cloneNode(true);
  const originals = [root, ...root.querySelectorAll("*")];
  const copies = [clean, ...clean.querySelectorAll("*")];
  copies.forEach((node, i) => {
    const src = originals[i];
    if (src.matches("script,style,svg,iframe,textarea,select,img,input:not([type=button]):not([type=submit])") ||
        (src.matches("button,input,tr,[hidden]") && !isShown(src))) {
      node.remove();
      return;
    }
    for (const attr of [...node.attributes]) node.removeAttribute(attr.name);
    if (/^(unitrow_|divFPH_|FP_Detail_)\d+$/.test(src.id)) node.id = src.id;
    if (src.matches("button,input") && isShown(src) && !src.disabled &&
        src.getAttribute("aria-disabled") !== "true") {
      const plan = availabilityPlan(src);
      if (plan) node.setAttribute("data-result-plan", plan);
    }
    if (src.matches("input")) {
      node.type = src.type;
      node.value = src.value;
      node.setAttribute("value", src.value);
    }
    if (src.disabled || src.getAttribute("aria-disabled") === "true") node.setAttribute("disabled", "");
  });
  return clean.outerHTML;
}

function comparableUnitResults(query, page = document) {
  const allowed = new Set(["myOlePropertyId", "floorPlans", "MoveInDate", "t"]);
  const dates = query.getAll("MoveInDate");
  return [...query.keys()].every(key => allowed.has(key)) &&
    dates.length <= 1 && (!dates.length || ["", "undefined"].includes(dates[0])) &&
    !page.querySelector("#FtxtMoveInDate")?.value &&
    !page.querySelector("#FtxtMaxRent")?.value;
}

function read() {
  if (challengeText.test(document.body.innerText) || document.querySelector(challengeSelector)) {
    return {blocked:true};
  }
  if (location.pathname.endsWith("/availableunits.aspx")) {
    const query = new URLSearchParams(location.search);
    return readUnits(document, query, visible, comparableUnitResults(query));
  }
  const plans = shown(document,"table").filter(t => /Floor Plan/i.test(t.rows[0]?.textContent) &&
    /Availability/i.test(t.rows[0]?.textContent));
  if (plans.length !== 1) return {};
  const table = plans[0];
  const headers = [...table.rows[0].cells].map(cell => cell.textContent.trim().toLowerCase());
  const nameColumn = headers.indexOf("floor plan");
  const actionColumn = headers.indexOf("availability");
  const resultSignals = [];
  if (nameColumn >= 0 && actionColumn >= 0) {
    for (const row of [...table.rows].slice(1).filter(visible)) {
      const key = row.cells[nameColumn]?.textContent.trim().replace(/\s+/g, " ").toLowerCase();
      const cell = row.cells[actionColumn];
      if (!key || !cell) continue;
      const signal = availabilitySignal(cell, visible, availabilityPlan);
      if (signal) resultSignals.push({key, ...signal});
    }
  }
  return {site, kind:"plans", html:fragment(table), resultSignals};
}

function readUnits(root, query, isShown, comparable) {
  const tables = [...root.querySelectorAll('table[id^="divFPH_"]')].filter(isShown);
  const headings = [...root.querySelectorAll("h3")].filter(
    h => isShown(h) && /Floor Plan\s*:/i.test(h.textContent)
  );
  if (tables.length !== 1 || headings.length !== 1 ||
      query.getAll("floorPlans").length !== 1 || query.getAll("myOlePropertyId").length !== 1) return {};
  const beds = headings[0].textContent.match(/-\s*(\d+)\s+Bedrooms?\b/i);
  if (!beds) return {};
  return {site, kind:"units", plan:query.get("floorPlans"), property:query.get("myOlePropertyId"),
    beds:Number(beds[1]), comparable,
    html:fragment(headings[0], isShown) + fragment(tables[0], isShown)};
}

function pageBlocked(page) {
  return challengeText.test(page.body?.innerText ?? page.textContent ?? "") ||
    Boolean(page.querySelector(challengeSelector));
}

async function submitVerification(result) {
  try {
    const reply = await chrome.runtime.sendMessage({...result, automatic:true});
    if (reply?.ok) return "";
    return reply?.status ? `接收端拒绝（HTTP ${reply.status}）` : "接收端连接失败";
  } catch {
    return "接收端连接失败";
  }
}

async function verifyPlan(plan) {
  const url = new URL("availableunits.aspx", location.href);
  url.search = new URLSearchParams({myOlePropertyId: property, floorPlans: plan});
  let failure = "";
  let blocked = false;
  let markup;
  try {
    const response = await fetch(url, {redirect:"manual", signal:AbortSignal.timeout(10000)});
    blocked = [403, 429].includes(response.status);
    if (response.ok) markup = await response.text();
    else if (!blocked) failure = response.status
      ? `结果页加载失败（HTTP ${response.status}）` : "结果页加载失败（跳转）";
  } catch {
    failure = "结果页加载失败（网络或超时）";
  }
  let result;
  if (markup !== undefined) {
    try {
      const template = document.createElement("template");
      template.innerHTML = markup;
      const page = template.content;
      for (const node of page.querySelectorAll("script,style,noscript")) node.remove();
      blocked = pageBlocked(page);
      if (!blocked) {
        const isShown = el => !el.closest('[hidden],[aria-hidden="true"],[style*="display:none"],[style*="display: none"],[style*="visibility:hidden"],[style*="visibility: hidden"]');
        result = readUnits(page, url.searchParams, isShown, true);
        if (!result.kind) failure = "结果页解析失败（缺少可识别的房型标题或房源表）";
      }
    } catch {
      failure = "结果页解析失败（页面结构异常）";
    }
  }
  if (result?.kind) {
    failure = await submitVerification(result);
  }
  if (blocked) {
    failure = "遇到访问限制，暂停核查";
    await chrome.runtime.sendMessage({blocked:true});
  }
  if (failure) {
    const reply = await chrome.runtime.sendMessage({site, kind:"verification", plan, failure});
    if (!reply?.ok) console.warn("RentPulse:", failure, "(无法写入本机历史)");
  }
  return !blocked;
}

function availabilitySignal(root, isShown, planForButton) {
  const signals = new Map();
  for (const button of root.querySelectorAll("button,input")) {
    if (!isShown(button) || button.disabled || button.getAttribute("aria-disabled") === "true") continue;
    const label = (button.value || button.textContent).trim().replace(/\s+/g, " ").toLowerCase();
    const available = label.match(/^check availability(?: (\d+))?$/);
    if (available) {
      const plan = planForButton(button);
      if (!plan) return null;
      const count = available[1] ? available[1].replace(/^0+(?=\d)/, "") : null;
      signals.set(JSON.stringify([plan, count]), {plan, count});
    } else if (label === "fully booked" || label === "get notified") {
      signals.set("closed", {plan:null, count:null});
    }
  }
  return signals.size === 1 ? signals.values().next().value : null;
}

function readSouthPlans() {
  const tabs = shown(document, '[role="tab"][aria-controls^="FP_Detail_"]');
  return tabs.filter(tab => /^FP_Detail_\d+$/.test(tab.getAttribute("aria-controls"))).map(tab => {
    const id = tab.getAttribute("aria-controls");
    const panels = document.querySelectorAll(`[id="${id}"]`);
    if (panels.length !== 1) return {};
    const panel = panels[0];
    const isShown = el => shownWithinPanel(el, panel);
    const key = id.slice("FP_Detail_".length);
    const signal = availabilitySignal(panel, isShown, () => key);
    return {site, kind:"plans", html:fragment(panel, isShown),
      resultSignals: signal ? [{key, ...signal}] : []};
  });
}

const last = new Map();
let coolingDown = false;
let timer, retry, checking = false, pending = false;
async function check() {
  if (coolingDown) return;
  if (checking) {
    pending = true;
    return;
  }
  checking = true;
  clearTimeout(retry);
  let failed = false;
  try {
    const result = read();
    const scanSouth = !result.blocked && site === "south" &&
      location.pathname.endsWith("/floorplans.aspx");
    const observations = scanSouth ? readSouthPlans() : [result];
    // Send missing panels last so the badge reflects partial coverage.
    const entries = observations.map((event, index) => ({event, index}))
      .sort((a, b) => Number(Boolean(b.event.kind)) - Number(Boolean(a.event.kind)));
    const ready = [];
    for (const {event, index} of entries) {
      const key = JSON.stringify(event);
      if (last.get(index) === key || await chrome.runtime.sendMessage(event)) {
        last.set(index, key);
        ready.push(...(event.resultSignals || []));
        if (event.blocked) coolingDown = true;
      }
      else {
        last.delete(index);
        failed = true;
      }
    }
    const counts = new Map();
    for (const {key} of ready) counts.set(key, (counts.get(key) || 0) + 1);
    for (const signal of ready) {
      if (counts.get(signal.key) !== 1) continue;
      const decision = await chrome.runtime.sendMessage({kind:"resultSignal", signal});
      if (decision === "defer") break;
      if (decision !== "verify") continue;
      const {plan} = signal;
      if (!await verifyPlan(plan)) {
        coolingDown = true;
        break;
      }
    }
  } catch {
    failed = true;
  } finally {
    checking = false;
    if (pending) {
      pending = false;
      check();
    } else if (failed) {
      retry = setTimeout(check, 30000);
    }
  }
}
new MutationObserver(() => {
  clearTimeout(timer);
  timer = setTimeout(check, 600);
}).observe(document.body,{subtree:true, childList:true, characterData:true,
  attributes:true,attributeFilter:["hidden","class","style","disabled","aria-disabled","value"]});
check();

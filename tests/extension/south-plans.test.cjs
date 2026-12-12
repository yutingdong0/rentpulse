const {test} = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");

const code = fs.readFileSync("extension/observe.js", "utf8");
const ids = ["FP_Detail_1114767", "FP_Detail_1114768", "FP_Detail_3"];

function loadPage({missing, blocked = false} = {}) {
  const messages = [];
  const panels = new Map(ids.map((id, index) => {
    const action = index === 1 ? "Check availability" : "Fully booked";
    const panel = {
      id,
      getClientRects: () => [], // Both target panels are unselected.
      querySelectorAll: () => [],
      matches: () => false,
      getAttribute: () => null,
      cloneNode: () => ({
        attributes: [],
        removeAttribute() {},
        querySelectorAll: () => [],
        get outerHTML() {
          return `<section id="${this.id}"><h2>${index ? "1 Bed Superior" : "1 Bedroom"}</h2><table><tr><td>Bed</td><td>1</td></tr></table><button>${action}</button></section>`;
        }
      })
    };
    return [id, panel];
  }));

  const document = {
    body: {innerText: blocked ? "Too many requests" : ""},
    querySelector: () => null,
    querySelectorAll(selector) {
      const id = ids.find(candidate => selector.includes(candidate));
      if (selector.startsWith("[role")) {
        return ids.map(id => ({getClientRects: () => [1], getAttribute: () => id}));
      }
      if (!id || id === missing) return [];
      return [panels.get(id)];
    }
  };
  vm.runInNewContext(code, {
    location: {hostname: "ourdomain-amsterdam-south-east-rentcafewebsiteuk.securerc.co.uk",
      pathname: "/onlineleasing/shell-ourdomain-amsterdam-south-east/floorplans.aspx"},
    document,
    getComputedStyle: () => ({visibility: "visible", display: "block"}),
    MutationObserver: class { observe() {} },
    chrome: {runtime: {sendMessage: async event => {
      messages.push(event);
      return Boolean(event.kind || event.blocked);
    }}},
    clearTimeout() {},
    setTimeout() {}
  });
  return messages;
}

test("a South East load posts all unselected panels", async () => {
  const messages = loadPage();
  await new Promise(setImmediate);
  assert.equal(messages.length, 3);
  assert.ok(messages.every(event => event.site === "south" && event.kind === "plans"));
  assert.match(messages[0].html, /FP_Detail_1114767.*Fully booked/);
  assert.match(messages[1].html, /FP_Detail_1114768.*Check availability/);
});

test("a missing South East plan does not prevent the other from being checked", async () => {
  const messages = loadPage({missing: ids[0]});
  await new Promise(setImmediate);
  assert.equal(messages.length, 3);
  assert.match(messages[0].html, /FP_Detail_1114768/);
  assert.equal(messages[2].kind, undefined);
});

test("a blocked South East page sends only the backoff signal", async () => {
  const messages = loadPage({blocked: true});
  await new Promise(setImmediate);
  assert.equal(messages.length, 1);
  assert.equal(messages[0].blocked, true);
});

test("only unfiltered first-page results are comparable", () => {
  const fields = {};
  const context = vm.createContext({
    location: {hostname: "thisisourdomain.securerc.co.uk"},
    document: {
      body: {innerText: "Too many requests"},
      querySelector: selector => fields[selector]
    },
    MutationObserver: class { observe() {} },
    chrome: {runtime: {sendMessage: async () => true}},
    URLSearchParams, clearTimeout, setTimeout
  });
  vm.runInContext(code, context);
  const compare = query => vm.runInContext(
    `comparableUnitResults(new URLSearchParams(${JSON.stringify(query)}))`, context
  );
  assert.equal(compare("floorPlans=20&myOlePropertyId=10&MoveInDate=undefined&t=0.1"), true);
  assert.equal(compare("floorPlans=20&myOlePropertyId=10&MoveInDate=2027-01-01"), false);
  assert.equal(compare("floorPlans=20&myOlePropertyId=10&page=2"), false);
  fields["#FtxtMaxRent"] = {value: "1800"};
  assert.equal(compare("floorPlans=20&myOlePropertyId=10"), false);
});

test("uses a Diemen row's official destination without executing its handler", () => {
  const button = {
    textContent: "CHECK AVAILABILITY 1",
    getAttribute: () => "location.href = 'availableunits.aspx?myOlePropertyId=184283&MoveInDate=' + $('#FltxtMoveInDate').val() + '&t=' + Math.random() + '&floorPlans=40';"
  };
  const context = vm.createContext({
    location: {hostname: "thisisourdomain.securerc.co.uk"},
    document: {body:{innerText: "Too many requests"}, querySelector: () => null},
    MutationObserver: class { observe() {} },
    chrome: {runtime: {sendMessage: async () => true}},
    clearTimeout, setTimeout, button
  });
  vm.runInContext(code, context);
  assert.equal(vm.runInContext("availabilityPlan(button)", context), "40");
  button.textContent = "Get Notified";
  assert.equal(vm.runInContext("availabilityPlan(button)", context), null);
  button.textContent = "Check Availability";
  button.getAttribute = () => "location.href = 'https://other.invalid/?floorPlans=40';";
  assert.equal(vm.runInContext("availabilityPlan(button)", context), null);
});

test("verification reports a remote loading error and preserves cooldown behavior", async () => {
  const events = [];
  let status = 502;
  const context = vm.createContext({
    location: {hostname:"thisisourdomain.securerc.co.uk",
      href:"https://thisisourdomain.securerc.co.uk/example/floorplans.aspx"},
    document: {body:{innerText:"Too many requests"}, querySelector: () => null},
    MutationObserver: class { observe() {} },
    chrome: {runtime: {sendMessage: async event => {
      events.push(event);
      return {ok:true};
    }}},
    fetch: async () => ({status, ok:false}),
    URL, URLSearchParams, AbortSignal, clearTimeout, setTimeout
  });
  vm.runInContext(code, context);
  assert.equal(await vm.runInContext('verifyPlan("40")', context), true);
  assert.equal(events.at(-1).failure, "结果页加载失败（HTTP 502）");
  status = 429;
  assert.equal(await vm.runInContext('verifyPlan("40")', context), false);
  assert.equal(events.at(-2).blocked, true);
  assert.equal(events.at(-1).failure, "遇到访问限制，暂停核查");
});

test("verification distinguishes page parse failure from receiver rejection", async () => {
  const events = [];
  const page = {textContent:"", querySelector: () => null, querySelectorAll: () => []};
  const context = vm.createContext({
    location:{hostname:"thisisourdomain.securerc.co.uk",
      href:"https://thisisourdomain.securerc.co.uk/example/floorplans.aspx"},
    document:{body:{innerText:"Too many requests"}, querySelector: () => null,
      createElement: () => ({content:page})},
    MutationObserver: class { observe() {} },
    chrome:{runtime:{sendMessage: async event => {
      events.push(event);
      return event.automatic ? {ok:false,status:422} : {ok:true};
    }}},
    fetch: async () => ({ok:true,text:async () => "<h1>Unexpected layout</h1>"}),
    URL, URLSearchParams, AbortSignal, clearTimeout, setTimeout
  });
  vm.runInContext(code, context);
  await vm.runInContext('verifyPlan("40")', context);
  assert.match(events.at(-1).failure, /^结果页解析失败/);
  assert.equal(await vm.runInContext('submitVerification({kind:"units"})', context),
    "接收端拒绝（HTTP 422）");
});

test("uses the displayed count and recognizes explicitly closed plans", () => {
  const button = {
    textContent:"Check Availability 02",
    getAttribute: () => null
  };
  const root = {querySelectorAll: () => [button]};
  const context = vm.createContext({
    location:{hostname:"thisisourdomain.securerc.co.uk"},
    document:{body:{innerText:"Too many requests"}, querySelector: () => null},
    MutationObserver: class { observe() {} },
    chrome:{runtime:{sendMessage:async () => true}},
    clearTimeout, setTimeout, root
  });
  vm.runInContext(code, context);
  const read = () => vm.runInContext(
    'JSON.stringify(availabilitySignal(root, () => true, () => "40"))', context
  );
  assert.equal(read(), '{"plan":"40","count":"2"}');
  button.textContent = "Check Availability";
  assert.equal(read(), '{"plan":"40","count":null}');
  button.textContent = "Get Notified";
  assert.equal(read(), '{"plan":null,"count":null}');
  button.textContent = "Loading...";
  assert.equal(read(), "null");
});

test("an accepted result with no rent makes one network request", async () => {
  const events = [];
  let requests = 0;
  const page = {textContent:"", querySelector: () => null, querySelectorAll: () => []};
  const context = vm.createContext({
    location:{hostname:"thisisourdomain.securerc.co.uk",
      href:"https://thisisourdomain.securerc.co.uk/example/floorplans.aspx"},
    document:{body:{innerText:"Too many requests"}, querySelector: () => null,
      createElement: tag => {
        assert.equal(tag, "template");
        return {content:page};
      }},
    MutationObserver: class { observe() {} },
    chrome:{runtime:{sendMessage:async event => { events.push(event); return {ok:true}; }}},
    fetch: async () => {
      requests++;
      return {ok:true,text:async () => ""};
    },
    URL, URLSearchParams, AbortSignal, clearTimeout, setTimeout
  });
  vm.runInContext(code, context);
  vm.runInContext('readUnits = () => ({kind:"units", html:"<table></table>"})', context);
  assert.equal(await vm.runInContext('verifyPlan("40")', context), true);
  assert.equal(requests, 1);
  assert.equal(events.at(-1).automatic, true);
});

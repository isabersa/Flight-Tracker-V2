const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");


function setup(fetchHandler) {

  const elements = new Map();

  const requests = [];


  function element(id) {

    if (!elements.has(id)) {

      elements.set(id, {

        hidden: true,

        disabled: false,

        textContent: "",

        dataset: {}
      });
    }

    return elements.get(id);
  }


  const context = vm.createContext({

    module: { exports: {} },

    console: {
      error() {}
    },

    document: {
      getElementById: element
    },

    AbortSignal,

    DIM_AFTER_S: 30,

    setTimeout() {},

    fetch(url, options) {

      requests.push({ url, options });

      return fetchHandler(url, options);
    }
  });


  const source = fs.readFileSync(

    path.join(__dirname, "../frontend/app.js"),

    "utf8"
  );


  vm.runInContext(source, context);

  vm.runInContext(
    "planes = { update() {} };",
    context
  );


  return {

    button: element("resume-tracking"),

    message: element("message"),

    requests,

    refresh() {

      return vm.runInContext(
        "refreshStatus()",
        context
      );
    },

    resume() {

      return vm.runInContext(
        "resumeTracking()",
        context
      );
    },

    enableMock() {

      vm.runInContext(

        `mockSource = () => ({
          aircraft: [],
          last_updated: new Date().toISOString(),
          can_resume: true
        });`,

        context
      );
    }
  };
}


function snapshot(canResume) {

  return {

    ok: true,

    async json() {

      return {

        aircraft: [],

        last_updated: new Date().toISOString(),

        status: canResume ? "paused" : "ready",

        can_resume: canResume
      };
    }
  };
}


// Test 1: Button follows backend permissions.
test("Resume button follows backend state", async () => {

  let allowed = false;

  const s = setup(
    async () => snapshot(allowed)
  );


  await s.refresh();

  assert.equal(s.button.hidden, true);


  allowed = true;

  await s.refresh();

  assert.equal(s.button.hidden, false);


  allowed = false;

  await s.refresh();

  assert.equal(s.button.hidden, true);
});


// Test 2: Resume sends a JSON POST request.
test("Resume sends the correct POST request", async () => {

  const s = setup(
    async () => ({ ok: true, status: 202 })
  );

  s.button.hidden = false;


  await s.resume();


  assert.equal(s.requests.length, 1);

  assert.equal(s.requests[0].url, "/api/resume");

  assert.equal(s.requests[0].options.method, "POST");

  assert.equal(
    s.requests[0].options.headers["Content-Type"],
    "application/json"
  );

  assert.equal(s.button.hidden, true);

  assert.equal(s.button.disabled, false);
});


// Test 3: Repeated taps send only one request.
test("Resume prevents duplicate requests", async () => {

  let finish;

  const s = setup(() => new Promise(resolve => {

    finish = resolve;
  }));


  s.button.hidden = false;

  const first = s.resume();

  assert.equal(s.button.disabled, true);


  await s.resume();

  assert.equal(s.requests.length, 1);


  finish({ ok: true, status: 202 });

  await first;

  assert.equal(s.button.hidden, true);
});


// Test 4: Mock mode never permits resuming.
test("Resume button remains hidden in mock mode", async () => {

  const s = setup(
    async () => ({ ok: true })
  );

  s.enableMock();

  await s.refresh();

  assert.equal(s.button.hidden, true);


  await s.resume();

  assert.equal(s.requests.length, 0);
});


// Test 5: Failed resume requests recover safely.
test("Failed resume request restores button state", async () => {

  const s = setup(
    async () => ({ ok: false, status: 409 })
  );

  s.button.hidden = false;


  await s.resume();


  assert.equal(s.button.disabled, false);

  assert.equal(s.button.hidden, true);

  assert.equal(
    s.message.textContent,
    "Unable to resume - checking status"
  );
});


// Test 6: Ignore outdated responses after resuming.
test("Outdated polling response cannot show resume button", async () => {

  let finishRefresh;

  const s = setup((url) => {

    if (url === "/api/resume") {

      return Promise.resolve({
        ok: true,
        status: 202
      });
    }

    return new Promise(resolve => {

      finishRefresh = resolve;
    });
  });


  s.button.hidden = false;

  const pendingRefresh = s.refresh();


  await s.resume();


  finishRefresh(snapshot(true));

  await pendingRefresh;


  assert.equal(s.button.hidden, true);
});
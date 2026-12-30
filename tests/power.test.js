const test = require("node:test");
const assert = require("node:assert/strict");

const {
  requestPowerAction,
  initializePowerControls
} = require("../frontend/power.js");


function response(data, status = 200) {

  return {

    ok: status >= 200 && status < 300,

    status,

    json: async () => data

  };
}


// Simulated touchscreen elements.
async function setup(
  mode = "simulate",
  actionHandler = action => response({
    status: "simulated",
    action
  })
) {

  const elements = {};
  const calls = [];

  const names = [
    "open", "dialog", "menu", "confirm",
    "confirm-text", "message", "restart",
    "shutdown", "execute", "back", "close"
  ];

  for (const name of names) {

    elements[name] = {

      hidden: ["open", "confirm"].includes(name),

      disabled: false,

      textContent: "",

      opened: false,

      listeners: {},

      addEventListener(event, handler) {

        this.listeners[event] = handler;
      },

      showModal() {

        this.opened = true;
      },

      close() {

        this.opened = false;
      }

    };
  }


  const doc = {

    getElementById(id) {

      return elements[
        id.replace("device-power-", "")
      ];
    }

  };


  async function fetcher(url, options) {

    calls.push({ url, options });

    if (url === "/api/device/power") {

      return response({

        enabled: mode !== "disabled",

        mode

      });
    }

    return actionHandler(
      url.split("/").pop()
    );
  }


  await initializePowerControls(doc, fetcher);


  function click(name) {

    return elements[name].listeners.click();
  }


  function actionCalls() {

    return calls.filter(
      call => call.options.method === "POST"
    );
  }


  return {
    elements,
    click,
    actionCalls
  };
}


// Test 1: Correct POST request and confirmation header.
test("sends confirmed power request", async () => {

  const result = await requestPowerAction(

    "shutdown",

    async (url, options) => {

      assert.equal(
        url,
        "/api/device/power/shutdown"
      );

      assert.equal(options.method, "POST");

      assert.equal(
        options.headers["X-Flight-Tracker-Power"],
        "confirm"
      );

      return response({
        status: "simulated",
        action: "shutdown"
      });
    }
  );

  assert.equal(result.status, "simulated");
});


// Test 2: Unsupported actions are never submitted.
test("rejects invalid action", async () => {

  await assert.rejects(
    requestPowerAction(
      "invalid",
      async () => {
        throw new Error("Unexpected fetch");
      }
    ),
    /Invalid power action/
  );
});


// Test 3: Failed HTTP requests are rejected.
test("rejects denied power request", async () => {

  await assert.rejects(
    requestPowerAction(
      "restart",
      async () => response({}, 403)
    ),
    /403/
  );
});


// Test 4: Disabled controls remain hidden.
test("hides disabled power controls", async () => {

  const ui = await setup("disabled");

  assert.equal(ui.elements.open.hidden, true);

  assert.equal(ui.actionCalls().length, 0);
});


// Test 5: No request before confirmation.
test("requires explicit confirmation", async () => {

  const ui = await setup();

  ui.click("open");

  assert.equal(ui.elements.dialog.opened, true);

  ui.click("shutdown");

  assert.equal(ui.elements.confirm.hidden, false);

  assert.equal(ui.actionCalls().length, 0);

  await ui.click("execute");

  assert.equal(ui.actionCalls().length, 1);

  assert.match(
    ui.elements.message.textContent,
    /Simulation successful/
  );
});


// Test 6: Cancelling does not execute an action.
test("back button cancels confirmation", async () => {

  const ui = await setup();

  ui.click("open");
  ui.click("restart");
  ui.click("back");
  ui.click("close");

  assert.equal(ui.elements.dialog.opened, false);

  assert.equal(ui.actionCalls().length, 0);
});


// Test 7: Duplicate confirmation taps are blocked.
test("prevents duplicate power requests", async () => {

  let complete;

  const ui = await setup(
    "simulate",
    () => new Promise(resolve => {
      complete = resolve;
    })
  );

  ui.click("open");
  ui.click("shutdown");

  const first = ui.click("execute");

  await ui.click("execute");

  assert.equal(ui.actionCalls().length, 1);

  complete(response({
    status: "simulated",
    action: "shutdown"
  }));

  await first;
});


// Test 8: Scheduled shutdown locks the controls.
test("locks controls after scheduling", async () => {

  const ui = await setup(

    "system",

    action => response({
      status: "scheduled",
      action,
      delay_seconds: 5
    })

  );

  ui.click("open");
  ui.click("shutdown");

  await ui.click("execute");

  assert.equal(ui.elements.open.disabled, true);

  assert.equal(ui.elements.close.disabled, true);

  assert.match(
    ui.elements.message.textContent,
    /Shutting down/
  );

  assert.equal(ui.actionCalls().length, 1);
});


// Test 9: Unexpected responses are rejected.
test("rejects unexpected power response", async () => {

  await assert.rejects(
    requestPowerAction(
      "shutdown",
      async () => response({
        status: "scheduled",
        action: "restart"
      })
    ),
    /Unexpected power response/
  );
});
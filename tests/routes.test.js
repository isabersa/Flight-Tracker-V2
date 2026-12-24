const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const {
  createMockSource
} = require("../frontend/mock.js");


// Create a simulated browser environment.
function setup() {

  const elements = new Map();


  function element(id) {

    if (!elements.has(id)) {

      elements.set(id, {

        textContent: "",
        hidden: false,
        dataset: {},

        removeAttribute(name) {

          delete this[name];
        }
      });
    }

    return elements.get(id);
  }


  const context = vm.createContext({

    document: {

      getElementById: element
    }
  });


  const source = fs.readFileSync(

    path.join(__dirname, "../frontend/panel.js"),

    "utf8"
  );


  vm.runInContext(source, context);


  const renderRoute = vm.runInContext(
    "renderRoute",
    context
  );


  const renderPanel = vm.runInContext(
    "renderPanel",
    context
  );


  const plane = {

    on_ground: false,

    route: {

      origin: {

        icao: "MMPR",
        code: "PVR",
        city: "Puerto Vallarta"
      },

      destination: {

        icao: "CYYZ",
        code: "YYZ",
        city: "Toronto"
      },

      direction: "arrival",

      source: "vrs_standing_data",

      estimated: true
    }
  };


  return {
    element,
    renderRoute,
    renderPanel,
    plane
  };
}


// Test a valid YYZ arrival.
test("Displays an estimated arrival route", () => {

  const s = setup();

  s.renderRoute(s.plane, 1);

  assert.equal(s.element("route-known").hidden, false);

  assert.equal(s.element("route-unknown").hidden, true);

  assert.equal(
    s.element("route-origin-code").textContent,
    "PVR"
  );

  assert.equal(
    s.element("route-destination-code").textContent,
    "YYZ"
  );

  assert.equal(
    s.element("route-origin-city").textContent,
    "Puerto Vallarta"
  );
});


// Test a valid YYZ departure.
test("Displays an estimated departure route", () => {

  const s = setup();

  const route = s.plane.route;

  const origin = route.origin;

  route.origin = route.destination;

  route.destination = origin;

  route.direction = "departure";


  s.renderRoute(s.plane, 1);


  assert.equal(s.element("route-known").hidden, false);

  assert.equal(
    s.element("route-origin-code").textContent,
    "YYZ"
  );

  assert.equal(
    s.element("route-destination-code").textContent,
    "PVR"
  );
});


// Test missing route information.
test("Displays Unknown for missing routes", () => {

  const s = setup();

  s.plane.route = null;

  s.renderRoute(s.plane, 1);

  assert.equal(s.element("route-known").hidden, true);

  assert.equal(s.element("route-unknown").hidden, false);
});


// Reject route information when the position is stale.
test("Stale aircraft route becomes unknown", () => {

  const s = setup();

  s.renderRoute(s.plane, 1);

  assert.equal(s.element("route-known").hidden, false);


  s.renderRoute(s.plane, 31);

  assert.equal(s.element("route-known").hidden, true);

  assert.equal(s.element("route-unknown").hidden, false);
});


// Reject missing position age.
test("Unknown position age rejects route", () => {

  const s = setup();

  s.renderRoute(s.plane, null);

  assert.equal(s.element("route-unknown").hidden, false);
});


// Reject routes that do not involve YYZ.
test("Non-YYZ route is rejected", () => {

  const s = setup();

  s.plane.route.destination = {

    icao: "CYVR",
    code: "YVR",
    city: "Vancouver"
  };

  s.renderRoute(s.plane, 1);

  assert.equal(s.element("route-unknown").hidden, false);
});


// Reject inconsistent route direction.
test("Invalid route direction is rejected", () => {

  const s = setup();

  s.plane.route.direction = "departure";

  s.renderRoute(s.plane, 1);

  assert.equal(s.element("route-unknown").hidden, false);
});


// Reject malformed airport information.
test("Invalid airport information is rejected", () => {

  const s = setup();

  s.plane.route.origin.code = "";

  s.renderRoute(s.plane, 1);

  assert.equal(s.element("route-unknown").hidden, false);
});


// Reject aircraft on the ground.
test("Ground aircraft route is hidden", () => {

  const s = setup();

  s.plane.on_ground = true;

  s.renderRoute(s.plane, 1);

  assert.equal(s.element("route-unknown").hidden, false);
});


// Reject route data without its estimated flag.
test("Route must be identified as estimated", () => {

  const s = setup();

  s.plane.route.estimated = false;

  s.renderRoute(s.plane, 1);

  assert.equal(s.element("route-unknown").hidden, false);
});


// Previous route information must be cleared.
test("Previous route is cleared when selecting unknown aircraft", () => {

  const s = setup();

  s.renderRoute(s.plane, 1);

  s.renderRoute({ route: null }, 1);


  assert.equal(
    s.element("route-origin-code").textContent,
    ""
  );

  assert.equal(
    s.element("route-destination-code").textContent,
    ""
  );

  assert.equal(s.element("route-unknown").hidden, false);
});


// Verify complete aircraft panel integration.
test("Aircraft panel displays route information", () => {

  const s = setup();

  s.renderPanel(s.plane, 1, "Estimated");

  assert.equal(
    s.element("route-origin-code").textContent,
    "PVR"
  );

  assert.equal(
    s.element("route-destination-code").textContent,
    "YYZ"
  );
});


// Verify the mock simulation includes test routes.
test("Mock simulation provides arrival and departure routes", () => {

  const start = 100000;

  const source = createMockSource(

    [43.7927, -79.4460],

    20000,

    20000,

    start
  );


  const snapshot = source(start);


  const cruise = snapshot.aircraft.find(
    plane => plane.icao === "CRUISE"
  );


  const turn = snapshot.aircraft.find(
    plane => plane.icao === "TURN"
  );


  const nodir = snapshot.aircraft.find(
    plane => plane.icao === "NODIR"
  );


  assert.equal(cruise.route.direction, "arrival");

  assert.equal(cruise.route.destination.code, "YYZ");

  assert.equal(turn.route.direction, "departure");

  assert.equal(turn.route.origin.code, "YYZ");

  assert.equal(nodir.route, null);
});


// Verify mock stale-route rejection.
test("Mock stale aircraft displays Unknown route", () => {

  const s = setup();

  const start = 100000;

  const source = createMockSource(

    [43.7927, -79.4460],

    20000,

    20000,

    start
  );


  const stale = source(start).aircraft.find(
    plane => plane.icao === "STALE"
  );


  assert.ok(stale.route);

  assert.ok(stale.position_age_s > 30);


  s.renderRoute(stale, stale.position_age_s);

  assert.equal(s.element("route-unknown").hidden, false);
});
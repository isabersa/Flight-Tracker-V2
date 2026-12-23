const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");


function setup() {

  let now = 100000;
  let frame;
  let interval;

  const activeMarkers = new Set();
  const elements = new Map();


  function createElement() {

    const classes = new Set();
    const children = new Map();

    return {
      textContent: "",
      hidden: true,
      style: {},
      children: [],

      classList: {
        toggle(name, enabled) {
          if (enabled) classes.add(name);
          else classes.delete(name);
        },

        contains(name) {
          return classes.has(name);
        }
      },

      querySelector(selector) {
        if (!children.has(selector)) {
          children.set(selector, createElement());
        }

        return children.get(selector);
      },

      replaceChildren() {
        this.children = [];
      },

      append(...items) {
        this.children.push(...items);
      },

      addEventListener(event, callback) {
        this[event] = callback;
      }
    };
  }


  const document = {

    getElementById(id) {

      if (!elements.has(id)) {
        elements.set(id, createElement());
      }

      return elements.get(id);
    },

    createElement
  };


  const map = {

    getBounds() {

      return {
        contains([lat, lon]) {
          return lat >= 43 &&
            lat <= 44 &&
            lon >= -80 &&
            lon <= -79;
        }
      };
    }
  };


  // Simulated Leaflet interface.
  const L = {

    divIcon(options) {
      return options;
    },

    marker(position, options) {

      let coordinates = position;
      const element = createElement();

      const marker = {

        options,

        addTo() {
          activeMarkers.add(this);
          return this;
        },

        remove() {
          activeMarkers.delete(this);
        },

        setLatLng(position) {
          coordinates = position;
        },

        getLatLng() {
          return {
            lat: coordinates[0],
            lng: coordinates[1]
          };
        },

        getElement() {
          return element;
        },

        setZIndexOffset(value) {
          this.zIndex = value;
        },

        on(event, callback) {
          this[event] = callback;
        }
      };

      return marker;
    }
  };


  const context = vm.createContext({

    console,
    document,
    L,
    map,

    Date: class extends Date {

      static now() {
        return now;
      }
    },

    requestAnimationFrame(callback) {
      frame = callback;
    },

    setInterval(callback) {
      interval = callback;
      return 1;
    }
  });


  // Load the actual application files.
  for (const file of ["motion.js", "aircraft.js"]) {

    const source = fs.readFileSync(
      path.join(__dirname, "../frontend", file),
      "utf8"
    );

    vm.runInContext(source, context);
  }


  const layer = vm.runInContext(
    "createAircraftLayer(map)",
    context
  );


  const plane = {

    icao: "TEST01",
    callsign: "TEST01",

    aircraft_type: "B738",
    registration: "C-TEST",

    latitude: 43.8,
    longitude: -79.5,

    altitude_ft: 5000,
    ground_speed_kt: 250,

    heading_deg: 90,
    track_deg: 90,

    distance_nm: 5,
    position_age_s: 0
  };


  function snapshot(aircraft = [plane]) {

    return {
      last_updated: new Date(now).toISOString(),
      last_error: null,
      aircraft_count: aircraft.length,
      aircraft
    };
  }


  return {

    layer,
    plane,
    snapshot,
    activeMarkers,
    document,

    advance(ms) {
      now += ms;
      frame(now);
      interval();
    }
  };
}


// Test 1: Marker creation and aircraft counters.
test("Creates aircraft marker and updates counters", () => {

  const s = setup();

  s.layer.update(s.snapshot());

  assert.equal(s.activeMarkers.size, 1);

  assert.equal(
    s.document.getElementById("count").textContent,
    1
  );

  assert.equal(
    s.document.getElementById("total").textContent,
    1
  );
});


// Test 2: Smooth movement and marker reuse.
test("Aircraft moves without recreating its marker", () => {

  const s = setup();

  s.layer.update(s.snapshot());

  const marker = [...s.activeMarkers][0];
  const before = marker.getLatLng();

  s.advance(5000);

  const after = marker.getLatLng();

  assert.ok(after.lng > before.lng);

  assert.equal(
    [...s.activeMarkers][0],
    marker
  );
});


// Test 3: Aircraft selection and details.
test("Selecting aircraft opens and closes details", () => {

  const s = setup();

  s.layer.update(s.snapshot());

  const marker = [...s.activeMarkers][0];

  marker.click();

  assert.equal(
    s.document.getElementById("details").hidden,
    false
  );

  assert.equal(
    s.document.getElementById("details-title").textContent,
    "TEST01"
  );

  assert.ok(
    marker.getElement().classList.contains("selected")
  );

  s.advance(5000);

  assert.ok(
    marker.getElement().classList.contains("selected")
  );

  s.document.getElementById("details-close").click();

  assert.equal(
    s.document.getElementById("details").hidden,
    true
  );
});


// Test 4: Stale aircraft handling.
test("Stale aircraft dims and eventually disappears", () => {

  const s = setup();

  s.layer.update(s.snapshot());

  const marker = [...s.activeMarkers][0];

  s.advance(31000);

  assert.ok(
    marker.getElement().classList.contains("stale")
  );

  assert.equal(s.activeMarkers.size, 1);

  s.advance(30000);

  assert.equal(s.activeMarkers.size, 0);

  assert.equal(
    s.document.getElementById("count").textContent,
    0
  );
});


// Test 5: Repeated cached snapshots.
test("Repeated snapshots do not reset aircraft movement", () => {

  const s = setup();

  const data = s.snapshot();

  s.layer.update(data);

  s.advance(5000);

  const marker = [...s.activeMarkers][0];
  const before = marker.getLatLng();

  s.layer.update(data);

  const after = marker.getLatLng();

  assert.equal(before.lat, after.lat);
  assert.equal(before.lng, after.lng);

  s.advance(5000);

  assert.ok(
    marker.getLatLng().lng > after.lng
  );
});
// Tests for the aircraft facts database and interface.

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const {
  normalizeFactCode,
  storiesFor,
  isValidStory
} = require("../frontend/facts.js");

const stories = require("../frontend/facts.json");


// Test 1: Aircraft type codes are normalized.
test("normalizes aircraft type codes", () => {

  assert.equal(normalizeFactCode(" b763 "), "B763");

  assert.equal(normalizeFactCode(null), "");

  assert.equal(normalizeFactCode(undefined), "");

  assert.equal(normalizeFactCode(123), "");

});


// Test 2: Known aircraft return relevant stories.
test("finds stories for a known aircraft", () => {

  const found = storiesFor(stories, "B763");

  assert.ok(

    found.some(story =>
      story.title === "The Gimli Glider"
    )
  );

});


// Test 3: Unknown aircraft return no stories.
test("unknown aircraft return no stories", () => {

  assert.deepEqual(storiesFor(stories, "ZZZZ"), []);

  assert.deepEqual(storiesFor(stories, null), []);

  assert.deepEqual(storiesFor(null, "B763"), []);

});


// Test 4: All database entries are valid.
test("every story has valid content and attribution", () => {

  assert.ok(stories.length > 0);

  for (const story of stories) {

    assert.ok(
      isValidStory(story),
      `Invalid story: ${story.title}`
    );
  }

});


// Test 5: Invalid database entries are rejected.
test("rejects invalid story entries", () => {

  const valid = stories[0];

  assert.equal(isValidStory(null), false);

  assert.equal(

    isValidStory({ ...valid, codes: [] }),

    false
  );

  assert.equal(

    isValidStory({ ...valid, title: "" }),

    false
  );

  assert.equal(

    isValidStory({ ...valid, tag: "Invalid" }),

    false
  );

  assert.equal(

    isValidStory({ ...valid, url: "invalid" }),

    false
  );

});


// Simulate browser elements for interface testing.
function createElement() {

  const classes = new Set();

  const listeners = {};

  return {

    hidden: false,

    textContent: "",

    dataset: {},

    children: [],

    attributes: {},


    classList: {

      toggle(name, enabled) {

        if (enabled) {

          classes.add(name);

        } else {

          classes.delete(name);
        }
      },

      contains(name) {

        return classes.has(name);
      }
    },


    setAttribute(name, value) {

      this.attributes[name] = value;
    },


    append(...children) {

      this.children.push(...children);
    },


    replaceChildren(...children) {

      this.children = children;
    },


    addEventListener(name, callback) {

      listeners[name] = callback;
    },


    click() {

      listeners.click?.();
    }
  };
}


// Initialize facts.js in a simulated browser.
async function createFactsInterface(options = {}) {

  const ids = [

    "details",

    "story-open",

    "story-back",

    "details-close",

    "story-type",

    "story-list"
  ];


  const elements = Object.fromEntries(

    ids.map(id => [id, createElement()])
  );


  let fetchCount = 0;


  const context = {

    window: {},

    console: {

      warn() {}
    },

    document: {

      getElementById(id) {

        return elements[id] || null;
      },

      createElement() {

        return createElement();
      }
    },

    fetch: async () => {

      fetchCount++;

      return {

        ok: !options.fail,

        status: options.fail ? 500 : 200,

        json: async () => stories
      };
    }
  };


  const source = fs.readFileSync(

    path.join(__dirname, "../frontend/facts.js"),

    "utf8"
  );


  vm.runInNewContext(source, context);


  // Allow the asynchronous database load to complete.
  await new Promise(resolve => setImmediate(resolve));


  return {

    elements,

    updateFacts: context.window.updateFacts,

    fetchCount: () => fetchCount
  };
}


// Test 6: Only supported aircraft show the Facts button.
test("hides facts for unsupported aircraft", async () => {

  const ui = await createFactsInterface();

  const button = ui.elements["story-open"];


  ui.updateFacts(
    { icao: "abc123" },
    "B763",
    "Boeing 767-300"
  );

  assert.equal(button.hidden, false);


  ui.updateFacts(
    { icao: "def456" },
    "ZZZZ",
    "Unknown aircraft"
  );

  assert.equal(button.hidden, true);

  assert.equal(
    ui.elements["story-list"].children.length,
    0
  );

});


// Test 7: Telemetry updates preserve the open facts view.
test("facts remain open during aircraft updates", async () => {

  const ui = await createFactsInterface();

  const details = ui.elements.details;

  const plane = { icao: "abc123" };


  ui.updateFacts(plane, "B763", "Boeing 767-300");

  ui.elements["story-open"].click();


  assert.equal(

    details.classList.contains("story-open"),

    true
  );


  ui.updateFacts(

    { ...plane, altitude_ft: 8000 },

    "B763",

    "Boeing 767-300"
  );


  assert.equal(

    details.classList.contains("story-open"),

    true
  );


  // The database is not fetched again.
  assert.equal(ui.fetchCount(), 1);

});


// Test 8: Selecting another aircraft resets the view.
test("changing aircraft closes the facts view", async () => {

  const ui = await createFactsInterface();


  ui.updateFacts(
    { icao: "abc123" },
    "B763",
    "Boeing 767-300"
  );

  ui.elements["story-open"].click();


  ui.updateFacts(
    { icao: "def456" },
    "A388",
    "Airbus A380-800"
  );


  assert.equal(

    ui.elements.details.classList.contains("story-open"),

    false
  );

  assert.equal(

    ui.elements["story-type"].textContent,

    "Airbus A380-800"
  );

});


// Test 9: Back and Close buttons work correctly.
test("back and close controls reset the facts view", async () => {

  const ui = await createFactsInterface();


  ui.updateFacts(
    { icao: "abc123" },
    "B763",
    "Boeing 767-300"
  );

  ui.elements["story-open"].click();

  ui.elements["story-back"].click();


  assert.equal(

    ui.elements.details.classList.contains("story-open"),

    false
  );


  ui.elements["story-open"].click();

  ui.elements["details-close"].click();


  assert.equal(ui.elements["story-open"].hidden, true);

  assert.equal(

    ui.elements.details.classList.contains("story-open"),

    false
  );

});


// Test 10: Disappearing aircraft clear the facts view.
test("clears facts when aircraft disappears", async () => {

  const ui = await createFactsInterface();


  ui.updateFacts(
    { icao: "abc123" },
    "B763",
    "Boeing 767-300"
  );

  ui.elements["story-open"].click();

  ui.updateFacts(null);


  assert.equal(ui.elements["story-open"].hidden, true);

  assert.equal(

    ui.elements["story-list"].children.length,

    0
  );

  assert.equal(

    ui.elements.details.classList.contains("story-open"),

    false
  );

});


// Test 11: Database failures do not interrupt tracking.
test("handles unavailable facts database", async () => {

  const ui = await createFactsInterface({ fail: true });


  ui.updateFacts(
    { icao: "abc123" },
    "B763",
    "Boeing 767-300"
  );


  assert.equal(ui.elements["story-open"].hidden, true);

  assert.equal(

    ui.elements["story-list"].children.length,

    0
  );

});
const test = require("node:test");
const assert = require("node:assert/strict");

const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");


// Load the actual frontend aircraft implementation.
const context = vm.createContext({});

const source = fs.readFileSync(

  path.join(__dirname, "../frontend/aircraft.js"),

  "utf8"
);

vm.runInContext(source, context);


// Convert the returned array into a normal JavaScript array.
const rows = (plane) =>

  JSON.parse(
    JSON.stringify(
      context.typeRows(plane)
    )
  );


// Test 1: Known aircraft model and ICAO code.
test("Displays aircraft model and ICAO code", () => {

  assert.deepEqual(

    rows({

      aircraft_type: "B738",

      aircraft_model: "Boeing 737-800"

    }),

    [

      ["Aircraft", "Boeing 737-800"],

      ["ICAO type", "B738"]

    ]
  );
});


// Test 2: Unknown aircraft model.
test("Unknown model preserves ICAO code", () => {

  assert.deepEqual(

    rows({

      aircraft_type: "ZZZZ"

    }),

    [

      ["Aircraft", "Unknown model"],

      ["ICAO type", "ZZZZ"]

    ]
  );
});


// Test 3: Missing aircraft identification.
test("Missing aircraft data displays Unknown", () => {

  assert.deepEqual(

    rows({}),

    [

      ["Aircraft", "Unknown"],

      ["ICAO type", "Unknown"]

    ]
  );
});


// Test 4: Lowercase codes and unnecessary whitespace.
test("Normalizes lowercase and whitespace", () => {

  assert.deepEqual(

    rows({

      aircraft_type: " dh8d ",

      aircraft_model: " De Havilland Canada Dash 8-400 (Q400) "

    }),

    [

      ["Aircraft", "De Havilland Canada Dash 8-400 (Q400)"],

      ["ICAO type", "DH8D"]

    ]
  );
});


// Test 5: Malformed aircraft identification data.
test("Handles invalid aircraft identification values", () => {

  assert.deepEqual(

    rows({

      aircraft_type: 738,

      aircraft_model: null

    }),

    [

      ["Aircraft", "Unknown"],

      ["ICAO type", "Unknown"]

    ]
  );
});


// Test 6: Long aircraft model names are preserved.
test("Preserves full aircraft model names", () => {

  const model =
    "De Havilland Canada Dash 8-400 (Q400)";

  assert.deepEqual(

    rows({

      aircraft_type: "DH8D",

      aircraft_model: model

    }),

    [

      ["Aircraft", model],

      ["ICAO type", "DH8D"]

    ]
  );
});
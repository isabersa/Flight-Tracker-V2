const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const source = fs.readFileSync(
  path.join(__dirname, "../frontend/panel.js"),
  "utf8"
);

const context = vm.createContext({ console });

vm.runInContext(source, context);

const formatMachNumber = vm.runInContext(
  "formatMachNumber",
  context
);

const classifyVerticalMovement = vm.runInContext(
  "classifyVerticalMovement",
  context
);


test("Mach number formatting", () => {
  assert.equal(formatMachNumber(0.304), "0.30");
  assert.equal(formatMachNumber(0.592), "0.59");
  assert.equal(formatMachNumber(0.8), "0.80");
});


test("Missing or invalid Mach values", () => {
  for (const value of [null, undefined, NaN, Infinity, -0.5, "0.84"]) {
    assert.equal(formatMachNumber(value), "–");
  }
});


test("Climbing aircraft", () => {
  assert.equal(classifyVerticalMovement(300), "Climbing");
  assert.equal(classifyVerticalMovement(1200), "Climbing");
});


test("Descending aircraft", () => {
  assert.equal(classifyVerticalMovement(-300), "Descending");
  assert.equal(classifyVerticalMovement(-832), "Descending");
});


test("Level aircraft", () => {
  assert.equal(classifyVerticalMovement(0), "Level");
  assert.equal(classifyVerticalMovement(299), "Level");
  assert.equal(classifyVerticalMovement(-299), "Level");
});


test("Missing or invalid vertical rate", () => {
  for (const value of [null, undefined, NaN, Infinity, "1200"]) {
    assert.equal(classifyVerticalMovement(value), "–");
  }
});
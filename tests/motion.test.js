const test = require("node:test");
const assert = require("node:assert/strict");

const {
  destination,
  distanceM,
  ageS,
  positionAt,
  positionMode,
  ingest,
  MAX_PREDICT_S,
  CORRECTION_MS,
} = require("../frontend/motion.js");

const {
  createMockSource
} = require("../frontend/mock.js");


const plane = {
  icao: "test",
  latitude: 43.8,
  longitude: -79.5,
  ground_speed_kt: 360,
  track_deg: 0,
  heading_deg: 90,
  position_age_s: 0
};

const origin = [
  plane.latitude,
  plane.longitude
];

const makeState = (changes = {}) =>
  ingest(
    undefined,
    { ...plane, ...changes },
    0,
    0
  );

const near = (actual, expected, tol = 1) =>
  assert.ok(
    Math.abs(actual - expected) <= tol,
    `${actual} vs ${expected}`
  );


// Test 1: Geographical distance calculation.
test("East destination is approximately 1 km away", () => {

  const dest = destination(
    ...origin,
    90,
    1000
  );

  near(distanceM(origin, dest), 1000);

  assert.ok(dest[1] > origin[1]);
});


// Test 2: Longitude wrapping.
test("Longitude wraps across the antimeridian", () => {

  const dest = destination(
    0,
    179.999,
    90,
    1000
  );

  assert.ok(dest[1] < -179);

  near(
    distanceM([0, 179.999], dest),
    1000
  );
});


// Test 3: Track and heading independence.
test("Track 0 moves north despite east-facing heading", () => {

  const position = positionAt(
    makeState(),
    10000
  );

  near(distanceM(origin, position), 1852);

  assert.ok(position[0] > origin[0]);

  near(position[1], origin[1], 1e-8);
});


// Test 4: Maximum prediction duration.
test("Prediction stops at 20 seconds", () => {

  const s = makeState();

  assert.deepEqual(
    positionAt(s, MAX_PREDICT_S * 1000),
    positionAt(s, 50000)
  );

  near(
    distanceM(origin, positionAt(s, 50000)),
    3704
  );

  assert.equal(
    positionMode(s, 31000),
    "Held estimate"
  );
});


// Test 5: Missing or invalid movement data.
test("Missing track or invalid speed holds position", () => {

  for (const change of [

    { track_deg: null },
    { track_deg: NaN },
    { ground_speed_kt: null },
    { ground_speed_kt: -5 },
    { ground_speed_kt: 0 }

  ]) {

    assert.deepEqual(
      positionAt(makeState(change), 10000),
      origin
    );
  }
});


// Test 6: Aircraft measurement age.
test("Reported fix age includes elapsed time", () => {

  const s = makeState({
    position_age_s: 5
  });

  near(ageS(s, 10000), 15, 1e-9);

  near(
    distanceM(origin, positionAt(s, 10000)),
    2778
  );
});


// Test 7: Repeated aircraft measurements.
test("Repeated measurement preserves motion", () => {

  const s = makeState();

  const again = ingest(
    s,
    {
      ...plane,
      position_age_s: 15,
      ground_speed_kt: 200,
      callsign: "UPDATED"
    },
    15000,
    15000
  );

  assert.equal(again.measuredAt, 0);

  assert.equal(
    again.plane.callsign,
    "UPDATED"
  );

  assert.equal(
    again.plane.ground_speed_kt,
    200
  );

  assert.equal(again.speed, 360);

  assert.deepEqual(
    positionAt(again, 16000),
    positionAt(s, 16000)
  );
});


// Test 8: Timestamp jitter.
test("Timestamp jitter does not reset motion", () => {

  const s = makeState();

  const again = ingest(
    s,
    {
      ...plane,
      position_age_s: 14.7
    },
    15000,
    15000
  );

  assert.equal(again.measuredAt, 0);
});


// Test 9: Older measurements.
test("Older fixes cannot rewind aircraft position", () => {

  const s = makeState();

  const again = ingest(
    s,
    {
      ...plane,
      latitude: 43.9,
      position_age_s: 18
    },
    15000,
    15000
  );

  assert.deepEqual(
    again.origin,
    origin
  );

  assert.equal(again.measuredAt, 0);
});


// Test 10: Invalid measurement age.
test("Invalid age expires or preserves an existing fix", () => {

  for (const bad of [null, NaN, -2, "1"]) {

    assert.equal(
      ageS(makeState({ position_age_s: bad }), 1000),
      Infinity
    );
  }

  const s = makeState();

  const again = ingest(
    s,
    {
      ...plane,
      position_age_s: null
    },
    15000,
    15000
  );

  assert.equal(again.measuredAt, 0);
});


// Test 11: Smooth correction.
test("Small correction begins at displayed position and converges", () => {

  const s = makeState();

  const newFix = destination(
    ...positionAt(s, 15000),
    90,
    400
  );

  const newPlane = {
    ...plane,
    latitude: newFix[0],
    longitude: newFix[1]
  };

  const next = ingest(
    s,
    newPlane,
    15000,
    15000
  );

  near(
    distanceM(
      positionAt(s, 15000),
      positionAt(next, 15000)
    ),
    0
  );

  const pure = ingest(
    undefined,
    newPlane,
    15000,
    15000
  );

  const half = 15000 + CORRECTION_MS / 2;

  near(
    distanceM(
      positionAt(pure, half),
      positionAt(next, half)
    ),
    200
  );

  const end = 15000 + CORRECTION_MS;

  assert.deepEqual(
    positionAt(next, end),
    positionAt(pure, end)
  );
});


// Test 12: Large position discrepancy.
test("Large correction snaps instead of animating kilometres", () => {

  const s = makeState();

  const fix = destination(
    ...positionAt(s, 15000),
    90,
    5000
  );

  const next = ingest(
    s,
    {
      ...plane,
      latitude: fix[0],
      longitude: fix[1]
    },
    15000,
    15000
  );

  assert.equal(next.correction, null);

  near(
    distanceM(
      positionAt(next, 15000),
      fix
    ),
    0
  );
});


// Test 13: Recovery after signal expiry.
test("New fix after expiry resumes without blending", () => {

  const s = makeState();

  const fix = destination(
    ...positionAt(s, 80000),
    90,
    200
  );

  const next = ingest(
    s,
    {
      ...plane,
      latitude: fix[0],
      longitude: fix[1]
    },
    80000,
    80000
  );

  assert.equal(next.correction, null);

  near(ageS(next, 80000), 0);
});


// Test 14: Unknown track direction.
test("Missing track does not invent a trajectory", () => {

  const s = makeState({
    track_deg: null
  });

  assert.equal(
    positionMode(s, 10000),
    "Reported position (held)"
  );
});


// Test 15: Dynamic mock simulation.
test("Mock caches snapshots and repeats measurements", () => {

  const mock = createMockSource(
    origin,
    35000,
    23000,
    0
  );

  const a = mock(0);

  assert.equal(mock(3000), a);
  assert.equal(mock(14000), a);

  const b = mock(15000);

  assert.notEqual(
    b.last_updated,
    a.last_updated
  );

  const repeatA = a.aircraft.find(
    p => p.icao === "REPEAT"
  );

  const repeatB = b.aircraft.find(
    p => p.icao === "REPEAT"
  );

  assert.equal(
    repeatB.latitude,
    repeatA.latitude
  );

  assert.equal(
    repeatB.longitude,
    repeatA.longitude
  );

  assert.equal(
    repeatB.position_age_s,
    repeatA.position_age_s + 15
  );

  assert.ok(
    !a.aircraft.some(p => p.icao === "NEW")
  );

  assert.ok(
    mock(30000).aircraft.some(p => p.icao === "NEW")
  );

  assert.ok(
    !mock(90000).aircraft.some(p => p.icao === "NEW")
  );
});


// Test 16: Simulated signal outage.
test("Mock outage holds cached timestamp until recovery", () => {

  const mock = createMockSource(
    origin,
    35000,
    23000,
    0
  );

  const last = mock(120000);

  assert.equal(mock(150000), last);
  assert.equal(mock(185000), last);
  assert.equal(mock(209999), last);

  assert.notEqual(
    mock(210000).last_updated,
    last.last_updated
  );
});
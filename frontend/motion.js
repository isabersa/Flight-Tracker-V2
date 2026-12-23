// Pure movement maths; shared by the browser, mock and Node tests.

const EARTH_M = 6371008.8;
const MAX_PREDICT_S = 20;
const DIM_AFTER_S = 30;
const REMOVE_AFTER_S = 60;
const CORRECTION_MS = 2000;
const SNAP_M = 1000;

// Ignore small timestamp differences caused by response latency.
const FIX_JITTER_MS = 500;
const SAME_POSITION_JITTER_MS = 2000;

const rad = (d) => d * Math.PI / 180;
const deg = (r) => r * 180 / Math.PI;

const wrapLon = (lon) =>
  ((lon + 180) % 360 + 360) % 360 - 180;


function validDirection(value) {
  return Number.isFinite(value) &&
    value >= 0 &&
    value <= 360;
}


function validPosition(plane) {
  return Number.isFinite(plane.latitude) &&
    Math.abs(plane.latitude) <= 90 &&
    Number.isFinite(plane.longitude) &&
    Math.abs(plane.longitude) <= 180;
}


// Spherical destination after travelling metres along a true bearing.
function destination(lat, lon, bearing, metres) {

  const d = metres / EARTH_M;
  const b = rad(bearing);
  const p = rad(lat);

  const sinP2 =
    Math.sin(p) * Math.cos(d) +
    Math.cos(p) * Math.sin(d) * Math.cos(b);

  const p2 = Math.asin(
    Math.max(-1, Math.min(1, sinP2))
  );

  const dl = Math.atan2(
    Math.sin(b) * Math.sin(d) * Math.cos(p),
    Math.cos(d) - Math.sin(p) * Math.sin(p2)
  );

  return [
    deg(p2),
    wrapLon(lon + deg(dl))
  ];
}


// Haversine distance, including longitude wrap at ±180 degrees.
function distanceM([lat1, lon1], [lat2, lon2]) {

  const a =
    Math.sin(rad(lat2 - lat1) / 2) ** 2 +
    Math.cos(rad(lat1)) *
    Math.cos(rad(lat2)) *
    Math.sin(rad(wrapLon(lon2 - lon1)) / 2) ** 2;

  return 2 * EARTH_M *
    Math.asin(
      Math.sqrt(Math.max(0, Math.min(1, a)))
    );
}


// Calculate the age of an aircraft's last measured position.
function ageS(state, now) {

  return Number.isFinite(state.measuredAt)
    ? Math.max(0, (now - state.measuredAt) / 1000)
    : Infinity;
}


// Determine whether sufficient data exists to predict movement.
function canPredict(state) {

  return Number.isFinite(state.measuredAt) &&
    Number.isFinite(state.speed) &&
    state.speed > 0 &&
    validDirection(state.track);
}


// Always use the real fix as the origin,
// never the previous animation frame.
function positionAt(state, now) {

  let pos = state.origin;

  if (canPredict(state)) {

    const seconds = Math.min(
      ageS(state, now),
      MAX_PREDICT_S
    );

    if (seconds > 0) {

      pos = destination(
        ...pos,
        state.track,
        state.speed * 1852 / 3600 * seconds
      );
    }
  }

  // Apply a smooth correction when new position data arrives.
  if (!state.correction) return pos;

  const t = Math.max(
    0,
    Math.min(
      1,
      (now - state.correction.start) / CORRECTION_MS
    )
  );

  if (t === 1) return pos;

  // Smoothstep correction.
  const left = 1 - t * t * (3 - 2 * t);

  return [
    pos[0] + state.correction.offset[0] * left,
    wrapLon(
      pos[1] + state.correction.offset[1] * left
    ),
  ];
}


// Identify how the displayed aircraft position was determined.
function positionMode(state, now) {

  if (
    state.correction &&
    now < state.correction.start + CORRECTION_MS
  ) {
    return "Correcting estimate";
  }

  if (!canPredict(state)) {
    return "Reported position (held)";
  }

  const age = ageS(state, now);

  if (age === 0) {
    return "Reported position";
  }

  return age >= MAX_PREDICT_S
    ? "Held estimate"
    : "Estimated";
}


// Process incoming aircraft measurements.
// Keep the last validated measurement separate
// from newly received display metadata.
function ingest(old, plane, fetchedAt, now) {

  if (!validPosition(plane)) {
    return old || null;
  }

  const age = plane.position_age_s;

  // Estimate when the actual position was measured.
  const measuredAt =
    Number.isFinite(fetchedAt) &&
    Number.isFinite(age) &&
    age >= 0

      ? fetchedAt - age * 1000
      : NaN;

  const next = {
    plane,
    origin: [
      plane.latitude,
      plane.longitude
    ],
    speed: plane.ground_speed_kt,
    track: plane.track_deg,
    measuredAt,
    correction: null,
  };

  if (!old) return next;

  if (!Number.isFinite(measuredAt)) {
    return { ...old, plane };
  }

  if (!Number.isFinite(old.measuredAt)) {
    return next;
  }

  const delta =
    measuredAt - old.measuredAt;

  // Ignore sub-metre position noise.
  const moved =
    distanceM(old.origin, next.origin) > 1;

  // Determine whether this is a genuinely new measurement.
  const isNew = moved

    ? delta >= -FIX_JITTER_MS
    : delta > SAME_POSITION_JITTER_MS;

  if (!isNew) {
    return { ...old, plane };
  }

  // Never move the measurement clock backwards.
  next.measuredAt = Math.max(
    old.measuredAt,
    measuredAt
  );

  // Do not blend from an expired marker or to a stale fix.
  if (
    ageS(old, now) > REMOVE_AFTER_S ||
    ageS(next, now) >=
      MAX_PREDICT_S - CORRECTION_MS / 1000
  ) {
    return next;
  }

  const shown = positionAt(old, now);
  const target = positionAt(next, now);

  const errorM = distanceM(shown, target);

  // Smooth small discrepancies.
  // Large discrepancies snap immediately.
  if (errorM > 0.01 && errorM <= SNAP_M) {

    next.correction = {
      start: now,

      offset: [
        shown[0] - target[0],
        wrapLon(shown[1] - target[1]),
      ],
    };
  }

  return next;
}


// Export functions for automated Node.js testing.
if (
  typeof module !== "undefined" &&
  module.exports
) {

  module.exports = {
    destination,
    distanceM,
    validDirection,
    validPosition,
    ageS,
    canPredict,
    positionAt,
    positionMode,
    ingest,
    MAX_PREDICT_S,
    DIM_AFTER_S,
    REMOVE_AFTER_S,
    CORRECTION_MS,
    SNAP_M,
  };
}
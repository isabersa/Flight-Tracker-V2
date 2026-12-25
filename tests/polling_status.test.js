const test = require("node:test");
const assert = require("node:assert/strict");

const {
  describePollingStatus
} = require("../frontend/app.js");


const NOW = Date.parse("2026-12-24T20:00:00Z");


function snapshot(overrides = {}) {

  return {

    last_updated: new Date(NOW - 5000).toISOString(),

    last_error: null,

    status: "ready",

    ...overrides
  };
}


function describe(overrides = {}, mock = false) {

  return describePollingStatus(

    snapshot(overrides),

    mock,

    NOW
  );
}


// Test 1: Current live data.
test("Current aircraft data displays live status", () => {

  assert.deepEqual(describe(), {

    text: "Data current - positions estimated",

    state: "live"
  });
});


// Test 2: Stale aircraft data.
test("Old aircraft data displays warning", () => {

  const result = describe({

    last_updated: new Date(NOW - 45000).toISOString()
  });

  assert.equal(
    result.text,
    "Aircraft data is outdated"
  );

  assert.equal(result.state, "warning");
});


// Test 3: Waiting for the first aircraft update.
test("Missing initial snapshot displays waiting status", () => {

  const result = describe({

    last_updated: null,

    status: "initializing"
  });

  assert.equal(
    result.text,
    "Waiting for aircraft data..."
  );

  assert.equal(result.state, "warning");
});


// Test 4: Normal mock operation.
test("Mock mode displays testing status", () => {

  assert.equal(

    describe({}, true).text,

    "Mock data - testing mode"
  );
});


// Test 5: Simulated mock outage.
test("Mock outage displays warning", () => {

  const result = describe({

    last_updated: new Date(NOW - 60000).toISOString()

  }, true);

  assert.equal(
    result.text,
    "Mock data - simulated outage"
  );

  assert.equal(result.state, "warning");
});


// Test 6: Provider cooldown.
test("Provider cooldown displays retry countdown", () => {

  const result = describe({

    status: "waiting",

    polling_reason: "provider_cooldown",

    next_poll_at: NOW / 1000 + 134
  });

  assert.equal(

    result.text,

    "API cooldown · retry in 2m 14s"
  );

  assert.equal(result.state, "warning");
});


// Test 7: Local budget exhaustion.
test("Local budget pause displays retry countdown", () => {

  const result = describe({

    status: "waiting",

    polling_reason: "local_budget_1h",

    retry_at: NOW / 1000 + 90
  });

  assert.equal(

    result.text,

    "API budget pause · retry in 1m 30s"
  );
});


// Test 8: Network recovery.
test("Network outage displays retry status", () => {

  const result = describe({

    status: "retrying",

    polling_reason: "network",

    next_poll_at: NOW / 1000 + 25
  });

  assert.equal(

    result.text,

    "Connection interrupted · retry in 25s"
  );
});


// Test 9: Temporary API server failure.
test("Temporary HTTP failure displays retry status", () => {

  const result = describe({

    status: "retrying",

    polling_reason: "http_503",

    next_poll_at: NOW / 1000 + 30
  });

  assert.equal(

    result.text,

    "API temporarily unavailable · retry in 30s"
  );
});


// Test 10: Completed tracking sessions.
test("Completed sessions display paused status", () => {

  assert.equal(

    describe({

      status: "paused",

      polling_reason: "session_duration"

    }).text,

    "Tracking session completed"
  );


  assert.equal(

    describe({

      status: "paused",

      polling_reason: "update_limit"

    }).text,

    "Paused - update limit reached"
  );
});


// Test 11: Fatal polling errors.
test("Fatal errors display appropriate messages", () => {

  assert.deepEqual(

    describe({

      status: "error",

      polling_reason: "authorization"

    }),

    {
      text: "API access denied",
      state: "error"
    }
  );


  assert.equal(

    describe({

      status: "error",

      polling_reason: "repeated_provider_cooldown"

    }).text,

    "Stopped - repeated API rate limit"
  );
});


// Test 12: Expired cooldown countdown.
test("Expired countdown displays retrying now", () => {

  const result = describe({

    status: "waiting",

    polling_reason: "provider_cooldown",

    retry_at: NOW / 1000 - 1
  });

  assert.equal(

    result.text,

    "API cooldown · retrying now"
  );
});
const METRES_PER_NM = 1852;
const REFRESH_MS = 3000;
const ZOOM_OFFSET = 1;

let mockSource = null;
let planes;
let resumeInProgress = false;
let resumeVersion = 0;


// Retrieve JSON from the local backend.
async function getJson(url) {

  const response = await fetch(url, {
    cache: "no-store",
    signal: AbortSignal.timeout(5000)
  });

  if (!response.ok) {
    throw new Error(`${url} returned ${response.status}`);
  }

  return response.json();
}


// Add selected geographical labels.
function addMapLabels(map) {

  const labels = [
    { name: "Toronto", lat: 43.6532, lon: -79.3832 },
    { name: "Vaughan", lat: 43.8372, lon: -79.5083 },
    { name: "Richmond Hill", lat: 43.8828, lon: -79.4403 },
    { name: "Markham", lat: 43.8561, lon: -79.3370 },
    { name: "Brampton", lat: 43.7315, lon: -79.7624 },
    { name: "Mississauga", lat: 43.5890, lon: -79.6441 },
    { name: "YYZ", lat: 43.6777, lon: -79.6248 },
    { name: "Bathurst St", lat: 43.8080, lon: -79.4550 },
    { name: "Steeles Ave", lat: 43.7950, lon: -79.4100 },
    { name: "Lake Ontario", lat: 43.5900, lon: -79.2800 }
  ];

  labels.forEach(location => {

    const icon = L.divIcon({
      className: "map-label",
      html: location.name,
      iconSize: [120, 20],
      iconAnchor: [60, 10]
    });

    L.marker(
      [location.lat, location.lon],
      {
        icon,
        interactive: false,
        keyboard: false,
        zIndexOffset: -1000
      }
    ).addTo(map);
  });
}


// Initialize the fixed geographical map.
function createMap(config) {

  const centre = [
    config.latitude,
    config.longitude
  ];

  const map = L.map("map", {

    zoomSnap: 0.25,

    // Disable user navigation.
    zoomControl: false,
    dragging: false,
    scrollWheelZoom: false,
    doubleClickZoom: false,
    touchZoom: false,
    boxZoom: false,
    keyboard: false
  });

  // Retain Leaflet attribution without the flag.
  map.attributionControl.setPrefix(
    '<a href="https://leafletjs.com">Leaflet</a>'
  );

  // CARTO Dark Matter without geographical labels.
  const cartoKey =
    encodeURIComponent(config.carto_api_key);

  L.tileLayer(

    `https://basemaps.cartocdn.com/dark_nolabels/{z}/{x}/{y}.png?key=${cartoKey}`,

    {
      maxZoom: 19,

      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors | ' +
        '&copy; <a href="https://carto.com/attributions">CARTO</a> | ' +
        'Aircraft: <a href="https://www.adsb.lol/">ADSB.lol</a>'
    }

  ).addTo(map);


  // Calculate the initial viewing area.
  const radius =
    config.radius_nm * METRES_PER_NM;

  const bounds =
    L.latLng(centre).toBounds(radius * 2);


  // Set fixed map position and zoom.
  function fitMap() {

    const zoom =
      map.getBoundsZoom(bounds) + ZOOM_OFFSET;

    map.setView(
      centre,
      zoom,
      { animate: false }
    );
  }

  fitMap();


  // Maintain framing when the window changes size.
  map.on("resize", fitMap);


  // Add selected geographical labels.
  addMapLabels(map);


  // Tracking centre marker.
  L.circleMarker(centre, {

    radius: 6,
    color: "#dcecff",
    weight: 2,

    fillColor: "#3288ff",
    fillOpacity: 1,

    interactive: false

  }).addTo(map);


  return map;
}


// Retrieve either simulated aircraft or cached live data.
async function getAircraft() {

  return mockSource

    ? mockSource()

    : getJson("/api/aircraft");
}


// Refresh aircraft data and connection status.
// Convert backend polling states into user-friendly messages.
function describePollingStatus(
  data,
  isMock,
  nowMs = Date.now(),
  staleAfterSeconds = 30
) {

  const updated = Date.parse(data.last_updated);

  const hasData = Number.isFinite(updated);

  const ageSeconds = hasData
    ? Math.max(0, (nowMs - updated) / 1000)
    : Infinity;


  // Format a retry or cooldown countdown.
  function retryText() {

    const timestamp = data.next_poll_at ?? data.retry_at;

    if (!Number.isFinite(timestamp)) {
      return "";
    }

    const seconds = Math.max(
      0,
      Math.ceil(timestamp - nowMs / 1000)
    );

    if (seconds === 0) {
      return " · retrying now";
    }

    const minutes = Math.floor(seconds / 60);

    const remainder = seconds % 60;

    const duration = minutes > 0
      ? `${minutes}m ${remainder}s`
      : `${seconds}s`;

    return ` · retry in ${duration}`;
  }


  // Mock mode.
  if (isMock) {

    return {

      text: hasData && ageSeconds > staleAfterSeconds
        ? "Mock data - simulated outage"
        : "Mock data - testing mode",

      state: "warning"
    };
  }


  // Local budget restriction or provider cooldown.
  if (data.status === "waiting") {

    const providerCooldown =
      data.polling_reason === "provider_cooldown";

    return {

      text: (

        providerCooldown
          ? "API cooldown"
          : "API budget pause"

      ) + retryText(),

      state: "warning"
    };
  }


  // Recoverable network or server failure.
  if (data.status === "retrying") {

    return {

      text: (

        data.polling_reason === "network"
          ? "Connection interrupted"
          : "API temporarily unavailable"

      ) + retryText(),

      state: "warning"
    };
  }


  // Tracking session has ended.
  if (data.status === "paused") {

    let text = "Tracking session completed";

    if (data.polling_reason === "update_limit") {

      text = "Paused - update limit reached";

    } else if (data.polling_reason === "retry_after_session") {

      text = "Paused - retry exceeds session";

    } else if (data.polling_reason === "stopped") {

      text = "Tracking stopped";
    }

    return {

      text,

      state: "warning"
    };
  }


  // Fatal polling failure.
  if (data.status === "error") {

    let text = "Tracking stopped - check terminal";

    if (data.polling_reason === "authorization") {

      text = "API access denied";

    } else if (
      data.polling_reason === "repeated_provider_cooldown"
    ) {

      text = "Stopped - repeated API rate limit";
    }

    return {

      text,

      state: "error"
    };
  }


  // Other update errors.
  if (data.last_error) {

    return {

      text: hasData
        ? "Update failed - showing cached data"
        : "Aircraft update failed",

      state: "warning"
    };
  }


  // Waiting for the first successful snapshot.
  if (!hasData) {

    return {

      text: "Waiting for aircraft data...",

      state: "warning"
    };
  }


  // Stale aircraft snapshot.
  if (ageSeconds > staleAfterSeconds) {

    return {

      text: "Aircraft data is outdated",

      state: "warning"
    };
  }


  // Normal live tracking.
  return {

    text: "Data current - positions estimated",

    state: "live"
  };
}

// Resume tracking after a completed polling session.
async function resumeTracking() {

  const button =
    document.getElementById("resume-tracking");

  const message =
    document.getElementById("message");


  // Prevent repeated taps and mock-mode requests.
  if (resumeInProgress || mockSource || button.hidden) {

    return;
  }


  resumeInProgress = true;

  resumeVersion += 1;

  button.disabled = true;

  button.textContent = "Resuming...";


  try {

    const response = await fetch("/api/resume", {

      method: "POST",

      headers: {
        "Content-Type": "application/json"
      },

      body: JSON.stringify({}),

      cache: "no-store",

      signal: AbortSignal.timeout(5000)
    });


    if (!response.ok) {

      throw new Error(
        `Resume request returned ${response.status}`
      );
    }


    message.textContent = "Starting tracking...";

    message.dataset.state = "warning";


  } catch (error) {

    console.error(error);

    message.textContent =
      "Unable to resume - checking status";

    message.dataset.state = "warning";


  } finally {

    resumeVersion += 1;

    resumeInProgress = false;

    button.hidden = true;

    button.disabled = false;

    button.textContent = "Resume tracking";
  }
}

// Refresh aircraft data and connection status.
// Refresh aircraft data and connection status.
async function refreshStatus() {

  const message = document.getElementById("message");

  const button = document.getElementById("resume-tracking");

  const version = resumeVersion;


  try {

    const data = await getAircraft();


    // Ignore responses received during a session restart.
    if (

      resumeInProgress ||

      version !== resumeVersion

    ) {

      return;
    }


    planes.update(data);


    // Display the last successful aircraft update time.
    const updated = Date.parse(data.last_updated);

    if (Number.isFinite(updated)) {

      document.getElementById("updated").textContent =
        new Date(updated).toLocaleTimeString();
    }


    const status = describePollingStatus(

      data,

      Boolean(mockSource),

      Date.now(),

      DIM_AFTER_S
    );


    message.textContent = status.text;

    message.dataset.state = status.state;


    // Only display the button when the backend allows it.
    button.hidden =

      Boolean(mockSource) ||

      data.can_resume !== true;


  } catch (error) {

    console.error(error);


    if (

      resumeInProgress ||

      version !== resumeVersion

    ) {

      return;
    }


    button.hidden = true;

    message.textContent =
      "Can't reach the local server.";

    message.dataset.state = "error";


  } finally {

    // Schedule the next local cache request.
    // Requests never overlap.
    setTimeout(refreshStatus, REFRESH_MS);
  }
}


// Application entry point.
async function start() {

  try {

    // Retrieve the configuration from FastAPI.
    const config =
      await getJson("/api/config");


    // Initialize the map.
    const map = createMap(config);


    // Initialize the dynamic mock simulation when enabled.
    if (config.mock_mode) {

      const centre = [
        config.latitude,
        config.longitude
      ];

      const bounds = map.getBounds();

      const halfWidthM = distanceM(
        centre,
        [centre[0], bounds.getEast()]
      );

      const halfHeightM = distanceM(
        centre,
        [bounds.getNorth(), centre[1]]
      );

      mockSource = createMockSource(
        centre,
        halfWidthM,
        halfHeightM
      );


    } else if (
      new URLSearchParams(location.search).has("mock")
    ) {

      // A URL flag cannot stop a backend
      // that is already polling ADSB.lol.

      throw new Error(
        "Start the server with MOCK_MODE=true before mock testing."
      );
    }


    // Initialize the aircraft layer.
    planes = createAircraftLayer(map);

    // Connect the Resume Tracking button.
    document.getElementById("resume-tracking")

      .addEventListener("click", resumeTracking);

    // Begin refreshing aircraft data.
    refreshStatus();


  } catch (error) {

    console.error(error);

    const message =
      document.getElementById("message");

    message.textContent =
      new URLSearchParams(location.search).has("mock")

        ? "For mock mode, start server with MOCK_MODE=true."

        : "Map failed to load. Check console.";

    message.dataset.state = "error";
  }
}


// Export the status helper for automated tests.
if (
  typeof module !== "undefined" &&
  module.exports
) {

  module.exports = {
    describePollingStatus
  };

} else {

  start();
}
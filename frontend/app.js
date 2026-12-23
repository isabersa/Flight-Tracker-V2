
const METRES_PER_NM = 1852;
const REFRESH_MS = 3000;
const ZOOM_OFFSET = 1;
const STALE_THRESHOLD_SECONDS = 30;
// Open the page with ?mock to use fake planes
const MOCK = new URLSearchParams(location.search).has("mock");
let planes;


// Retrieve JSON from the local backend
async function getJson(url) {
  const response = await fetch(url);

  if (!response.ok) {
    throw new Error(`${url} returned ${response.status}`);
  }

  return response.json();
}


// Add selected geographical labels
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

    L.marker([location.lat, location.lon], {
      icon,
      interactive: false,
      keyboard: false,
      zIndexOffset: -1000
    }).addTo(map);
  });
}


// Initialize the fixed geographical map
function createMap(config) {
  const centre = [
    config.latitude,
    config.longitude
  ];

  const map = L.map("map", {
    zoomSnap: 0.25,

    // Disable user navigation
    zoomControl: false,
    dragging: false,
    scrollWheelZoom: false,
    doubleClickZoom: false,
    touchZoom: false,
    boxZoom: false,
    keyboard: false
  });


    // CARTO Dark Matter without geographical labels
    const cartoKey = encodeURIComponent(config.carto_api_key);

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


  // Calculate the initial viewing area
  const radius = config.radius_nm * METRES_PER_NM;

  const bounds = L.latLng(centre).toBounds(radius * 2);


  // Set fixed map position and zoom
  function fitMap() {
    const zoom = map.getBoundsZoom(bounds) + ZOOM_OFFSET;
    map.setView(centre, zoom, { animate: false });
  }

  fitMap();

  // Maintain framing when the window changes size
  map.on("resize", fitMap);


  // Add selected geographical labels
  addMapLabels(map);


  // Tracking centre marker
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


// Refresh aircraft count and connection status
async function getAircraft() {
  if (!MOCK) return getJson("/api/aircraft");

  const data = await getJson("/static/mock-aircraft.json");
  data.last_updated = new Date().toISOString();
  return data;
}


async function refreshStatus() {
  const message = document.getElementById("message");

  try {
    const data = await getAircraft();
    planes.update(data);

    if (data.last_updated) {
      const updated = new Date(data.last_updated);

      document.getElementById("updated").textContent =
        updated.toLocaleTimeString();

      const ageSeconds =
        (Date.now() - updated.getTime()) / 1000;

      if (MOCK) {
        message.textContent = "Mock data - testing mode";
        message.dataset.state = "warning";

      } else if (data.last_error) {
        message.textContent =
          "Update failed. Showing cached data.";

        message.dataset.state = "warning";

      } else if (ageSeconds > STALE_THRESHOLD_SECONDS) {
        message.textContent =
          "Aircraft data is outdated.";

        message.dataset.state = "warning";

      } else {
        message.textContent = "Data current";
        message.dataset.state = "live";
      }

    } else {
      message.textContent = data.last_error
        ? "Aircraft update failed."
        : "Waiting for aircraft data...";

      message.dataset.state = "warning";
    }

  } catch (error) {
    console.error(error);

    message.textContent =
      "Can't reach the local server.";

    message.dataset.state = "error";
  }

  // Schedule the next local cache request
  setTimeout(refreshStatus, REFRESH_MS);
}


// Application entry point
async function start() {
  try {
    const config = await getJson("/api/config");

    const map = createMap(config);
    planes = createAircraftLayer(map);

    refreshStatus();

  } catch (error) {
    console.error(error);

    const message = document.getElementById("message");

    message.textContent =
      "Map failed to load.";

    message.dataset.state = "error";
  }
}


start();
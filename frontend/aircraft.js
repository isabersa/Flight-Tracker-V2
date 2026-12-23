// Aircraft markers, freshness and the details panel.
const DIM_AFTER_S = 30;
const REMOVE_AFTER_S = 60;

const PLANE_SVG = `<svg viewBox="0 0 40 40" width="40" height="40">
  <path class="plane-shape" d="M20 2c2 0 3 3 3 7v6l14 8v4l-14-5v9l5 4v3l-8-2-8 2v-3l5-4v-9L3 27v-4l14-8V9c0-4 1-7 3-7z"/>
  <path class="diamond-shape" d="M20 9l11 11-11 11L9 20z"/>
</svg>`;

function createAircraftLayer(map) {
  const markers = new Map(); // ICAO -> Leaflet marker
  let snapshot = null;
  let selected = null;

  const panel = document.getElementById("details");
  const title = document.getElementById("details-title");
  const list = document.getElementById("details-list");

  // Position age now = age when fetched + age of our cached copy
  function ageOf(plane) {
  const timestamp = Date.parse(snapshot.last_updated);

  if (
    !Number.isFinite(timestamp) ||
    !Number.isFinite(plane.position_age_s)
  ) {
    return Infinity;
  }

  const cached = (Date.now() - timestamp) / 1000;

  return Math.max(0, plane.position_age_s)
    + Math.max(0, cached);
}

  function createMarker(plane) {
    const marker = L.marker([plane.latitude, plane.longitude], {
      icon: L.divIcon({
        className: "plane",
        html: PLANE_SVG + '<span class="plane-label"></span>',
        iconSize: [48, 48],
        iconAnchor: [24, 24],
      }),
    }).addTo(map);
    marker.on("click", () => {
      selected = plane.icao;
      render();
    });
    return marker;
  }

  // Change the existing elements instead of rebuilding the icon
  function updateMarker(marker, plane, age) {
    marker.setLatLng([plane.latitude, plane.longitude]);
    marker.setZIndexOffset(plane.icao === selected ? 1000 : 0);

    const element = marker.getElement();
    const direction = plane.heading_deg ?? plane.track_deg; // 0 is valid
    element.querySelector("svg").style.transform = `rotate(${direction ?? 0}deg)`;
    element.querySelector(".plane-label").textContent = plane.callsign;
    element.classList.toggle("no-direction", direction == null);
    element.classList.toggle("stale", age > DIM_AFTER_S);
    element.classList.toggle("selected", plane.icao === selected);
  }

  function showDetails(plane) {
    panel.hidden = selected === null;
    if (selected === null) return;

    list.replaceChildren();
    if (!plane) {
      title.textContent = "Signal lost or out of view";
      return;
    }
    const value = (number, unit) =>
      number == null ? "Unknown" : `${Math.round(number).toLocaleString()}${unit === "°" ? "" : " "}${unit}`;
    const degrees = plane.heading_deg ?? plane.track_deg;

    title.textContent = plane.callsign;
    const rows = [
      ["Type", plane.aircraft_type ?? "Unknown"],
      ["Registration", plane.registration ?? "Unknown"],
      ["Altitude", value(plane.altitude_ft, "ft")],
      ["Ground speed", value(plane.ground_speed_kt, "kt")],
      [plane.heading_deg != null ? "Heading" : "Track", value(degrees, "°")],
      ["Distance", plane.distance_nm == null ? "Unknown" : `${plane.distance_nm.toFixed(1)} NM`],
    ];
    for (const [name, text] of rows) {
      const term = document.createElement("dt");
      const detail = document.createElement("dd");
      term.textContent = name;
      detail.textContent = text; // textContent: never treat API data as HTML
      list.append(term, detail);
    }
  }

  function render() {
    if (!snapshot?.last_updated) return;

    const bounds = map.getBounds();
    const shown = new Map();

    for (const plane of snapshot.aircraft) {
      const age = ageOf(plane);
      if (age > REMOVE_AFTER_S) continue;
      if (!bounds.contains([plane.latitude, plane.longitude])) continue;

      if (!markers.has(plane.icao)) {
        markers.set(plane.icao, createMarker(plane));
      }
      updateMarker(markers.get(plane.icao), plane, age);
      shown.set(plane.icao, plane);
    }

    for (const [icao, marker] of markers) {
      if (!shown.has(icao)) {
        marker.remove();
        markers.delete(icao);
      }
    }

    document.getElementById("count").textContent = shown.size;
    document.getElementById("total").textContent = snapshot.aircraft_count;
    showDetails(shown.get(selected));
  }

  document.getElementById("details-close").addEventListener("click", () => {
    selected = null;
    panel.hidden = true;
    render();
  });

  // Keep ageing planes even if the local server stops responding
  setInterval(render, 1000);

  return {
    update(data) {
      snapshot = data;
      render();
    },
  };
}

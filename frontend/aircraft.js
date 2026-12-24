// Aircraft markers, freshness and the details panel.
// Freshness thresholds and motion helpers come from motion.js.


// Display the full aircraft model and original ICAO type.
function typeRows(plane) {

  const code = typeof plane.aircraft_type === "string"
    ? plane.aircraft_type.trim().toUpperCase()
    : "";

  const model = typeof plane.aircraft_model === "string"
    ? plane.aircraft_model.trim()
    : "";

  return [

    [
      "Aircraft",
      model || (code ? "Unknown model" : "Unknown")
    ],

    [
      "ICAO type",
      code || "Unknown"
    ],
  ];
}


const PLANE_SVG = `<svg viewBox="0 0 40 40" width="40" height="40">
  <path class="plane-shape" d="M20 2c2 0 3 3 3 7v6l14 8v4l-14-5v9l5 4v3l-8-2-8 2v-3l5-4v-9L3 27v-4l14-8V9c0-4 1-7 3-7z"/>
  <path class="diamond-shape" d="M20 9l11 11-11 11L9 20z"/>
</svg>`;


function createAircraftLayer(map) {

  const markers = new Map();

  let states = new Map();
  let lastStamp = -Infinity;
  let total = 0;
  let selected = null;

  const panel = document.getElementById("details");
  const title = document.getElementById("details-title");
  const list = document.getElementById("details-list");


  // Create an aircraft marker.
  function createMarker(plane) {

    const marker = L.marker(
      [plane.latitude, plane.longitude],
      {
        autoPanOnFocus: false,

        icon: L.divIcon({
          className: "plane",
          html: PLANE_SVG + '<span class="plane-label"></span>',
          iconSize: [48, 48],
          iconAnchor: [24, 24],
        }),
      }
    ).addTo(map);

    marker.on("click", () => {

      selected = plane.icao;

      refreshPresentation(Date.now());
    });

    return marker;
  }


  // Update existing marker elements without rebuilding the icon.
  function updateMarker(marker, plane, age) {

    marker.setZIndexOffset(
      plane.icao === selected ? 1000 : 0
    );

    const element = marker.getElement();

    // Prefer heading for aircraft icon orientation.
    // Fall back to ground track when heading is unavailable.
    const direction = validDirection(plane.heading_deg)

      ? plane.heading_deg

      : validDirection(plane.track_deg)

        ? plane.track_deg

        : null;

    element.querySelector("svg").style.transform =
      `rotate(${direction ?? 0}deg)`;

    element.querySelector(".plane-label").textContent =
      plane.callsign || plane.icao;

    element.classList.toggle(
      "no-direction",
      direction == null
    );

    element.classList.toggle(
      "stale",
      age > DIM_AFTER_S
    );

    element.classList.toggle(
      "selected",
      plane.icao === selected
    );
  }


  // Display information about the selected aircraft.
  function showDetails(state, now) {

    const plane = state?.plane;

    const age = state
      ? ageS(state, now)
      : Infinity;

    panel.hidden = selected === null;

    if (selected === null) return;

    list.replaceChildren();

    if (!plane) {

      title.textContent = "Signal lost or out of view";

      return;
    }


    const value = (number, unit) =>

      !Number.isFinite(number)

        ? "Unknown"

        : `${Math.round(number).toLocaleString()}${unit === "°" ? "" : " "}${unit}`;


    const headingKnown =
      validDirection(plane.heading_deg);

    const degrees = headingKnown

      ? plane.heading_deg

      : validDirection(plane.track_deg)

        ? plane.track_deg

        : null;


    title.textContent =
      plane.callsign || plane.icao;


    // Aircraft identification followed by flight information.
    const rows = [

      ...typeRows(plane),

      ["Registration", plane.registration ?? "Unknown"],

      ["Altitude", value(plane.altitude_ft, "ft")],

      ["Ground speed", value(plane.ground_speed_kt, "kt")],

      [
        headingKnown ? "Heading" : "Track",
        value(degrees, "°")
      ],

      [
        "Distance",

        !Number.isFinite(plane.distance_nm)

          ? "Unknown"

          : `${plane.distance_nm.toFixed(1)} NM`
      ],
    ];


    rows.push([
      "Position",
      `${positionMode(state, now)} · fix ${Math.round(age)} s old`
    ]);


    for (const [name, text] of rows) {

      const term = document.createElement("dt");
      const detail = document.createElement("dd");

      term.textContent = name;
      detail.textContent = text;

      list.append(term, detail);
    }
  }


  // Update aircraft positions using the motion engine.
  function move(now) {

    const bounds = map.getBounds();
    const visible = new Set();

    let changed = false;

    for (const [icao, state] of states) {

      // Remove aircraft with expired position data.
      if (ageS(state, now) > REMOVE_AFTER_S) {
        continue;
      }

      // Calculate the aircraft's current estimated position.
      const position = positionAt(state, now);

      // Only display aircraft within the map frame.
      if (!bounds.contains(position)) {
        continue;
      }

      visible.add(icao);

      const marker = markers.get(icao);

      if (marker) {

        const old = marker.getLatLng();

        // Avoid unnecessary marker position updates.
        if (

          Math.abs(old.lat - position[0]) > 1e-8 ||

          Math.abs(old.lng - position[1]) > 1e-8

        ) {

          marker.setLatLng(position);
        }

      } else {

        // Create a marker for a newly visible aircraft.
        const newMarker = createMarker({

          ...state.plane,

          latitude: position[0],

          longitude: position[1],
        });

        markers.set(icao, newMarker);

        changed = true;
      }
    }


    // Remove aircraft that have disappeared or left the map.
    for (const [icao, marker] of markers) {

      if (!visible.has(icao)) {

        marker.remove();

        markers.delete(icao);

        changed = true;
      }
    }

    return changed;
  }


  // Refresh labels, colours, counters and details.
  // This does not run on every animation frame.
  function refreshPresentation(now) {

    for (const [icao, marker] of markers) {

      const state = states.get(icao);

      updateMarker(
        marker,
        state.plane,
        ageS(state, now)
      );
    }


    document.getElementById("count").textContent =
      markers.size;

    document.getElementById("total").textContent =
      total;


    showDetails(

      markers.has(selected)

        ? states.get(selected)

        : null,

      now
    );
  }


  function render() {

    const now = Date.now();

    move(now);

    refreshPresentation(now);
  }


  // Aircraft animation loop.
  let lastFrame = -Infinity;

  function frame(time) {

    // Target approximately 30 FPS on a 60 Hz display.
    if (time - lastFrame >= 31) {

      lastFrame = time;

      const now = Date.now();

      if (move(now)) {

        refreshPresentation(now);
      }
    }

    requestAnimationFrame(frame);
  }

  requestAnimationFrame(frame);


  // Close the selected aircraft details panel.
  document.getElementById("details-close")

    .addEventListener("click", () => {

      selected = null;

      refreshPresentation(Date.now());
    });


  // Continue checking aircraft freshness even if
  // animation is throttled or a fetch fails.
  setInterval(render, 1000);


  return {

    update(data) {

      if (!data || !Array.isArray(data.aircraft)) {

        throw new Error("Invalid aircraft snapshot");
      }

      const fetchedAt =
        Date.parse(data.last_updated);


      // Ignore repeated or older cached snapshots.
      if (

        Number.isFinite(fetchedAt) &&

        fetchedAt > lastStamp

      ) {

        const now = Date.now();

        const next = new Map();


        for (const plane of data.aircraft) {

          if (

            !plane ||

            typeof plane.icao !== "string" ||

            !plane.icao

          ) {
            continue;
          }


          const state = ingest(

            states.get(plane.icao),

            plane,

            fetchedAt,

            now
          );


          if (state) {

            next.set(plane.icao, state);
          }
        }


        states = next;

        total = Number.isFinite(data.aircraft_count)

          ? data.aircraft_count

          : next.size;

        lastStamp = fetchedAt;
      }

      render();
    },
  };
}
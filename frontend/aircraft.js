// Aircraft markers, freshness and aircraft selection.
// Motion helpers and freshness thresholds come from motion.js.
// Aircraft details are rendered by panel.js.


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


// Aircraft marker shapes.
const PLANE_SVG = `<svg viewBox="0 0 40 40" width="40" height="40">
  <path class="plane-shape" d="M20 2c2 0 3 3 3 7v6l14 8v4l-14-5v9l5 4v3l-8-2-8 2v-3l5-4v-9L3 27v-4l14-8V9c0-4 1-7 3-7z"/>
  <path class="diamond-shape" d="M20 9l11 11-11 11L9 20z"/>
</svg>`;


// Initialize the aircraft layer.
function createAircraftLayer(map) {

  const markers = new Map();

  let states = new Map();

  let lastStamp = -Infinity;

  let total = 0;

  let selected = null;


  // Track how far the map has shifted.
  let mapShift = 0;


  const panel =
    document.getElementById("details");

  const title =
    document.getElementById("details-title");


  // Move the map if the selected aircraft would
  // otherwise be covered by the right-hand panel.
  function uncoverAircraft(marker) {

    if (

      !marker ||

      !map.latLngToContainerPoint ||

      !map.getSize ||

      !map.panBy

    ) {

      return;
    }


    const width = map.getSize().x;


    const point =
      map.latLngToContainerPoint(
        marker.getLatLng()
      );


    // The details panel occupies the right third.
    // Leave space for the aircraft icon.
    const visibleRight =
      (width * 2) / 3 - 32;


    // No movement is needed if the aircraft
    // is already visible.
    if (point.x <= visibleRight) {

      return;
    }


    const shift = Math.ceil(
      point.x - visibleRight
    );


    map.panBy(

      [shift, 0],

      {
        animate: false
      }
    );


    mapShift += shift;
  }


  // Restore the original map position.
  function restoreMap() {

    if (mapShift && map.panBy) {

      map.panBy(

        [-mapShift, 0],

        {
          animate: false
        }
      );
    }


    mapShift = 0;
  }


  // app.js refits the map when the viewport changes.
  // Reset the shift and keep the selected aircraft visible.
  map.on?.("resize", () => {

    mapShift = 0;

    if (selected !== null && markers.has(selected)) {

      uncoverAircraft(markers.get(selected));
    }
  });


  // Create an aircraft marker.
  function createMarker(plane) {

    const marker = L.marker(

      [plane.latitude, plane.longitude],

      {
        autoPanOnFocus: false,

        icon: L.divIcon({

          className: "plane",

          html:
            PLANE_SVG +
            '<span class="plane-label"></span>',

          iconSize: [48, 48],

          iconAnchor: [24, 24],
        }),
      }

    ).addTo(map);


    // Select an aircraft when its marker is tapped.
    marker.on("click", () => {

      selected = plane.icao;


      // Open the panel.
      refreshPresentation(Date.now());


      // Keep the selected aircraft visible.
      uncoverAircraft(marker);


      // Update markers after the map moves.
      render();
    });


    return marker;
  }


  // Update existing marker elements without
  // rebuilding the aircraft icon.
  function updateMarker(marker, plane, age) {

    marker.setZIndexOffset(

      plane.icao === selected

        ? 1000

        : 0
    );


    const element =
      marker.getElement();


    // Prefer heading for aircraft orientation.
    // Fall back to ground track when unavailable.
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

    panel.hidden = selected === null;


    if (selected === null) {

      return;
    }


    const plane = state?.plane;


    // Display callsign in the panel header.
    title.textContent = plane

      ? plane.callsign || plane.icao

      : "Signal lost or out of view";


    // Render the aircraft details through panel.js.
    // The guard also allows older marker-only tests
    // to run without loading the panel.
    if (typeof renderPanel === "function") {

      renderPanel(

        plane,

        state ? ageS(state, now) : null,

        state ? positionMode(state, now) : null
      );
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


      // Calculate the estimated aircraft position.
      const position = positionAt(state, now);


      // Only create markers within the map bounds.
      if (!bounds.contains(position)) {

        continue;
      }


      visible.add(icao);


      const marker = markers.get(icao);


      if (marker) {

        const old = marker.getLatLng();


        // Avoid unnecessary marker updates.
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


    // Remove aircraft that have disappeared
    // or moved outside the map bounds.
    for (const [icao, marker] of markers) {

      if (!visible.has(icao)) {

        marker.remove();

        markers.delete(icao);

        changed = true;
      }
    }


    return changed;
  }


  // Refresh aircraft labels, colours,
  // counters and the selected details panel.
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


  // Update both motion and presentation.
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


      // Hide the panel before resetting the map.
      panel.hidden = true;


      // Return to the original tracking position.
      restoreMap();


      render();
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
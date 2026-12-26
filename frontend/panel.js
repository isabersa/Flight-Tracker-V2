// Selected aircraft information panel.
// Airline, aircraft and route identification come from the backend.

const PHOTO_CREDITS = {};

const ROUTE_MAX_AGE_S = 30;


// Retrieve an element from the aircraft panel.
function panelElement(id) {

  return document.getElementById(id);
}


// Update panel text safely.
function panelText(id, text) {

  panelElement(id).textContent = text;
}


// Load images only when their source changes.
function panelImage(id, src, fallbackId) {

  const image = panelElement(id);
  const fallback = panelElement(fallbackId);

  if (image.dataset.src === src) return;

  image.dataset.src = src;


  function show(loaded) {

    image.hidden = !loaded;
    fallback.hidden = loaded;
  }


  show(false);

  image.onload = null;
  image.onerror = null;


  if (!src) {

    image.removeAttribute("src");

    return;
  }


  image.onload = () => {

    if (image.dataset.src === src) {

      show(true);
    }
  };


  image.onerror = () => {

    if (image.dataset.src === src) {

      show(false);
    }
  };


  image.src = src;
}


// Validate airport identification.
function validRouteAirport(airport) {

  return Boolean(

    airport &&

    typeof airport.icao === "string" &&

    /^[A-Z0-9]{3,4}$/.test(airport.icao) &&

    typeof airport.code === "string" &&

    /^[A-Z0-9]{3,4}$/.test(airport.code)
  );
}


// Display the estimated aircraft route.
function renderRoute(plane, age) {

  const route = plane?.route;

  const known = panelElement("route-known");

  const unknown = panelElement("route-unknown");


  // Check that the route involves Toronto Pearson.
  const arrival =

    route?.direction === "arrival" &&

    route?.destination?.icao === "CYYZ";


  const departure =

    route?.direction === "departure" &&

    route?.origin?.icao === "CYYZ";


  // Only display valid and sufficiently recent routes.
  const valid = Boolean(

    route &&

    route.estimated === true &&

    !plane.on_ground &&

    Number.isFinite(age) &&

    age >= 0 &&

    age <= ROUTE_MAX_AGE_S &&

    validRouteAirport(route.origin) &&

    validRouteAirport(route.destination) &&

    route.origin.icao !== route.destination.icao &&

    (arrival || departure)
  );


  known.hidden = !valid;

  unknown.hidden = valid;


  // Clear previous route information if unavailable.
  if (!valid) {

    panelText("route-origin-code", "");

    panelText("route-origin-city", "");

    panelText("route-destination-code", "");

    panelText("route-destination-city", "");

    return;
  }


  // Display origin.
  panelText(

    "route-origin-code",

    route.origin.code
  );


  panelText(

    "route-origin-city",

    typeof route.origin.city === "string"

      ? route.origin.city

      : ""
  );


  // Display destination.
  panelText(

    "route-destination-code",

    route.destination.code
  );


  panelText(

    "route-destination-city",

    typeof route.destination.city === "string"

      ? route.destination.city

      : ""
  );
}

// Format aircraft Mach number.
function formatMachNumber(mach) {

  return Number.isFinite(mach) && mach >= 0
    ? mach.toFixed(2)
    : "–";
}


// Classify aircraft vertical movement.
function classifyVerticalMovement(rate) {

  if (!Number.isFinite(rate)) {
    return "–";
  }

  if (rate >= 300) {
    return "Climbing";
  }

  if (rate <= -300) {
    return "Descending";
  }

  return "Level";
}

// Display the selected aircraft.
function renderPanel(plane, age, mode) {

  panelElement("details-body").hidden = !plane;


  // Update route information.
  renderRoute(plane, age);


  // Clear the panel if the aircraft disappears.
  if (!plane) {

    if (typeof updateFacts === "function") {

      updateFacts(null);
    }

    panelText("details-airline", "");
    panelText("logo-code", "–");

    panelImage(
      "airline-logo",
      "",
      "logo-code"
    );

    panelImage(
      "aircraft-photo",
      "",
      "photo-placeholder"
    );

    panelText("photo-credit", "");

    return;
  }


  // Airline identification from the backend.
  const airlineCode =
    plane.airline_icao || "";

  const airlineName =
    plane.airline_name || "Airline unknown";


  // Only permit local airline logo paths.
  const logo =

    typeof plane.airline_logo === "string" &&

    /^\/static\/assets\/airlines\/[A-Z]{3}\.(png|svg|webp|jpe?g)$/i.test(
      plane.airline_logo
    )

      ? plane.airline_logo

      : "";


  panelText("details-airline", airlineName);

  panelText("logo-code", airlineCode || "–");


  panelImage(
    "airline-logo",
    logo,
    "logo-code"
  );


  // Aircraft identification.
  const code = typeof plane.aircraft_type === "string"

    ? plane.aircraft_type.trim().toUpperCase()

    : "";


  const model = typeof plane.aircraft_model === "string"

    ? plane.aircraft_model.trim()

    : "";


  // Display the full aircraft model.
  panelText(

    "details-model",

    model || code || "Unknown aircraft"
  );

    // Update aircraft-specific facts and stories.
  if (typeof updateFacts === "function") {

    updateFacts(

      plane,

      code,

      model || code || "Unknown aircraft"
    );
  }

  // Display ICAO aircraft type and registration.
  panelText(

    "details-maker",

    [code, plane.registration]

      .filter(Boolean)

      .join(" · ")
  );


  // Representative aircraft photograph.
  const photoCode =

    /^[A-Z0-9]{2,4}$/.test(code)

      ? code

      : "";


  panelImage(

    "aircraft-photo",

    photoCode

      ? `/static/assets/aircraft/${photoCode}.jpg`

      : "",

    "photo-placeholder"
  );


  panelText(

    "photo-credit",

    PHOTO_CREDITS[photoCode] || ""
  );


  // Format numerical flight information.
  function value(number, unit) {

    return Number.isFinite(number)

      ? `${Math.round(number).toLocaleString()}${unit}`

      : "–";
  }


    // Aircraft vertical rate.
  const rate = plane.vertical_rate_fpm;


  // Aircraft Mach number.
  panelText(
    "stat-mach",
    formatMachNumber(plane.mach)
  );


  // Aircraft vertical movement.
  panelText(
    "stat-flight-status",
    classifyVerticalMovement(rate)
  );


  const arrow = rate > 0

    ? "↑ "

    : rate < 0

      ? "↓ "

      : "";


  // Prefer aircraft heading when available.
  const headingKnown =
    Number.isFinite(plane.heading_deg);


  // Aircraft altitude.
  panelText(

    "stat-altitude",

    value(plane.altitude_ft, " ft")
  );


  // Aircraft ground speed.
  panelText(

    "stat-speed",

    value(plane.ground_speed_kt, " kt")
  );


  // Aircraft vertical rate.
  panelText(

    "stat-rate",

    Number.isFinite(rate)

      ? arrow + value(Math.abs(rate), " fpm")

      : "–"
  );


  // Heading or ground track.
  panelText(

    "stat-direction-label",

    headingKnown ? "Heading" : "Track"
  );


  panelText(

    "stat-direction",

    value(

      headingKnown

        ? plane.heading_deg

        : plane.track_deg,

      "°"
    )
  );


  // Distance from the tracking centre.
  const distance = Number.isFinite(plane.distance_nm)

    ? `${plane.distance_nm.toFixed(1)} NM away`

    : "";


  // Position freshness.
  const freshness = Number.isFinite(age)

    ? `fix ${Math.round(age)} s old`

    : "fix age unknown";


  panelText(

    "details-position",

    [distance, mode, freshness]

      .filter(Boolean)

      .join(" · ")
  );


  // Aircraft emergency information.
  const emergency =

    plane.emergency &&

    plane.emergency !== "none";


  panelText(

    "details-alert",

    emergency

      ? `Emergency: ${plane.emergency} (squawk ${plane.squawk ?? "?"})`

      : ""
  );
}
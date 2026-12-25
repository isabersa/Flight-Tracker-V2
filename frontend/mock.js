// Deterministic, four-minute mock scenario.
// No aircraft network requests.

const mockMath =
  typeof module !== "undefined" && module.exports
    ? require("./motion.js")
    : { destination, distanceM };

const MOCK_STEP_S = 15;
const MOCK_CYCLE_S = 240;


// Aircraft type names used by the mock simulation.
// Automated tests compare these names against our database.
const MOCK_TYPES = {

  "B738": [
    "Boeing",
    "Boeing 737-800"
  ],

  "DH8D": [
    "De Havilland Canada",
    "De Havilland Canada Dash 8-400 (Q400)"
  ],

  "A21N": [
    "Airbus",
    "Airbus A321neo"
  ],

  "B77W": [
    "Boeing",
    "Boeing 777-300ER"
  ],

  "B38M": [
    "Boeing",
    "Boeing 737 MAX 8"
  ],

  "A388": [
    "Airbus",
    "Airbus A380-800"
  ],

  "C172": [
    "Cessna",
    "Cessna 172 Skyhawk"
  ],

  "A359": [
    "Airbus",
    "Airbus A350-900"
  ],

  "E295": [
    "Embraer",
    "Embraer E195-E2"
  ],

  "A320": [
    "Airbus",
    "Airbus A320"
  ],

  "C30J": [
    "Lockheed",
    "Lockheed C-130J Super Hercules"
  ]
};


// Assign an aircraft type to each simulated aircraft.
const MOCK_CODES = {

  "CRUISE": "B738",
  "TURN": "DH8D",
  "SPEED": "A21N",
  "NORTH": "B77W",
  "WOBBLE": "B38M",
  "JUMP": "A388",
  "NEW": "C172",
  "LEAVE": "A359",
  "ENTER": "E295",
  "NODIR": "ZZZZ",
  "REPEAT": "A320",
  "STALE": "C30J",
  "GONE": null

};


// Airline branding scenarios for offline testing.
// Format: [ICAO operator, operator name, logo URL].
const MOCK_AIRLINES = {

  "CRUISE": [
    "UAL",
    "United Airlines",
    "/static/assets/airlines/UAL.png"
  ],

  "TURN": [
    "JZA",
    "Jazz Aviation",
    "/static/assets/airlines/JZA.png"
  ],

  "SPEED": [
    "ACA",
    "Air Canada",
    "/static/assets/airlines/ACA.png"
  ],

  // Known airline without a local logo.
  "NORTH": [
    "ETD",
    "Etihad Airways",
    null
  ],

  // Test Air Canada Rouge branding.
  "WOBBLE": [
    "ROU",
    "Air Canada Rouge",
    "/static/assets/airlines/ROU.png"
  ],

  "JUMP": [
    "UAE",
    "Emirates",
    "/static/assets/airlines/UAE.png"
  ],

  // Private aircraft scenario.
  "NEW": [
    null,
    null,
    null
  ],

  "LEAVE": [
    "QTR",
    "Qatar Airways",
    "/static/assets/airlines/QTR.png"
  ],

  "ENTER": [
    "POE",
    "Porter Airlines",
    "/static/assets/airlines/POE.png"
  ],

  // Unknown operator scenario.
  "NODIR": [
    null,
    null,
    null
  ],

  // Intentionally broken logo path.
  // The actual Lufthansa logo is DLH.png.
  // Verify that the frontend falls back correctly.
  "REPEAT": [
    "DLH",
    "Lufthansa",
    "/static/assets/airlines/DLH.jpeg"
  ],

  "STALE": [
    null,
    null,
    null
  ],

  "GONE": [
    null,
    null,
    null
  ]
};


// Airport information for simulated routes.
// Format: [IATA airport code, city].
const MOCK_AIRPORTS = {

  "CYYZ": ["YYZ", "Toronto"],

  "KORD": ["ORD", "Chicago"],

  "CYUL": ["YUL", "Montreal"],

  "CYVR": ["YVR", "Vancouver"],

  "OMAA": ["AUH", "Abu Dhabi"],

  "MMPR": ["PVR", "Puerto Vallarta"],

  "OMDB": ["DXB", "Dubai"],

  "OTHH": ["DOH", "Doha"],

  "CYOW": ["YOW", "Ottawa"],

  "EDDF": ["FRA", "Frankfurt"]
};


// Simulated routes.
// Format: [origin ICAO, destination ICAO].
const MOCK_ROUTES = {

  "CRUISE": ["KORD", "CYYZ"],

  "TURN": ["CYYZ", "CYUL"],

  "SPEED": ["CYYZ", "CYVR"],

  "NORTH": ["OMAA", "CYYZ"],

  "WOBBLE": ["MMPR", "CYYZ"],

  "JUMP": ["OMDB", "CYYZ"],

  "NEW": null,

  "LEAVE": ["CYYZ", "OTHH"],

  "ENTER": ["CYOW", "CYYZ"],

  "NODIR": null,

  "REPEAT": ["EDDF", "CYYZ"],

  // Intentionally provide a route with stale position data
  // to verify that the frontend rejects it.
  "STALE": ["CYOW", "CYYZ"],

  "GONE": null

};


// Generate route data using the backend's route structure.
function createMockRoute(name) {

  const route = MOCK_ROUTES[name];

  if (!route) return null;


  const [origin, destination] = route;

  const originAirport = MOCK_AIRPORTS[origin];

  const destinationAirport = MOCK_AIRPORTS[destination];


  if (!originAirport || !destinationAirport) {

    return null;
  }


  return {

    origin: {

      icao: origin,

      code: originAirport[0],

      city: originAirport[1]
    },

    destination: {

      icao: destination,

      code: destinationAirport[0],

      city: destinationAirport[1]
    },

    direction:

      destination === "CYYZ"

        ? "arrival"

        : "departure",

    source: "mock",

    estimated: true
  };
}


function createMockSource(
  centre,
  halfWidthM,
  halfHeightM,
  startMs = Date.now()
) {

  const { destination, distanceM } = mockMath;

  const w = halfWidthM / 1000;
  const h = halfHeightM / 1000;


  // Scale simulated aircraft positions
  // to the actual map viewport.
  const script = [

    ["CRUISE", -0.5*w, 0.3*h, () => 90, () => 250],

    ["TURN", 0.3*w, -0.3*h, s => (s*1.5)%360, () => 200],

    ["SPEED", -0.5*w, -0.45*h, () => 90, s => s < 60 ? 150 : 300],

    ["NORTH", 0.1*w, -0.65*h, () => 0, () => 120],

    ["WOBBLE", -0.1*w, 0.50*h, () => 90, () => 180],

    ["JUMP", 0.35*w, 0.35*h, () => 270, () => 180],

    ["NEW", -0.2*w, -0.15*h, () => 45, () => 180],

    ["LEAVE", w - 2, 0.1*h, () => 90, () => 300],

    ["ENTER", -w - 2, -0.1*h, () => 90, () => 300],

    ["NODIR", -0.1*w, -0.55*h, () => null, () => null],

    ["REPEAT", 0.15*w, 0.72*h, () => 270, () => 170],

    ["STALE", 0.6*w, -0.55*h, () => 180, () => 120],

    ["GONE", 0.65*w, 0.6*h, () => 180, () => 120],
  ];


  let previousKey = null;

  let previous = null;


  // Generate an aircraft snapshot.
  return function snapshotAt(now = Date.now()) {

    const elapsed =
      Math.max(0, now - startMs) / 1000;

    const cycle =
      Math.floor(elapsed / MOCK_CYCLE_S);

    let tick = Math.floor(
      elapsed % MOCK_CYCLE_S / MOCK_STEP_S
    );


    // Simulate a signal outage from 2:00 until 3:30.
    if (tick > 8 && tick < 14) {

      tick = 8;
    }


    const key = `${cycle}:${tick}`;


    // Return the same snapshot between simulated updates.
    if (key === previousKey) {

      return previous;
    }


    const t = tick * MOCK_STEP_S;

    const aircraft = [];


    for (
      const [name, east, north, trackAt, speedAt] of script
    ) {

      // NEW appears after 30 seconds
      // and disappears after 90 seconds.
      if (

        name === "NEW" &&

        (t < 30 || t >= 90)

      ) {

        continue;
      }


      // REPEAT retains its previous position
      // in every odd-numbered snapshot.
      const fixT = name === "REPEAT"

        ? (tick - tick % 2) * MOCK_STEP_S

        : t;


      // Simulate aircraft with old position measurements.
      const age =

        name === "STALE" ? 45

          : name === "GONE" ? 90

          : 1;


      // Calculate the aircraft's initial position.
      let pos = destination(

        ...destination(
          ...centre,
          90,
          east * 1000
        ),

        0,

        north * 1000
      );


      // Simulate aircraft movement one second at a time.
      for (
        let s = 0;
        s < Math.max(0, fixT - age);
        s++
      ) {

        if (trackAt(s) != null) {

          pos = destination(
            ...pos,
            trackAt(s),
            speedAt(s) * 1852 / 3600
          );
        }
      }


      // Introduce a small position discrepancy.
      if (name === "WOBBLE" && tick % 2) {

        pos = destination(
          ...pos,
          0,
          200
        );
      }


      // Introduce a large position discrepancy.
      if (name === "JUMP" && tick >= 4) {

        pos = destination(
          ...pos,
          0,
          5000
        );
      }


      const track = trackAt(fixT);


      // Generate normalized aircraft data.
      aircraft.push({

        icao: name,

        callsign: name,

        registration: null,


        // Aircraft identification.
        aircraft_type: MOCK_CODES[name],

        aircraft_manufacturer:
          MOCK_TYPES[MOCK_CODES[name]]?.[0] ?? null,

        aircraft_model:
          MOCK_TYPES[MOCK_CODES[name]]?.[1] ?? null,


        // Airline identification and branding.
        airline_icao:
          MOCK_AIRLINES[name]?.[0] ?? null,

        airline_name:
          MOCK_AIRLINES[name]?.[1] ?? null,

        airline_logo:
          MOCK_AIRLINES[name]?.[2] ?? null,


        // Estimated route information.
        route: createMockRoute(name),


        // Aircraft position.
        latitude: pos[0],

        longitude: pos[1],

        altitude_ft: 5000,


        // Aircraft motion.
        ground_speed_kt: speedAt(fixT),


        // Simulated Mach number.
        mach:
          name === "NODIR" ? null
            : name === "CRUISE" ? 0.38
            : name === "TURN" ? 0.30
            : name === "SPEED" ? (fixT < 60 ? 0.23 : 0.46)
            : name === "JUMP" ? 0.27
            : 0.32,


        // Simulated vertical movement.
        vertical_rate_fpm:
          name === "TURN" ? 1200
            : name === "JUMP" ? -832
            : name === "NODIR" ? null
            : 0,

        track_deg: track,

        heading_deg:

          name === "CRUISE" ? null : track,


        distance_nm:
          distanceM(centre, pos) / 1852,

        bearing_deg: null,

        on_ground: false,


        // Aircraft data freshness.
        position_age_s:
          age + t - fixT,

        is_stale:
          age + t - fixT > 30,

        squawk: null,

        emergency: "none",
      });
    }


    previousKey = key;


    previous = {

      last_updated: new Date(

        startMs +

        (cycle * MOCK_CYCLE_S + t) * 1000

      ).toISOString(),

      last_error: null,

      aircraft_count: aircraft.length,

      aircraft,
    };


    return previous;
  };
}


// Export for automated testing.
if (
  typeof module !== "undefined" &&
  module.exports
) {

  module.exports = {
    createMockSource
  };
}
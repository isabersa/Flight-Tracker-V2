# Flight Route Database

## Data source

- Source: Virtual Radar Server Standing Data
- Repository: https://github.com/vradarserver/standing-data
- Licence: CC0 1.0
- Source commit: a914e9a64f4881777fecaaa0e14657683ac0f255

## Database contents

The generated database contains:

- 5,482 unique YYZ-related callsigns
- 263 airports
- Airport ICAO and IATA identifiers
- Airport city names
- Airport coordinates
- Known origin and destination airport combinations

## Purpose

Flight Tracker V2 uses a local route database to provide
estimated flight itineraries without requiring additional
external flight route API requests.

Only flights arriving at or departing from Toronto Pearson
International Airport (CYYZ / YYZ) are supported.

## Route validation

A route is displayed only when:

- The original ADS-B callsign is recognized.
- The callsign has an unambiguous two-airport route.
- The route involves Toronto Pearson.
- The aircraft is airborne.
- Aircraft position data is sufficiently recent.
- Ground speed is at least 70 knots.
- Aircraft distance from YYZ is between 2 and 60 NM.
- Ground track is consistent with the expected direction,
  within a tolerance of 75 degrees.

Position measurements older than 30 seconds are rejected.

These validation thresholds are provisional and may be
adjusted following further testing.

## Limitations

Routes are estimates based on standing data and aircraft
movement, not confirmed live flight itineraries.

Flight assignments may change over time. Aircraft may also
follow departure procedures, approach patterns, or holding
patterns that do not align with the expected direction.

Missing, ambiguous, unsupported, or inconsistent routes
are displayed as Unknown.

The system prioritizes conservative route identification
over maximum coverage.

## Database regeneration

From the repository root, run:

    python scripts/build_routes.py

The script downloads the pinned standing-data revision and
generates routes.json.

To update the source database:

1. Update the pinned source commit in build_routes.py.
2. Update the source commit documented in this README.
3. Regenerate routes.json.
4. Review the generated database.
5. Run all automated tests.
6. Commit the updated files.

Do not manually edit routes.json.

Rebuilding the database requires internet access.
Normal route lookups use local files.

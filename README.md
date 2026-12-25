# Flight Tracker V2

An interactive, Raspberry Pi-based flight tracking system designed to
visualize live aircraft movements on a geographical map using ADS-B data
and a touchscreen interface.

## Project Overview

Flight Tracker V2 is the second iteration of my original ESP32-based
e-paper flight tracker.

While V1 focused on displaying nearby aircraft information on a low-power
monochrome display, V2 introduces a full-colour flight tracking interface
with smooth aircraft animations, interactive aircraft selection, local
aviation databases, and detailed flight information.

The system focuses on aircraft operating around Toronto Pearson
International Airport (YYZ) and the Greater Toronto Area.

The application is being developed on Windows before deployment onto a
standalone Raspberry Pi with a 7-inch touchscreen display.

## Features

### Live Aircraft Tracking

- Aircraft data retrieval through the ADSB.lol API.
- Fixed geographical tracking region.
- Automatic exclusion of ground vehicles and non-airborne aircraft.
- Aircraft position, altitude, speed, heading, and vertical rate.
- Distance from the configured tracking centre.
- Position freshness monitoring and stale aircraft removal.
- Backend caching to minimize external API requests.

### API Request Management

The backend includes persistent API request accounting, automatic
rate-limit protection, and controlled polling sessions.

- SQLite-based request history that survives application restarts.
- Rolling request limits across multiple time windows.
- Request budget validation before external API calls.
- Automatic cooldown handling following HTTP 429 responses.
- Support for the provider's Retry-After header.
- Progressive retry backoff following temporary network failures.
- Automatic polling termination following authorization failures.
- Configurable session duration and maximum update count.
- Preservation of the last successful aircraft snapshot during failures.
- Frontend indicators for API cooldowns, retries, and paused sessions.
- Touchscreen Resume Tracking button following normal session completion.
- Session restart without restarting the backend or resetting request history.
- Protection against simultaneous polling sessions.
- Resume prevention during mock mode, unresolved API failures, and shutdown.

### Interactive Flight Map

- Leaflet.js geographical map.
- CARTO Dark Matter basemap.
- Selected geographical labels for the Greater Toronto Area.
- Directional aircraft markers.
- Smooth aircraft position estimation between API updates.
- Approximately 30 FPS target animation rate.
- Fixed map navigation with aircraft selection.
- Automatic map adjustment when necessary to keep selected aircraft visible.

### Aircraft Information Panel

Selecting an aircraft opens a dedicated information panel on the right
third of the display.

The panel includes:

- Aircraft callsign.
- Airline name and logo, when available.
- Full aircraft manufacturer and model identification.
- ICAO aircraft type code.
- Aircraft registration, when available.
- Estimated departure and arrival airports.
- Ground speed.
- Altitude.
- Vertical rate.
- Heading or ground track.
- Distance from the tracking centre.
- Position freshness.
- Emergency information, when available.

The aircraft photograph component is implemented and supports locally
stored representative aircraft images. Images are being added separately.

### Route Identification

Estimated flight routes are identified using a local aviation database.

Only routes arriving at or departing from Toronto Pearson International
Airport are supported.

Route validation uses:

- Original ADS-B callsign.
- Known origin and destination airports.
- Aircraft position.
- Ground speed.
- Ground track.
- Distance from Toronto Pearson.
- Position freshness.

Unrecognized, ambiguous, inconsistent, or unsupported routes are displayed
as Unknown.

Route identification does not require additional external API requests.

Routes are estimates rather than confirmed live flight itineraries.

### Mock Simulation

A deterministic four-minute aircraft simulation is available for
development and testing.

The simulation includes:

- Different aircraft types and airlines.
- Straight and turning aircraft.
- Aircraft speed changes.
- Aircraft entering and leaving the map.
- Repeated and delayed aircraft positions.
- Simulated signal outages.
- Arrivals and departures.
- Unknown routes.
- Missing and broken image assets.

Mock mode does not consume ADSB.lol API requests. Map tiles may still
require an internet connection.

## Proposed Hardware

| Component | Specification |
|---|---|
| Processor | Raspberry Pi 4 Model B, 4 GB RAM |
| Display | Raspberry Pi Touch Display 2, 7-inch |
| Resolution | 1280 × 720, landscape |
| Storage | 64 GB microSD card |
| Power supply | 5.1 V, 3 A USB-C |
| Connectivity | Wi-Fi |
| Enclosure | Custom 3D-printed enclosure |

The hardware configuration is the intended deployment target and has
not yet been fully validated.

## Software Stack

| Technology | Purpose |
|---|---|
| Python | Backend and aircraft data processing |
| FastAPI | Local application server |
| Uvicorn | ASGI application server |
| HTTP / JSON | Communication between backend and frontend |
| JavaScript | Aircraft visualization and position estimation |
| HTML / CSS | User interface |
| Leaflet.js | Geographical map |
| CARTO Dark Matter | Dark map tiles |
| OpenStreetMap | Geographical map data |
| ADSB.lol | Live aircraft data |
| VRS Standing Data | Local aviation reference databases |
| Pytest | Python automated testing |
| Node.js | JavaScript automated testing |
| Raspberry Pi OS | Target embedded operating system |
| Chromium | Target fullscreen kiosk interface |
| SQLite | Persistent API request accounting |
| Git | Version control |

## System Architecture

```text
                  ADSB.lol API
                       |
                       v
                ADSB API Client
                       |
                       v
             Aircraft Normalization
                       |
       +---------------+---------------+
       |               |               |
       v               v               v
 Aircraft Types     Airlines         Routes
       |               |               |
       +---------------+---------------+
                       |
                       v
                Flight Tracker
                 Local Cache
                       |
                       v
                FastAPI Server
                       |
                       v
              Browser-based UI
                       |
             +---------+---------+
             |                   |
             v                   v
       Leaflet Map         Aircraft Panel
       Motion Engine       Local Images
```

The backend periodically retrieves live aircraft information and
normalizes the received ADS-B records.

Aircraft records are enriched using locally stored aircraft type,
airline, and route databases before being stored in the tracker cache.

The frontend retrieves cached aircraft snapshots through local HTTP
requests and uses a motion engine to estimate aircraft positions between
received measurements.

This separates external API polling from the frontend rendering rate.

## Local Aviation Databases

| Database | Records | Purpose |
|---|---:|---|
| Aircraft types | 2,845 | Aircraft manufacturer and model identification |
| Airlines | 5,911 | Airline operator identification |
| YYZ routes | 5,482 | Estimated origin and destination lookup |
| Route airports | 263 | Airport identifiers, cities, and coordinates |

The databases are generated from pinned Virtual Radar Server Standing
Data revisions.

Custom overrides are maintained for aircraft and airline names where
necessary.

For additional information, see:

- [Aircraft type database](backend/data/aircraft_types/README.md)
- [Airline database](backend/data/airlines/README.md)
- [Route database](backend/data/routes/README.md)

## Repository Structure

```text
Flight-Tracker-V2/
|
|-- backend/
|   |-- data/
|   |   |-- aircraft_types/
|   |   |-- airlines/
|   |   `-- routes/
|   |
|   |-- aircraft.py
|   |-- aircraft_types.py
|   |-- airlines.py
|   |-- routes.py
|   |-- api_client.py
|   |-- request_budget.py
|   |-- tracker.py
|   |-- main.py
|   `-- test_connection.py
|
|-- frontend/
|   |-- assets/
|   |   |-- airlines/
|   |   `-- aircraft/
|   |
|   |-- aircraft.js
|   |-- motion.js
|   |-- panel.js
|   |-- mock.js
|   |-- mock-aircraft.json
|   |-- app.js
|   |-- index.html
|   `-- style.css
|
|-- scripts/
|   |-- build_aircraft_types.py
|   |-- build_airlines.py
|   `-- build_routes.py
|
|-- tests/
|
|-- .env.example
|-- .gitignore
|-- pytest.ini
|-- requirements.txt
|-- LICENSE
`-- README.md
```

Local graphical assets may not be included in the repository and can
be installed separately.

## Initial Configuration

| Parameter | Target |
|---|---|
| Tracking region | Greater Toronto Area |
| Tracking radius | 25 nautical miles |
| External API polling interval | 15 seconds |
| Frontend cache refresh interval | 3 seconds |
| Aircraft animation rate | Approximately 30 FPS |
| Stale position threshold | Older than 30 seconds |
| Aircraft removal threshold | Older than 60 seconds |
| Daily operating duration | 2–3 hours |
| Hourly API request target | Approximately 240 |
| Daily API request target | Approximately 480–720 |
| Aircraft details panel | Right third of display |

The tracking centre, radius, and other configuration values can be
adjusted locally.

Request estimates assume a single continuously running backend at a
15-second polling interval. Actual usage may vary.

## API Request Budget

The application enforces conservative rolling request limits below
the provider allowance configured for this project.

| Time window | Provider allowance | Application limit |
|---|---:|---:|
| 30 seconds | 20 | 18 |
| 1 minute | 120 | 100 |
| 1 hour | 300 | 270 |
| 24 hours | 1,000 | 900 |

Provider allowances may change and should be verified independently.

Request history is stored locally in:

    data/request_budget.sqlite3

The database is excluded from Git and persists across backend restarts.

Requests are counted before transmission, including unsuccessful attempts.
The local budget does not account for requests made outside the application
or the provider's data-transfer allowance.

### Estimated API Consumption

At a 15-second polling interval:

| Operating duration | Estimated requests |
|---|---:|
| 5 minutes | 20 |
| 15 minutes | 60 |
| 30 minutes | 120 |
| 1 hour | 240 |
| 2 hours | 480 |
| 3 hours | 720 |

Frontend cache refreshes, aircraft animations, aircraft selection,
and local database lookups do not generate additional ADSB.lol requests.

### Polling Configuration

| Environment variable | Purpose |
|---|---|
| POLL_INTERVAL_SECONDS | External polling interval, minimum 15 seconds |
| SESSION_DURATION_MINUTES | Maximum session duration, 1–180 minutes |
| MAX_UPDATES | Optional request-attempt limit, 1–900 |
| MOCK_MODE | Disable external aircraft polling for simulation |

### Resuming Tracking

After a tracking session completes normally, a Resume Tracking
button appears in the tracking status panel.

Selecting this button starts a new session using the existing
configuration, aircraft cache, API client, and persistent request
budget.

Session counters and duration limits are reset, but accumulated API
request history is retained.

The polling interval applies within each session. A resumed session
may perform an immediate update, subject to the persistent request
budget.

The intended production configuration uses a 15-second polling interval
and a maximum three-hour session.

MAX_UPDATES can be left empty for duration-controlled production
sessions. The persistent request budget remains enforced.

The session duration applies to each application session, while
the rolling request budget persists across sessions and restarts.

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/isabersa/Flight-Tracker-V2.git
cd Flight-Tracker-V2
```

### 2. Create a Python virtual environment

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux / Raspberry Pi OS:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

Create a local .env file using .env.example as a template.

Configure the required ADSB.lol and CARTO credentials, together with
the local tracking settings.

Never commit actual API credentials.

## Running the Application

All commands should be executed from the repository root.

### Live Mode — Windows PowerShell

```powershell
$env:MOCK_MODE = "false"
$env:MAX_UPDATES = "5"

python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open:

http://127.0.0.1:8000/

The five-update limit is intended for development testing.

### Mock Mode — Windows PowerShell

```powershell
$env:MOCK_MODE = "true"

python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open:

http://127.0.0.1:8000/?mock

Mock mode disables backend aircraft API polling.

### Local API Endpoints

| Endpoint | Purpose |
|---|---|
| / | Flight tracking interface |
| /api/config | Application configuration |
| /api/aircraft | Cached aircraft information |
| /api/status | Backend tracking status |
| POST /api/resume | Restart a normally completed tracking session |

## Local Image Assets

### Airline Logos

Airline logos are stored locally under:

```text
frontend/assets/airlines/
```

Images are named using uppercase ICAO operator codes.

Examples:

```text
ACA.png
WJA.png
POE.png
UAL.png
```

Transparent PNG files are preferred.

When a logo is unavailable, the interface displays an operator code
or text fallback.

### Aircraft Photographs

Representative aircraft photographs are stored under:

```text
frontend/assets/aircraft/
```

Images are named using uppercase ICAO aircraft type codes.

Examples:

```text
A320.jpg
B738.jpg
DH8D.jpg
B77W.jpg
A388.jpg
```

Photographer credits can be configured in PHOTO_CREDITS within
frontend/panel.js.

Images represent the aircraft type and do not necessarily depict the
specific aircraft registration or operator being tracked.

Third-party graphical assets retain their original licensing and
attribution requirements.

## Database Generation

The aviation databases can be regenerated using:

```bash
python scripts/build_aircraft_types.py
python scripts/build_airlines.py
python scripts/build_routes.py
```

These scripts download pinned source data and generate the corresponding
local JSON databases.

Database regeneration is not required for normal application operation
when the generated files are already present.

## Automated Testing

The project includes automated backend and frontend tests covering:

- Aircraft data normalization.
- Aircraft filtering.
- Aircraft model identification.
- Airline identification.
- Logo resolution and fallback behaviour.
- Aircraft motion.
- Position freshness.
- Marker creation and removal.
- Aircraft selection.
- Mock simulation.
- Route identification.
- Route direction validation.
- Unknown and stale route handling.
- Aircraft panel presentation.
- Mach number presentation.
- Vertical flight status classification.
- Persistent SQLite request accounting.
- Rolling request budget enforcement.
- Request budget integration with the ADS-B API client.
- HTTP 429 response and cooldown handling.
- Network failure recovery and retry backoff.
- Automatic polling session termination.
- Frontend polling status presentation.

### Python Tests

```bash
python -m pytest -q
```

### JavaScript Tests — Windows PowerShell

```powershell
node --test (Get-ChildItem .\tests -Filter *.test.js | Select-Object -ExpandProperty FullName)
```

### JavaScript Tests — Linux

```bash
node --test tests/*.test.js
```

Python test dependencies and Node.js must be installed to run the
corresponding tests.

## Security and API Usage

- ADSB.lol credentials are stored locally.
- The ADSB.lol API key is not exposed to the frontend.
- Browser-facing map credentials must be appropriate for client-side use.
- External aircraft requests use a shared backend cache.
- Frontend refreshes do not directly consume ADSB.lol requests.
- Mock mode supports testing without live aircraft API usage.
- API usage must remain within the provider's assigned limits.

## Known Limitations

- Aircraft positions between received measurements are estimates.
- Aircraft with outdated position data are eventually removed.
- Estimated routes are not confirmed live itineraries.
- Route identification currently supports YYZ arrivals and departures only.
- Some aircraft models and operators may not be recognized.
- Local image availability depends on the installed assets.
- Map tile availability depends on internet connectivity.
- Raspberry Pi performance, touchscreen operation, and final display
  proportions still require hardware validation.

This project is intended for recreational flight tracking and is not
designed for operational aviation or navigation.

## Data Attribution

Live aircraft data is provided by
[ADSB.lol](https://www.adsb.lol/).

Geographical map data is provided by
[OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

Map tiles are provided by
[CARTO](https://carto.com/attributions).

Aircraft type, airline, airport, and route reference data is derived
from [Virtual Radar Server Standing Data](https://github.com/vradarserver/standing-data),
licensed under CC0 1.0.

Additional source information is documented alongside each generated
database.

Third-party data, map tiles, logos, and photographs remain subject to
their respective licensing and attribution requirements.

## License

The original software developed for this project is licensed under
the MIT License.

Third-party data, libraries, map tiles, and graphical assets remain
subject to their respective licenses.

## Project Status

The core flight tracking application, aircraft motion engine, local
aviation databases, airline branding, representative aircraft photographs,
estimated routes, and expanded flight telemetry are implemented.

Persistent API request accounting, rolling request limits, automatic
retry behaviour, and controlled polling sessions have been implemented.

The request management system has undergone automated testing and
controlled live API validation, including:

- Successful completion of a 20-request live polling session.
- Automatic polling termination at the configured request limit.
- Successful backend restart with persistent request history.
- Accurate request budget accounting across application sessions.

Network failure recovery and provider rate-limit handling have been
validated through automated tests.

Raspberry Pi deployment, touchscreen validation, fullscreen kiosk mode,
hardware performance testing, and physical enclosure development remain
pending.

## Author

**Ilia Saber**

Electrical Engineering and Artificial Intelligence Systems Engineering

Western University, Canada
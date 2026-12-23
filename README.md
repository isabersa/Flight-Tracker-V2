# Flight Tracker V2

An interactive, Raspberry Pi-based flight tracking system designed to visualize live aircraft movements on a geographical map using ADS-B data and a touchscreen interface.

## Project Overview

Flight Tracker V2 is the second iteration of my original ESP32-based e-paper flight tracker. While V1 focused on displaying information about nearby aircraft on a low-power monochrome display, V2 aims to introduce an interactive, full-colour flight radar with real-time aircraft visualization, smooth animations, and touchscreen controls.

The system will initially focus on aircraft operating around Toronto Pearson International Airport (YYZ) and the Greater Toronto Area.

## Project Objectives

- Retrieve live aircraft information through the ADSB.lol API.
- Display aircraft positions on an interactive geographical map.
- Animate aircraft movement using position, ground speed, and ground track.
- Allow users to select individual aircraft through a touchscreen interface.
- Display detailed aircraft and flight information.
- Optimize API usage through adaptive polling, caching, and rate limiting.
- Deploy the application as a standalone Raspberry Pi-powered device.

## Planned Features

- Live aircraft tracking
- Interactive geographical map
- Smooth aircraft movement and rotation
- Aircraft selection and detailed information panels
- Airline identification and logos
- Aircraft flight trails
- Altitude, speed, heading, and vertical speed visualization
- Map zooming and panning
- Automatic aircraft following
- Adaptive API polling
- API request budget management
- Dark-mode interface
- Automatic startup and fullscreen kiosk mode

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

## Software Stack

| Technology | Purpose |
|---|---|
| Python | Backend and aircraft data processing |
| FastAPI | Local application server |
| WebSockets | Real-time frontend communication |
| JavaScript | Aircraft visualization and animation |
| HTML/CSS | User interface |
| Leaflet.js | Interactive geographical map |
| OpenStreetMap | Geographical map data |
| ADSB.lol | Live aircraft data |
| Raspberry Pi OS | Embedded Linux operating system |
| Chromium | Fullscreen kiosk interface |
| Git | Version control |

## System Architecture

The system retrieves aircraft data through the ADSB.lol API, processes and validates the response using a Python backend, and distributes aircraft updates to a browser-based frontend.

The frontend renders aircraft positions, animations, flight trails, and interactive information panels using Leaflet.js.

The application will run locally on the Raspberry Pi and launch automatically in fullscreen mode.

## Initial Configuration

| Parameter | Target |
|---|---|
| Tracking region | Greater Toronto Area |
| Map centre | Bathurst Street and Steeles Avenue |
| Tracking radius | 25 nautical miles |
| API polling interval | 15 seconds |
| Target rendering rate | 30–60 FPS |
| Daily operating duration | 2–3 hours |
| Hourly API request target | 240 |
| Daily API request target | 480–720 |

Aircraft animation will use interpolation and limited position extrapolation between API updates. Estimated positions will be distinguished from recently reported positions where appropriate.

## Security

API credentials will be stored locally using environment variables and will not be committed to this repository.

## Data Attribution

Aircraft data is provided by [ADSB.lol](https://www.adsb.lol/) under the [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

Geographical map data is provided by [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

Any publicly used or distributed derivative databases will comply with the applicable ODbL attribution and share-alike requirements.

## License

The original software developed for this project is licensed under the MIT License. Third-party data, libraries, map tiles, and graphical assets remain subject to their respective licenses.

## Project Status

Currently under active development.

## Author

Ilia Saber

Electrical Engineering and Artificial Intelligence Systems Engineering

Western University, Canada

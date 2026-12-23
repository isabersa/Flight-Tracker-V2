"""FastAPI app: serves the map and cached aircraft data."""

import asyncio
import os

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from tracker import FlightTracker


FRONTEND_DIR = (
    Path(__file__).resolve().parent.parent / "frontend"
)


async def poll(app, stop_event):

    """Update the cache within the development request limit."""

    tracker = app.state.tracker
    max_updates = app.state.max_updates

    try:

        for number in range(max_updates):

            if stop_event.is_set():
                break

            # Run the blocking API request in a separate thread.
            success = await asyncio.to_thread(
                tracker.update
            )

            if not success:

                print("Polling stopped after API error.")
                break

            print(
                f"Update {number + 1}/{max_updates}: "
                f"{len(tracker.aircraft)} airborne aircraft"
            )

            if number < max_updates - 1:

                try:

                    await asyncio.wait_for(
                        stop_event.wait(),
                        timeout=tracker.poll_interval
                    )

                except asyncio.TimeoutError:
                    pass

    finally:

        app.state.polling_active = False

        print("Polling session completed.")


@asynccontextmanager
async def lifespan(app):

    max_updates = int(
        os.getenv("MAX_UPDATES", "5")
    )

    # Protect the ADSB.lol request allowance
    # during initial development.
    if not 1 <= max_updates <= 5:

        raise ValueError(
            "MAX_UPDATES must be between 1 and 5 "
            "during initial development."
        )

    tracker = FlightTracker()
    stop_event = asyncio.Event()

    app.state.tracker = tracker
    app.state.max_updates = max_updates

    # Mock mode never requests aircraft data from ADSB.lol.
    mock_mode = (
        os.getenv("MOCK_MODE", "false").lower() == "true"
    )

    app.state.mock_mode = mock_mode
    app.state.polling_active = not mock_mode

    task = (
        None if mock_mode
        else asyncio.create_task(
            poll(app, stop_event)
        )
    )

    try:

        yield

    finally:

        stop_event.set()

        try:

            if task:
                await task

        finally:

            tracker.close()


app = FastAPI(
    title="Flight Tracker V2",
    description="Live ADS-B aircraft tracking backend",
    version="0.1.0",
    lifespan=lifespan
)


# Serve frontend files.
app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR),
    name="static"
)


# Serve the main map interface.
@app.get("/", include_in_schema=False)
async def index():

    return FileResponse(
        FRONTEND_DIR / "index.html"
    )


# Provide the frontend with tracking configuration.
@app.get("/api/config")
async def config():

    tracker = app.state.tracker
    client = tracker.client

    return {

        "latitude": float(client.latitude),
        "longitude": float(client.longitude),
        "radius_nm": float(client.radius_nm),

        "poll_interval_seconds": tracker.poll_interval,

        "carto_api_key": os.environ["CARTO_API_KEY"],

        "mock_mode": app.state.mock_mode
    }


# Provide cached aircraft data.
@app.get("/api/aircraft")
async def aircraft():

    return app.state.tracker.get_snapshot()


# Provide backend connection and polling status.
@app.get("/api/status")
async def status():

    tracker = app.state.tracker

    snapshot = tracker.get_snapshot()

    snapshot.pop("aircraft", None)

    snapshot["polling_active"] = (
        app.state.polling_active
    )

    snapshot["poll_interval_seconds"] = (
        tracker.poll_interval
    )

    snapshot["status"] = (

        "mock" if app.state.mock_mode

        else "error" if snapshot["last_error"]

        else "initializing" if not snapshot["last_updated"]

        else "ready" if app.state.polling_active

        else "paused"
    )

    return snapshot
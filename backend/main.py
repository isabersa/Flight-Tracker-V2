"""FastAPI app: serves the map and cached aircraft data."""

import asyncio
import math
import os
import time

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from tracker import FlightTracker
from device_power import DevicePower, PowerControlError

FRONTEND_DIR = (
    Path(__file__).resolve().parent.parent / "frontend"
)


DEFAULT_SESSION_MINUTES = 180

MAX_SESSION_MINUTES = 180

MAX_DEVELOPMENT_UPDATES = 900


def set_polling_state(app, status, reason=None):

    """Update the server's polling state."""

    app.state.polling_status = status

    app.state.polling_reason = reason

def can_resume_polling(app):

    """Allow a fresh session only after normal completion."""

    state = app.state

    task = state.polling_task

    return (

        not state.mock_mode

        and not state.stop_event.is_set()

        and not state.polling_active

        and task is not None

        and task.done()

        and state.polling_status == "paused"

        and state.polling_reason in (
            "session_duration",
            "update_limit"
        )

        and state.tracker.get_snapshot().get(
            "failure_kind"
        ) is None
    )


def start_polling_session(app):

    """Start a new session without replacing the tracker."""

    state = app.state

    state.updates_attempted = 0

    state.next_poll_at = None

    state.session_ends_at = None

    state.polling_active = True


    set_polling_state(app, "initializing")


    state.polling_task = asyncio.create_task(

        poll(app, state.stop_event)
    )

def polling_info(app):

    """Return polling information without querying the API."""

    return {

        "status": app.state.polling_status,

        "polling_active": app.state.polling_active,

        "polling_reason": app.state.polling_reason,

        "next_poll_at": app.state.next_poll_at,

        "session_ends_at": app.state.session_ends_at,

        "updates_attempted": app.state.updates_attempted,

        "max_updates": app.state.max_updates,

        "can_resume": can_resume_polling(app),
    }


async def poll(app, stop_event):

    """Poll aircraft data within the configured session."""

    tracker = app.state.tracker

    max_updates = app.state.max_updates

    duration = app.state.session_duration_seconds


    # Use monotonic time for the session deadline so changes
    # to the system clock do not extend the session.
    loop = asyncio.get_running_loop()

    deadline = loop.time() + duration

    app.state.session_ends_at = time.time() + duration


    provider_deferrals = 0


    try:

        while True:

            # Stop when the application is shutting down.
            if stop_event.is_set():

                set_polling_state(
                    app,
                    "paused",
                    "stopped"
                )

                break


            # Stop when the configured session expires.
            if loop.time() >= deadline:

                set_polling_state(
                    app,
                    "paused",
                    "session_duration"
                )

                break


            # Optional development request limit.
            if (

                max_updates is not None

                and app.state.updates_attempted >= max_updates

            ):

                set_polling_state(
                    app,
                    "paused",
                    "update_limit"
                )

                break


            app.state.next_poll_at = None

            app.state.updates_attempted += 1


            # Run the blocking API request in a separate thread.
            success = await asyncio.to_thread(
                tracker.update
            )

            snapshot = tracker.get_snapshot()

            # Successful aircraft update.
            if success:

                set_polling_state(
                    app,
                    "ready"
                )

                provider_deferrals = 0
                delay = tracker.poll_interval


                print(
                    f"Update {app.state.updates_attempted}: "
                    f"{snapshot['aircraft_count']} airborne aircraft"
                )


            # Local request limit or API cooldown.
            elif snapshot["failure_kind"] == "deferred":

                retry_at = snapshot["retry_at"]

                reason = snapshot["failure_reason"]


                # Repeated provider cooldowns may risk key revocation.
                # Stop after a second provider deferral in this session.
                if reason == "provider_cooldown":

                    provider_deferrals += 1

                    if provider_deferrals >= 2:

                        set_polling_state(

                            app,

                            "error",

                            "repeated_provider_cooldown"
                        )

                        break


                set_polling_state(

                    app,

                    "waiting",

                    reason
                )


                # Convert the absolute cooldown timestamp
                # into a waiting period.
                delay = max(
                    1.0,
                    retry_at - time.time()
                )


                print(
                    f"Polling deferred: {reason}. "
                    f"Waiting approximately {delay:.0f} seconds."
                )


            # Recoverable network or server error.
            elif snapshot["failure_kind"] == "retryable":

                delay = snapshot["retry_delay_seconds"]


                set_polling_state(

                    app,

                    "retrying",

                    snapshot["failure_reason"]
                )


                print(
                    f"Temporary failure. "
                    f"Retrying in {delay:.0f} seconds."
                )


            # Fatal or unexpected error.
            else:

                set_polling_state(

                    app,

                    "error",

                    snapshot["failure_reason"]
                )

                print("Polling stopped after a fatal error.")

                break


            # Check shutdown again after the HTTP request.
            if stop_event.is_set():

                set_polling_state(
                    app,
                    "paused",
                    "stopped"
                )

                break


            # Avoid waiting after the final development update.
            if (

                max_updates is not None

                and app.state.updates_attempted >= max_updates

            ):

                set_polling_state(
                    app,
                    "paused",
                    "update_limit"
                )

                break


            remaining = deadline - loop.time()


            # Do not schedule another request beyond the session.
            if remaining <= 0 or delay >= remaining:

                set_polling_state(

                    app,

                    "paused",

                    (
                        "retry_after_session"
                        if not success
                        else "session_duration"
                    )
                )

                break


            app.state.next_poll_at = time.time() + delay


            # Wait in an interruptible manner, allowing the server
            # to shut down without waiting for the entire cooldown.
            try:

                await asyncio.wait_for(

                    stop_event.wait(),

                    timeout=delay
                )

            except asyncio.TimeoutError:

                pass


    except Exception as error:

        set_polling_state(

            app,

            "error",

            "polling_loop_error"
        )

        print(f"Polling loop stopped: {error}")


    finally:

        app.state.polling_active = False

        app.state.next_poll_at = None

        print("Polling session completed.")


@asynccontextmanager
async def lifespan(app):

    # Production runtime, expressed in minutes.
    session_minutes = float(

        os.getenv(
            "SESSION_DURATION_MINUTES",
            str(DEFAULT_SESSION_MINUTES)
        )
    )


    if (

        not math.isfinite(session_minutes)

        or not 1 <= session_minutes <= MAX_SESSION_MINUTES

    ):

        raise ValueError(

            "SESSION_DURATION_MINUTES must be between "
            f"1 and {MAX_SESSION_MINUTES}."
        )


    # Optional development update limit.
    raw_max_updates = os.getenv(
        "MAX_UPDATES",
        ""
    ).strip()


    max_updates = (

        int(raw_max_updates)

        if raw_max_updates

        else None
    )


    if (

        max_updates is not None

        and not 1 <= max_updates <= MAX_DEVELOPMENT_UPDATES

    ):

        raise ValueError(

            "MAX_UPDATES must be between 1 and "
            f"{MAX_DEVELOPMENT_UPDATES}, or left empty."
        )


    tracker = FlightTracker()

    stop_event = asyncio.Event()


    app.state.tracker = tracker

    app.state.device_power = DevicePower()

    app.state.max_updates = max_updates

    app.state.session_duration_seconds = session_minutes * 60

    app.state.updates_attempted = 0

    app.state.next_poll_at = None

    app.state.session_ends_at = None


    # Mock mode never requests aircraft data from ADSB.lol.
    mock_mode = (

        os.getenv(
            "MOCK_MODE",
            "false"
        ).lower() == "true"
    )


    app.state.mock_mode = mock_mode

    app.state.polling_active = False

    app.state.stop_event = stop_event

    app.state.polling_task = None


    set_polling_state(

        app,

        "mock" if mock_mode else "initializing"
    )


    if not mock_mode:

        start_polling_session(app)


    try:

        yield


    finally:

        stop_event.set()

        try:

            # Wait for any current HTTP request to finish before
            # closing the shared HTTP session.
            task = app.state.polling_task

            if task is not None:

                await task

        finally:

            tracker.close()


app = FastAPI(

    title="Flight Tracker V2",

    description="Live ADS-B aircraft tracking backend",

    version="0.1.0",

    lifespan=lifespan
)

# Revalidate frontend files after software updates.
@app.middleware("http")
async def frontend_cache_control(request, call_next):

    response = await call_next(request)

    path = request.url.path

    if (
        path == "/"
        or (
            path.startswith("/static/")
            and Path(path).suffix.lower() in {
                ".html", ".css", ".js", ".json"
            }
        )
    ):

        response.headers["Cache-Control"] = "no-cache"

    return response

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


# Provide frontend configuration.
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

        "mock_mode": app.state.mock_mode,

        "session_duration_minutes": (
            app.state.session_duration_seconds / 60
        )
    }


# Provide cached aircraft and polling state.
@app.get("/api/aircraft")
async def aircraft():

    snapshot = app.state.tracker.get_snapshot()

    snapshot.update(
        polling_info(app)
    )

    return snapshot


# Provide backend connection, polling and budget status.
@app.get("/api/status")
async def status():

    tracker = app.state.tracker

    snapshot = tracker.get_snapshot()

    snapshot.pop("aircraft", None)


    snapshot.update(
        polling_info(app)
    )


    snapshot["poll_interval_seconds"] = tracker.poll_interval


    # Mock mode must not initialize the real request database.
    if app.state.mock_mode:

        snapshot["request_budget"] = None

    else:

        try:

            snapshot["request_budget"] = await asyncio.to_thread(
                tracker.get_budget_status
            )

        except Exception:

            snapshot["request_budget"] = None

            snapshot["budget_error"] = (
                "Request budget status unavailable."
            )


    return snapshot



# Start a fresh tracking session after normal completion.
@app.post("/api/resume", status_code=202)
async def resume(request: Request):

    content_type = request.headers.get("content-type", "")


    if content_type.split(";", 1)[0].strip().lower() != "application/json":

        raise HTTPException(

            status_code=415,

            detail="Send an application/json request."
        )


    if not can_resume_polling(app):

        raise HTTPException(

            status_code=409,

            detail="Tracking cannot be resumed in the current state."
        )


    start_polling_session(app)


    return polling_info(app)

# Report device power control availability.
@app.get("/api/device/power")
async def device_power_status():

    power = app.state.device_power

    return {

        "enabled": power.mode != "disabled",

        "mode": power.mode

    }


# Execute an explicitly confirmed local power action.
@app.post("/api/device/power/{action}")
async def device_power_action(
    action: str,
    request: Request
):

    # Restrict power actions to the local kiosk.
    if (
        request.client is None

        or request.client.host != "127.0.0.1"

        or request.headers.get("host")
        != "127.0.0.1:8000"

        or request.headers.get("origin")
        != "http://127.0.0.1:8000"

        or request.headers.get("x-flight-tracker-power")
        != "confirm"

        or request.headers.get(
            "sec-fetch-site",
            "same-origin"
        ) != "same-origin"
    ):

        raise HTTPException(

            status_code=403,

            detail="Local confirmed request required."

        )


    power = app.state.device_power

    if power.mode == "disabled":

        raise HTTPException(

            status_code=403,

            detail="Device power controls are disabled."

        )


    try:

        return await asyncio.to_thread(
            power.request,
            action
        )

    except ValueError as error:

        raise HTTPException(

            status_code=400,

            detail=str(error)

        ) from error

    except PowerControlError as error:

        raise HTTPException(

            status_code=409,

            detail=str(error)

        ) from error
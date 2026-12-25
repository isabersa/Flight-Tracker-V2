"""ADSB.lol API client with persistent request protection."""

import math
import os

from datetime import timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests

from dotenv import load_dotenv

from request_budget import (
    RequestBudget,
    RequestDeferred,
)


# Load configuration from the project root.
BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


# The fallback cooldown is intentionally conservative.
DEFAULT_COOLDOWN_SECONDS = 300

MINIMUM_COOLDOWN_SECONDS = 15


class APIAuthorizationError(Exception):

    """The API key is invalid or access is forbidden."""


def retry_deadline(value, now):

    """Convert Retry-After into an absolute UTC timestamp."""

    if value is not None:

        # Retry-After may contain a delay in seconds.
        try:

            delay = float(value)

            if (
                math.isfinite(delay)
                and delay >= 0
                and math.isfinite(now + delay)
            ):

                return now + max(
                    MINIMUM_COOLDOWN_SECONDS,
                    delay
                )

        except (TypeError, ValueError):

            pass


        # Retry-After may alternatively contain an HTTP date.
        try:

            date = parsedate_to_datetime(value)

            if date.tzinfo is None:

                date = date.replace(
                    tzinfo=timezone.utc
                )

            timestamp = date.timestamp()

            if math.isfinite(timestamp):

                return max(
                    now + MINIMUM_COOLDOWN_SECONDS,
                    timestamp
                )

        except (
            TypeError,
            ValueError,
            OverflowError,
            OSError
        ):

            pass


    # Missing or invalid Retry-After.
    return now + DEFAULT_COOLDOWN_SECONDS


class ADSBClient:

    def __init__(self, budget=None):

        self.api_key = os.getenv("ADSB_API_KEY")

        self.api_url = os.getenv("ADSB_API_URL")

        self.latitude = os.getenv("CENTER_LATITUDE")

        self.longitude = os.getenv("CENTER_LONGITUDE")

        self.radius_nm = os.getenv("RADIUS_NM")


        # Validate configuration.
        if not all([
            self.api_key,
            self.api_url,
            self.latitude,
            self.longitude,
            self.radius_nm
        ]):

            raise ValueError(
                "Missing required environment variables."
            )


        # Persistent request budget.
        # An alternative budget can be supplied during tests.
        self.budget = (
            budget
            if budget is not None
            else RequestBudget()
        )


        # Reuse the HTTP connection.
        self.session = requests.Session()

        self.session.headers.update({
            "x-api-key": self.api_key
        })


    def fetch_aircraft(self):

        # Construct geographic search endpoint.
        url = (
            f"{self.api_url.rstrip('/')}/v2/point/"
            f"{self.latitude}/"
            f"{self.longitude}/"
            f"{self.radius_nm}"
        )


        # Reserve one request BEFORE contacting ADSB.lol.
        # If the budget is unavailable or exhausted,
        # no HTTP request is sent.
        self.budget.reserve()


        response = self.session.get(

            url,

            timeout=15,

            allow_redirects=False
        )


        # Authentication or API access failure.
        if response.status_code in (401, 403):

            raise APIAuthorizationError(
                f"ADSB.lol access denied: "
                f"HTTP {response.status_code}"
            )


        # Handle provider rate limiting.
        if response.status_code == 429:

            retry_after = response.headers.get(
                "Retry-After"
            )

            retry_at = retry_deadline(

                retry_after,

                self.budget.clock()
            )


            # Preserve the cooldown across application restarts.
            self.budget.defer_until(retry_at)


            raise RequestDeferred(

                retry_at=retry_at,

                reason="provider_cooldown"
            )


        # Do not follow unexpected redirects.
        if 300 <= response.status_code < 400:

            raise RuntimeError(
                f"Unexpected ADSB.lol redirect: "
                f"HTTP {response.status_code}"
            )


        # Raise other HTTP errors.
        response.raise_for_status()


        data = response.json()


        # Validate response structure.
        if (

            not isinstance(data, dict)

            or not isinstance(data.get("ac"), list)

        ):

            raise ValueError(
                "Invalid aircraft data received."
            )


        return data


    def get_budget_status(self):

        """Read budget information without sending a request."""

        return self.budget.get_status()


    def close(self):

        self.session.close()


# Standalone test.
if __name__ == "__main__":

    client = ADSBClient()

    try:

        data = client.fetch_aircraft()

        aircraft = data["ac"]


        print("API request successful.")

        print(
            f"Total tracked objects: {len(aircraft)}"
        )


        print("\nAircraft detected:\n")


        for plane in aircraft:

            callsign = (
                plane.get("flight") or ""
            ).strip()

            callsign = callsign or "Unknown"


            altitude = plane.get(
                "alt_baro",
                "Unknown"
            )

            speed = plane.get(
                "gs",
                "Unknown"
            )


            print(
                f"{callsign:<12} | "
                f"Type: {plane.get('t', 'Unknown'):<8} | "
                f"Altitude: {str(altitude):<8} | "
                f"Speed: {speed}"
            )


        print("\nRequest budget:")

        status = client.get_budget_status()

        for name, window in status["windows"].items():

            print(
                f"{name:>4}: "
                f"{window['requests']} / "
                f"{window['limit']} requests"
            )


    finally:

        client.close()

import os
from pathlib import Path

import requests
from dotenv import load_dotenv


# Load configuration from the project root
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class ADSBClient:

    def __init__(self):

        self.api_key = os.getenv("ADSB_API_KEY")
        self.api_url = os.getenv("ADSB_API_URL")

        self.latitude = os.getenv("CENTER_LATITUDE")
        self.longitude = os.getenv("CENTER_LONGITUDE")
        self.radius_nm = os.getenv("RADIUS_NM")

        # Validate configuration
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

        self.session = requests.Session()

        self.session.headers.update({
            "x-api-key": self.api_key
        })

    def fetch_aircraft(self):

        # Construct geographic search endpoint
        url = (
            f"{self.api_url.rstrip('/')}/v2/point/"
            f"{self.latitude}/"
            f"{self.longitude}/"
            f"{self.radius_nm}"
        )

        response = self.session.get(
            url,
            timeout=15
        )

        # Handle rate limiting
        if response.status_code == 429:
            retry_after = response.headers.get(
                "Retry-After", "Unknown"
            )

            raise RuntimeError(
                f"API rate limit reached. "
                f"Retry-After: {retry_after}"
            )

        response.raise_for_status()

        data = response.json()

        # Validate response structure
        if not isinstance(data.get("ac"), list):
            raise ValueError(
                "Invalid aircraft data received."
            )

        return data

    def close(self):
        self.session.close()


# Standalone test
if __name__ == "__main__":

    client = ADSBClient()

    try:
        data = client.fetch_aircraft()
        aircraft = data["ac"]

        print("API request successful.")
        print(f"Total tracked objects: {len(aircraft)}")

        print("\nAircraft detected:\n")

        for plane in aircraft:

            callsign = (plane.get("flight") or "").strip()
            callsign = callsign or "Unknown"

            altitude = plane.get("alt_baro", "Unknown")
            speed = plane.get("gs", "Unknown")
            aircraft_type = plane.get("t", "Unknown")

            print(
                f"{callsign:<12} | "
                f"Type: {aircraft_type:<8} | "
                f"Altitude: {str(altitude):<8} | "
                f"Speed: {speed}"
            )

    finally:
        client.close()

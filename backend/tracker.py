import math
import os
import threading
import time
from datetime import datetime, timezone

from api_client import ADSBClient
from aircraft import process_aircraft


class FlightTracker:

    def __init__(self):

        self.client = ADSBClient()

        self.poll_interval = float(
            os.getenv("POLL_INTERVAL_SECONDS", "15")
        )

        # Prevent excessively frequent API requests.
        if not math.isfinite(self.poll_interval) or self.poll_interval < 15:

            raise ValueError(
                "Polling interval must be at least 15 seconds."
            )

        self.aircraft = []
        self.last_updated = None
        self.last_error = None

        # Protect the cached data from simultaneous
        # reads and writes across different threads.
        self.lock = threading.Lock()


    def update(self):

        try:

            # Retrieve raw aircraft data.
            data = self.client.fetch_aircraft()

            # Record the time when the data was received.
            fetched_at = datetime.now(
                timezone.utc
            ).isoformat()

            # Retain airborne aircraft only.
            aircraft = process_aircraft(
                data["ac"],
                include_ground=False
            )

            # Safely update the cached aircraft snapshot.
            with self.lock:

                self.aircraft = aircraft
                self.last_updated = fetched_at
                self.last_error = None

            return True


        except Exception as error:

            with self.lock:

                self.last_error = str(error)

            print(f"Update failed: {error}")

            # Preserve the previous successful snapshot.
            return False


    def get_snapshot(self):

        with self.lock:

            return {
                "last_updated": self.last_updated,
                "last_error": self.last_error,
                "aircraft_count": len(self.aircraft),
                "aircraft": self.aircraft
            }


    def close(self):

        self.client.close()


# Standalone polling test.
if __name__ == "__main__":

    tracker = FlightTracker()

    # Limit the development test to five requests.
    max_updates = 5

    try:

        for update_number in range(1, max_updates + 1):

            print(f"\n--- Update {update_number} ---")

            success = tracker.update()

            if not success:

                print("Stopping test after failed request.")
                break

            snapshot = tracker.get_snapshot()

            print(
                f"Last updated: "
                f"{snapshot['last_updated']}"
            )

            print(
                f"Airborne aircraft: "
                f"{snapshot['aircraft_count']}"
            )

            for plane in snapshot["aircraft"]:

                print(
                    f"{plane['callsign']:<12} | "
                    f"Altitude: "
                    f"{str(plane['altitude_ft']):<7} ft | "
                    f"Speed: "
                    f"{str(plane['ground_speed_kt']):<7} kt | "
                    f"Distance: "
                    f"{str(plane['distance_nm'])} NM"
                )

            if update_number < max_updates:

                time.sleep(tracker.poll_interval)


    except KeyboardInterrupt:

        print("\nTracker stopped by user.")


    finally:

        tracker.close()
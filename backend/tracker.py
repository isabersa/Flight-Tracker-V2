"""Aircraft tracking, caching and API failure management."""

import math
import os
import threading
import time

from datetime import datetime, timezone

import requests

from api_client import ADSBClient, APIAuthorizationError

from aircraft import process_aircraft

from request_budget import RequestDeferred


MAX_BACKOFF_SECONDS = 300


class FlightTracker:

    def __init__(self, client=None):

        self.poll_interval = float(
            os.getenv("POLL_INTERVAL_SECONDS", "15")
        )


        # Prevent excessively frequent API requests.
        if (

            not math.isfinite(self.poll_interval)

            or self.poll_interval < 15

        ):

            raise ValueError(
                "Polling interval must be at least 15 seconds."
            )


        # Allow an alternative client during automated tests.
        self.client = (
            client
            if client is not None
            else ADSBClient()
        )


        # Cached aircraft information.
        self.aircraft = []

        self.last_updated = None

        self.last_error = None


        # Failure and recovery information.
        self.failure_kind = None

        self.failure_reason = None

        self.retry_at = None

        self.retry_delay_seconds = None

        self.consecutive_failures = 0


        # Protect cached data from simultaneous reads and writes.
        self.lock = threading.Lock()


    def _record_failure(
        self,
        error,
        kind,
        reason=None,
        retry_at=None
    ):

        """Record an error while preserving aircraft data."""

        with self.lock:

            self.last_error = str(error)

            self.failure_kind = kind

            self.failure_reason = reason

            self.retry_at = retry_at

            self.retry_delay_seconds = None


            # Exponential backoff for recoverable failures.
            if kind == "retryable":

                self.consecutive_failures += 1

                exponent = min(
                    self.consecutive_failures - 1,
                    5
                )

                self.retry_delay_seconds = max(

                    self.poll_interval,

                    min(
                        MAX_BACKOFF_SECONDS,
                        self.poll_interval * (2 ** exponent)
                    )
                )


        print(
            f"Update failed [{kind}]: {error}"
        )

        return False


    def update(self):

        """Retrieve and cache a new aircraft snapshot."""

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


            # Safely commit the successful aircraft snapshot.
            with self.lock:

                self.aircraft = aircraft

                self.last_updated = fetched_at

                self.last_error = None


                # Reset failure state after a successful update.
                self.failure_kind = None

                self.failure_reason = None

                self.retry_at = None

                self.retry_delay_seconds = None

                self.consecutive_failures = 0


            return True


        # Local budget restriction or provider cooldown.
        except RequestDeferred as error:

            return self._record_failure(

                error,

                kind="deferred",

                reason=error.reason,

                retry_at=error.retry_at
            )


        # Authentication or permission failure.
        except APIAuthorizationError as error:

            return self._record_failure(

                error,

                kind="fatal",

                reason="authorization"
            )


        # Temporary network problems.
        except (
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError,
            requests.exceptions.ChunkedEncodingError,
            requests.exceptions.JSONDecodeError
        ) as error:

            return self._record_failure(

                error,

                kind="retryable",

                reason="network"
            )


        # Other HTTP response errors.
        except requests.exceptions.HTTPError as error:

            status_code = (

                error.response.status_code

                if error.response is not None

                else None
            )


            # Server-side errors and request timeouts
            # may resolve without user intervention.
            retryable = (

                status_code == 408

                or (
                    status_code is not None
                    and 500 <= status_code <= 599
                )
            )


            return self._record_failure(

                error,

                kind=(
                    "retryable"
                    if retryable
                    else "fatal"
                ),

                reason=f"http_{status_code}"
            )


        # Stop safely after unexpected application errors.
        except Exception as error:

            return self._record_failure(

                error,

                kind="fatal",

                reason="unexpected_error"
            )


    def get_snapshot(self):

        """Return cached aircraft and recovery information."""

        with self.lock:

            return {

                "last_updated": self.last_updated,

                "last_error": self.last_error,

                "aircraft_count": len(self.aircraft),

                "aircraft": self.aircraft,

                "failure_kind": self.failure_kind,

                "failure_reason": self.failure_reason,

                "retry_at": self.retry_at,

                "retry_delay_seconds": self.retry_delay_seconds,

                "consecutive_failures": self.consecutive_failures
            }


    def get_budget_status(self):

        """Return request usage without contacting ADSB.lol."""

        return self.client.get_budget_status()


    def close(self):

        self.client.close()


# Standalone polling test.
if __name__ == "__main__":

    tracker = FlightTracker()

    # Keep a small limit for standalone development tests.
    max_updates = 5

    try:

        for update_number in range(1, max_updates + 1):

            print(f"\n--- Update {update_number} ---")

            success = tracker.update()

            if not success:

                print("Stopping standalone test after failure.")

                print(
                    tracker.get_snapshot()["last_error"]
                )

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
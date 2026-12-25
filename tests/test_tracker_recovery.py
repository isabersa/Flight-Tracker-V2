"""Tests for aircraft cache and polling recovery."""

import sys

from pathlib import Path
from unittest.mock import Mock

import pytest
import requests


sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "backend")
)

from tracker import FlightTracker

from api_client import APIAuthorizationError

from request_budget import RequestDeferred


AIRCRAFT_DATA = {

    "ac": [
        {
            "hex": "abc123",
            "flight": "TEST01",
            "lat": 43.8,
            "lon": -79.5,
            "alt_baro": 5000,
            "gs": 250,
            "track": 90,
            "seen_pos": 1,
        }
    ]
}


@pytest.fixture
def setup_tracker(monkeypatch):

    monkeypatch.setenv(
        "POLL_INTERVAL_SECONDS",
        "15"
    )

    client = Mock()

    client.fetch_aircraft.return_value = AIRCRAFT_DATA

    tracker = FlightTracker(client=client)

    return tracker, client


def make_http_error(status_code):

    response = requests.Response()

    response.status_code = status_code

    return requests.HTTPError(

        f"HTTP {status_code}",

        response=response
    )


# Test 1: Successful aircraft update.
def test_successful_update(setup_tracker):

    tracker, client = setup_tracker

    assert tracker.update() is True

    snapshot = tracker.get_snapshot()

    assert snapshot["aircraft_count"] == 1

    assert snapshot["last_updated"] is not None

    assert snapshot["last_error"] is None

    assert snapshot["failure_kind"] is None


# Test 2: Cached data survives a network outage.
def test_cache_preserved_on_failure(setup_tracker):

    tracker, client = setup_tracker

    tracker.update()

    before = tracker.get_snapshot()

    client.fetch_aircraft.side_effect = requests.ConnectionError(
        "Simulated Wi-Fi outage"
    )

    assert tracker.update() is False

    after = tracker.get_snapshot()

    assert after["aircraft"] == before["aircraft"]

    assert after["last_updated"] == before["last_updated"]

    assert after["failure_kind"] == "retryable"

    assert after["failure_reason"] == "network"

    assert after["retry_delay_seconds"] == 15


# Test 3: Backoff increases up to the maximum delay.
def test_exponential_backoff(setup_tracker):

    tracker, client = setup_tracker

    client.fetch_aircraft.side_effect = requests.Timeout(
        "Simulated timeout"
    )

    expected_delays = [
        15,
        30,
        60,
        120,
        240,
        300,
        300
    ]

    for expected in expected_delays:

        assert tracker.update() is False

        snapshot = tracker.get_snapshot()

        assert snapshot["retry_delay_seconds"] == expected


    assert snapshot["consecutive_failures"] == 7


# Test 4: Successful updates reset failure state.
def test_recovery_resets_backoff(setup_tracker):

    tracker, client = setup_tracker

    client.fetch_aircraft.side_effect = requests.ConnectionError(
        "Simulated outage"
    )

    tracker.update()
    tracker.update()

    assert tracker.get_snapshot()["consecutive_failures"] == 2


    # Network connection recovers.
    client.fetch_aircraft.side_effect = None

    assert tracker.update() is True

    snapshot = tracker.get_snapshot()

    assert snapshot["consecutive_failures"] == 0

    assert snapshot["retry_delay_seconds"] is None

    assert snapshot["failure_kind"] is None

    assert snapshot["last_error"] is None


# Tests 5–6: Deferred requests retain their deadlines.
@pytest.mark.parametrize(
    "reason",
    ["local_budget_1h", "provider_cooldown"]
)
def test_request_deferred(
    setup_tracker,
    reason
):

    tracker, client = setup_tracker

    client.fetch_aircraft.side_effect = RequestDeferred(

        retry_at=1_000_120.0,

        reason=reason
    )

    assert tracker.update() is False

    snapshot = tracker.get_snapshot()

    assert snapshot["failure_kind"] == "deferred"

    assert snapshot["failure_reason"] == reason

    assert snapshot["retry_at"] == 1_000_120.0


# Test 7: Authorization errors are fatal.
def test_authorization_failure(setup_tracker):

    tracker, client = setup_tracker

    client.fetch_aircraft.side_effect = APIAuthorizationError(
        "Invalid credentials"
    )

    assert tracker.update() is False

    snapshot = tracker.get_snapshot()

    assert snapshot["failure_kind"] == "fatal"

    assert snapshot["failure_reason"] == "authorization"

    assert snapshot["retry_delay_seconds"] is None


# Tests 8–10: Temporary HTTP failures are retryable.
@pytest.mark.parametrize(
    "status_code",
    [408, 500, 503]
)
def test_retryable_http_failure(
    setup_tracker,
    status_code
):

    tracker, client = setup_tracker

    client.fetch_aircraft.side_effect = make_http_error(
        status_code
    )

    assert tracker.update() is False

    snapshot = tracker.get_snapshot()

    assert snapshot["failure_kind"] == "retryable"

    assert snapshot["failure_reason"] == f"http_{status_code}"

    assert snapshot["retry_delay_seconds"] == 15


# Test 11: Invalid HTTP requests are fatal.
def test_fatal_http_failure(setup_tracker):

    tracker, client = setup_tracker

    client.fetch_aircraft.side_effect = make_http_error(400)

    assert tracker.update() is False

    snapshot = tracker.get_snapshot()

    assert snapshot["failure_kind"] == "fatal"

    assert snapshot["failure_reason"] == "http_400"


# Test 12: Unexpected application failures are fatal.
def test_unexpected_failure(setup_tracker):

    tracker, client = setup_tracker

    client.fetch_aircraft.side_effect = ValueError(
        "Invalid response"
    )

    assert tracker.update() is False

    snapshot = tracker.get_snapshot()

    assert snapshot["failure_kind"] == "fatal"

    assert snapshot["failure_reason"] == "unexpected_error"


# Test 13: Reading budget does not fetch aircraft.
def test_budget_status_without_request(setup_tracker):

    tracker, client = setup_tracker

    client.get_budget_status.return_value = {
        "allowed": True
    }

    assert tracker.get_budget_status() == {
        "allowed": True
    }

    client.fetch_aircraft.assert_not_called()



# Tests 14–15: Recover from incomplete or invalid API responses.
@pytest.mark.parametrize(
    "error",
    [
        requests.exceptions.ChunkedEncodingError(
            "Incomplete HTTP response"
        ),

        requests.exceptions.JSONDecodeError(
            "Invalid JSON response",
            "{",
            1
        )
    ]
)
def test_corrupted_response_recovery(
    setup_tracker,
    error
):

    tracker, client = setup_tracker

    # Establish a valid cached aircraft snapshot.
    assert tracker.update() is True

    before = tracker.get_snapshot()


    # Simulate a corrupted API response.
    client.fetch_aircraft.side_effect = error

    assert tracker.update() is False

    after = tracker.get_snapshot()

    assert after["aircraft"] == before["aircraft"]

    assert after["last_updated"] == before["last_updated"]

    assert after["failure_kind"] == "retryable"

    assert after["failure_reason"] == "network"

    assert after["retry_delay_seconds"] == 15

    assert after["consecutive_failures"] == 1


    # Simulate recovery on the next request.
    client.fetch_aircraft.side_effect = None

    assert tracker.update() is True

    recovered = tracker.get_snapshot()

    assert recovered["aircraft_count"] == 1

    assert recovered["last_error"] is None

    assert recovered["failure_kind"] is None

    assert recovered["consecutive_failures"] == 0

    assert recovered["retry_delay_seconds"] is None
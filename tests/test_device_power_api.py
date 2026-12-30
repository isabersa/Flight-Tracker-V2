"""Security tests for the device power API."""

import sys

from contextlib import contextmanager
from pathlib import Path
from unittest.mock import Mock

import pytest

from fastapi.testclient import TestClient


sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "backend")
)

import main
import device_power


BASE_URL = "http://127.0.0.1:8000"

CONFIRMED_HEADERS = {
    "origin": BASE_URL,
    "x-flight-tracker-power": "confirm",
    "sec-fetch-site": "same-origin",
}


@pytest.fixture
def client_factory(monkeypatch):

    tracker = Mock()

    tracker.poll_interval = 15

    monkeypatch.setattr(
        main,
        "FlightTracker",
        lambda: tracker
    )

    monkeypatch.setenv("MOCK_MODE", "true")

    monkeypatch.setenv("MAX_UPDATES", "5")

    monkeypatch.setenv(
        "SESSION_DURATION_MINUTES",
        "180"
    )

    # Never execute a real Linux command.
    runner = Mock(
        side_effect=AssertionError(
            "Unexpected system power command."
        )
    )

    monkeypatch.setattr(
        device_power.subprocess,
        "run",
        runner
    )

    @contextmanager
    def create(
        mode="simulate",
        host="127.0.0.1"
    ):

        monkeypatch.setenv(
            "DEVICE_POWER_MODE",
            mode
        )

        with TestClient(
            main.app,
            base_url=BASE_URL,
            client=(host, 50000)
        ) as client:

            yield client

        runner.assert_not_called()

        tracker.update.assert_not_called()

    return create


# Test 1: Disabled power controls are reported.
def test_disabled_status(client_factory):

    with client_factory(
        mode="disabled"
    ) as client:

        response = client.get("/api/device/power")

        assert response.status_code == 200

        assert response.json() == {
            "enabled": False,
            "mode": "disabled"
        }


# Test 2: Disabled power actions are rejected.
def test_disabled_action(client_factory):

    with client_factory(
        mode="disabled"
    ) as client:

        response = client.post(
            "/api/device/power/shutdown",
            headers=CONFIRMED_HEADERS
        )

        assert response.status_code == 403


# Tests 3-4: Valid simulated actions succeed.
@pytest.mark.parametrize(
    "action",
    ["shutdown", "restart"]
)
def test_simulated_action(client_factory, action):

    with client_factory() as client:

        response = client.post(
            f"/api/device/power/{action}",
            headers=CONFIRMED_HEADERS
        )

        assert response.status_code == 200

        assert response.json()["status"] == "simulated"

        assert response.json()["action"] == action


# Tests 5-9: Unauthorized headers are rejected.
@pytest.mark.parametrize(
    "changes",
    [
        {"x-flight-tracker-power": None},
        {"origin": None},
        {"origin": "https://example.com"},
        {"host": "example.com"},
        {"sec-fetch-site": "cross-site"}
    ]
)
def test_unauthorized_headers(
    client_factory,
    changes
):

    headers = CONFIRMED_HEADERS.copy()

    for name, value in changes.items():

        if value is None:

            headers.pop(name, None)

        else:

            headers[name] = value

    with client_factory() as client:

        response = client.post(
            "/api/device/power/shutdown",
            headers=headers
        )

        assert response.status_code == 403


# Test 10: Remote connections cannot request power actions.
def test_remote_client(client_factory):

    with client_factory(
        host="192.0.2.10"
    ) as client:

        response = client.post(
            "/api/device/power/shutdown",
            headers=CONFIRMED_HEADERS
        )

        assert response.status_code == 403


# Test 11: Unsupported actions are rejected.
def test_invalid_action(client_factory):

    with client_factory() as client:

        response = client.post(
            "/api/device/power/invalid",
            headers=CONFIRMED_HEADERS
        )

        assert response.status_code == 400


# Test 12: GET requests cannot shut down the device.
def test_get_cannot_shutdown(client_factory):

    with client_factory() as client:

        response = client.get(
            "/api/device/power/shutdown"
        )

        assert response.status_code == 405
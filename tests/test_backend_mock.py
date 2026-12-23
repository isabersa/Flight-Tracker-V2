import sys
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient


# Allow imports from the backend directory.
BACKEND_DIR = (
    Path(__file__).resolve().parent.parent / "backend"
)

sys.path.insert(0, str(BACKEND_DIR))

from main import app
from api_client import ADSBClient


def configure_mock(monkeypatch):

    # Use fake credentials and test coordinates.
    monkeypatch.setenv("MOCK_MODE", "true")
    monkeypatch.setenv("ADSB_API_KEY", "test-key")
    monkeypatch.setenv("ADSB_API_URL", "https://api.adsb.lol")
    monkeypatch.setenv("CARTO_API_KEY", "test-carto-key")

    monkeypatch.setenv("CENTER_LATITUDE", "43.8")
    monkeypatch.setenv("CENTER_LONGITUDE", "-79.5")
    monkeypatch.setenv("RADIUS_NM", "25")

    monkeypatch.setenv("POLL_INTERVAL_SECONDS", "15")
    monkeypatch.setenv("MAX_UPDATES", "5")


# Test 1: Mock mode disables external aircraft requests.
def test_mock_mode_disables_polling(monkeypatch):

    configure_mock(monkeypatch)

    with patch.object(
        ADSBClient,
        "fetch_aircraft",
        side_effect=AssertionError(
            "Mock mode must not request live aircraft."
        )
    ) as fetch:

        with TestClient(app) as client:

            response = client.get("/api/status")

            assert response.status_code == 200

            data = response.json()

            assert data["status"] == "mock"
            assert data["polling_active"] is False
            assert data["aircraft_count"] == 0
            assert data["last_error"] is None

        fetch.assert_not_called()


# Test 2: Mock configuration and cached aircraft endpoint.
def test_mock_configuration(monkeypatch):

    configure_mock(monkeypatch)

    with patch.object(
        ADSBClient,
        "fetch_aircraft",
        side_effect=AssertionError(
            "Unexpected external API request."
        )
    ) as fetch:

        with TestClient(app) as client:

            response = client.get("/api/config")

            assert response.status_code == 200

            config = response.json()

            assert config["mock_mode"] is True
            assert config["poll_interval_seconds"] == 15
            assert config["radius_nm"] == 25

            # The private ADSB key must not reach the frontend.
            assert "adsb_api_key" not in config
            assert "test-key" not in response.text

            response = client.get("/api/aircraft")

            assert response.status_code == 200

            data = response.json()

            assert data["aircraft"] == []
            assert data["aircraft_count"] == 0
            assert data["last_updated"] is None

        fetch.assert_not_called()
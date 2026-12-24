"""Tests for YYZ route identification and aircraft integration."""

import sys
from pathlib import Path

import pytest

sys.path.insert(
    0,
    str(Path(__file__).resolve().parent.parent / "backend")
)

import routes
from aircraft import normalize_aircraft


@pytest.fixture
def route_database(monkeypatch):

    database = {
        "hub": "CYYZ",

        "airports": {

            "CYYZ": {
                "code": "YYZ",
                "city": "Toronto",
                "latitude": 43.6777,
                "longitude": -79.6248
            },

            "MMPR": {
                "code": "PVR",
                "city": "Puerto Vallarta",
                "latitude": 20.6801,
                "longitude": -105.2542
            },

            "CYVR": {
                "code": "YVR",
                "city": "Vancouver",
                "latitude": 49.1947,
                "longitude": -123.1792
            }
        },

        "routes": {

            "FLE2623": ["MMPR", "CYYZ"],

            "ACA123": ["CYYZ", "CYVR"],

            "TEST123": ["MMPR", "CYVR"]

        }
    }

    monkeypatch.setattr(
        routes,
        "load_route_database",
        lambda: database
    )

    return database


@pytest.fixture
def aircraft():

    return {

        "callsign": "FLE2623",

        "latitude": 43.60,
        "longitude": -79.54,

        "ground_speed_kt": 180,

        "track_deg": 320,

        "position_age_s": 1,

        "on_ground": False,

        "is_stale": False
    }


# Verify the generated database exists and loads.
def test_generated_database():

    database = routes.load_route_database()

    assert database["hub"] == "CYYZ"

    assert len(database["routes"]) > 0

    assert "CYYZ" in database["airports"]


# Verify an aircraft arriving at YYZ.
def test_yyz_arrival(route_database, aircraft):

    result = routes.lookup_route(aircraft)

    assert result is not None

    assert result["origin"]["code"] == "PVR"

    assert result["destination"]["code"] == "YYZ"

    assert result["direction"] == "arrival"

    assert result["estimated"] is True


# Verify an aircraft departing from YYZ.
def test_yyz_departure(route_database, aircraft):

    aircraft["callsign"] = "ACA123"

    aircraft["track_deg"] = 140

    result = routes.lookup_route(aircraft)

    assert result is not None

    assert result["origin"]["code"] == "YYZ"

    assert result["destination"]["code"] == "YVR"

    assert result["direction"] == "departure"

    assert result["estimated"] is True


# Reject an arrival moving away from YYZ.
def test_wrong_arrival_direction(route_database, aircraft):

    aircraft["track_deg"] = 140

    assert routes.lookup_route(aircraft) is None


# Reject a departure moving toward YYZ.
def test_wrong_departure_direction(route_database, aircraft):

    aircraft["callsign"] = "ACA123"

    aircraft["track_deg"] = 320

    assert routes.lookup_route(aircraft) is None


# Reject routes that do not involve YYZ.
def test_non_yyz_route(route_database, aircraft):

    aircraft["callsign"] = "TEST123"

    assert routes.lookup_route(aircraft) is None


# Reject unknown callsigns.
def test_unknown_callsign(route_database, aircraft):

    aircraft["callsign"] = "UNKNOWN"

    assert routes.lookup_route(aircraft) is None


# Callsign matching should ignore spacing and letter case.
def test_callsign_normalization(route_database, aircraft):

    aircraft["callsign"] = " fle2623 "

    assert routes.lookup_route(aircraft) is not None


# Reject aircraft on the ground.
def test_ground_aircraft(route_database, aircraft):

    aircraft["on_ground"] = True

    assert routes.lookup_route(aircraft) is None


# Reject aircraft whose position is stale.
def test_stale_aircraft(route_database, aircraft):

    aircraft["is_stale"] = True

    assert routes.lookup_route(aircraft) is None


# Reject old position measurements.
def test_old_position(route_database, aircraft):

    aircraft["position_age_s"] = 45

    assert routes.lookup_route(aircraft) is None


# Reject aircraft travelling too slowly.
def test_low_ground_speed(route_database, aircraft):

    aircraft["ground_speed_kt"] = 30

    assert routes.lookup_route(aircraft) is None


# Reject aircraft too far from Pearson.
def test_aircraft_too_far_away(route_database, aircraft):

    aircraft["latitude"] = 46.0

    assert routes.lookup_route(aircraft) is None


# Reject aircraft too close to Pearson for reliable
# direction-based route validation.
def test_aircraft_too_close(route_database, aircraft):

    aircraft["latitude"] = 43.6777
    aircraft["longitude"] = -79.6248

    assert routes.lookup_route(aircraft) is None


# Reject incomplete aircraft data.
@pytest.mark.parametrize(
    "field",
    [
        "latitude",
        "longitude",
        "track_deg",
        "ground_speed_kt",
        "position_age_s"
    ]
)
def test_missing_data(route_database, aircraft, field):

    aircraft[field] = None

    assert routes.lookup_route(aircraft) is None


# Reject invalid numerical data.
@pytest.mark.parametrize(
    "field,value",
    [
        ("latitude", 100),
        ("longitude", -200),
        ("track_deg", -10),
        ("track_deg", 400),
        ("ground_speed_kt", -100),
        ("position_age_s", -1),
        ("track_deg", float("nan")),
        ("ground_speed_kt", float("inf"))
    ]
)
def test_invalid_data(
    route_database,
    aircraft,
    field,
    value
):

    aircraft[field] = value

    assert routes.lookup_route(aircraft) is None


# Verify route information is included in normalized data.
def test_aircraft_integration(route_database):

    raw = {

        "hex": "abc123",

        "flight": "FLE2623",

        "t": "B738",

        "lat": 43.60,
        "lon": -79.54,

        "alt_baro": 5000,

        "gs": 180,

        "track": 320,

        "seen_pos": 1
    }

    plane = normalize_aircraft(raw)

    assert plane is not None

    assert plane["route"] is not None

    assert plane["route"]["origin"]["code"] == "PVR"

    assert plane["route"]["destination"]["code"] == "YYZ"


# Never identify a route using a fallback registration.
def test_registration_not_used_for_route(route_database):

    raw = {

        "hex": "abc123",

        "r": "FLE2623",

        "lat": 43.60,
        "lon": -79.54,

        "alt_baro": 5000,

        "gs": 180,

        "track": 320,

        "seen_pos": 1
    }

    plane = normalize_aircraft(raw)

    assert plane["route"] is None


# Aircraft without a known route should remain trackable.
def test_unknown_route_integration(route_database):

    raw = {

        "hex": "abc123",

        "flight": "UNKNOWN",

        "lat": 43.60,
        "lon": -79.54,

        "alt_baro": 5000,

        "gs": 180,

        "track": 320,

        "seen_pos": 1
    }

    plane = normalize_aircraft(raw)

    assert plane is not None

    assert plane["route"] is None
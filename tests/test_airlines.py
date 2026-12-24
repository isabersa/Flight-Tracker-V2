
"""Tests for offline airline identification and logo discovery."""

import json
import sys

from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT / "backend"))

import airlines
from aircraft import normalize_aircraft


# ---------------------------------------------------------
# Database validation
# ---------------------------------------------------------

def test_database_loaded():

    assert len(airlines.AIRLINES) >= 1000


def test_database_codes_are_valid():

    for code in airlines.AIRLINES:

        assert len(code) == 3
        assert code.isascii()
        assert code.isalpha()
        assert code.isupper()


def test_database_names_are_valid():

    for name in airlines.AIRLINES.values():

        assert isinstance(name, str)
        assert name.strip()


@pytest.mark.parametrize(
    "code, expected",
    [
        ("ACA", "Air Canada"),
        ("ROU", "Air Canada Rouge"),
        ("JZA", "Jazz Aviation"),
        ("POE", "Porter Airlines"),
        ("WJA", "WestJet"),
        ("UAL", "United Airlines"),
        ("DLH", "Lufthansa"),
        ("ETD", "Etihad Airways"),
    ]
)
def test_preferred_operator_names(code, expected):

    assert airlines.AIRLINES[code] == expected


def test_missing_database(tmp_path):

    with pytest.raises(RuntimeError):

        airlines.load_airlines(
            tmp_path / "missing.json"
        )


@pytest.mark.parametrize(
    "database",
    [
        {},
        [],
        {"airlines": {}},
        {"airlines": {"AB": ["Test", "vrs"]}},
        {"airlines": {"ABC": ["", "vrs"]}},
        {"airlines": {"ABC": ["Test", "invalid"]}},
        {"airlines": {"ABC": "Test"}},
    ]
)
def test_invalid_database(tmp_path, database):

    path = tmp_path / "airlines.json"

    path.write_text(
        json.dumps(database),
        encoding="utf-8"
    )

    with pytest.raises(RuntimeError):

        airlines.load_airlines(path)


# ---------------------------------------------------------
# Callsign identification
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "callsign, expected_code, expected_name",
    [
        ("ACA769", "ACA", "Air Canada"),
        ("ROU2065", "ROU", "Air Canada Rouge"),
        ("POE2947", "POE", "Porter Airlines"),
        ("JZA238", "JZA", "Jazz Aviation"),
        ("WJA123", "WJA", "WestJet"),
        ("UAL456", "UAL", "United Airlines"),
        ("ETD141", "ETD", "Etihad Airways"),
        (" aca769 ", "ACA", "Air Canada"),
        ("ACA123A", "ACA", "Air Canada"),
        ("ACA1", "ACA", "Air Canada"),
    ]
)
def test_known_callsigns(
    callsign,
    expected_code,
    expected_name
):

    assert airlines.identify_airline(callsign) == (
        expected_code,
        expected_name
    )


@pytest.mark.parametrize(
    "callsign",
    [
        None,
        "",
        "   ",
        "C-FABC",
        "N123AB",
        "C172",
        "ACA",
        "AC769",
        "ACAABC",
        "ACA-769",
        "ACA123456",
        "ACA 769",
        123,
    ]
)
def test_invalid_callsigns(callsign):

    assert airlines.identify_airline(callsign) == (
        None,
        None
    )


def test_unknown_operator(monkeypatch):

    monkeypatch.setattr(
        airlines,
        "AIRLINES",
        {"ACA": "Air Canada"}
    )

    assert airlines.identify_airline("ZZZ123") == (
        None,
        None
    )


# ---------------------------------------------------------
# Local logo discovery
# ---------------------------------------------------------

@pytest.fixture
def logo_directory(tmp_path, monkeypatch):

    monkeypatch.setattr(
        airlines,
        "LOGO_DIR",
        tmp_path
    )

    airlines.find_logo.cache_clear()

    yield tmp_path

    airlines.find_logo.cache_clear()


@pytest.mark.parametrize(
    "extension",
    [
        ".svg",
        ".png",
        ".webp",
        ".jpg",
        ".jpeg",
    ]
)
def test_supported_logo_formats(
    logo_directory,
    extension
):

    filename = f"ACA{extension}"

    (logo_directory / filename).touch()

    assert airlines.find_logo("ACA") == (
        f"/static/assets/airlines/{filename}"
    )


def test_logo_format_priority(logo_directory):

    (logo_directory / "ACA.png").touch()
    (logo_directory / "ACA.svg").touch()
    (logo_directory / "ACA.jpg").touch()

    assert airlines.find_logo("ACA") == (
        "/static/assets/airlines/ACA.svg"
    )


def test_missing_logo(logo_directory):

    assert airlines.find_logo("ACA") is None


def test_unsupported_logo_format(logo_directory):

    (logo_directory / "ACA.gif").touch()

    assert airlines.find_logo("ACA") is None


@pytest.mark.parametrize(
    "code",
    [
        None,
        "",
        "AC",
        "ACAA",
        "../ACA",
        "aca",
        123,
    ]
)
def test_invalid_logo_codes(logo_directory, code):

    assert airlines.find_logo(code) is None


def test_logo_cache(logo_directory):

    assert airlines.find_logo("ACA") is None

    (logo_directory / "ACA.png").touch()

    # Cached result remains unchanged.
    assert airlines.find_logo("ACA") is None

    airlines.find_logo.cache_clear()

    assert airlines.find_logo("ACA") == (
        "/static/assets/airlines/ACA.png"
    )


# ---------------------------------------------------------
# Combined airline information
# ---------------------------------------------------------

def test_airline_details_with_logo(logo_directory):

    (logo_directory / "ACA.png").touch()

    assert airlines.airline_details("ACA769") == {

        "airline_icao": "ACA",
        "airline_name": "Air Canada",
        "airline_logo": "/static/assets/airlines/ACA.png",
    }


def test_airline_details_without_logo(logo_directory):

    assert airlines.airline_details("ETD141") == {

        "airline_icao": "ETD",
        "airline_name": "Etihad Airways",
        "airline_logo": None,
    }


def test_private_aircraft_details():

    assert airlines.airline_details("C-FABC") == {

        "airline_icao": None,
        "airline_name": None,
        "airline_logo": None,
    }


# ---------------------------------------------------------
# Backend normalization integration
# ---------------------------------------------------------

@pytest.fixture
def raw_aircraft():

    return {

        "hex": "abc123",
        "flight": "POE2947",
        "lat": 43.8,
        "lon": -79.5,
        "t": "DH8D",
        "alt_baro": 5000,
    }


def test_normalized_airline_with_logo(
    raw_aircraft,
    logo_directory
):

    (logo_directory / "POE.png").touch()

    plane = normalize_aircraft(raw_aircraft)

    assert plane["airline_icao"] == "POE"
    assert plane["airline_name"] == "Porter Airlines"

    assert plane["airline_logo"] == (
        "/static/assets/airlines/POE.png"
    )

    # Existing aircraft information must remain intact.
    assert plane["icao"] == "abc123"
    assert plane["callsign"] == "POE2947"
    assert plane["aircraft_type"] == "DH8D"
    assert plane["altitude_ft"] == 5000


def test_normalized_airline_without_logo(
    raw_aircraft,
    logo_directory
):

    raw_aircraft["flight"] = "ETD141"

    plane = normalize_aircraft(raw_aircraft)

    assert plane["airline_icao"] == "ETD"
    assert plane["airline_name"] == "Etihad Airways"
    assert plane["airline_logo"] is None


def test_registration_not_used_for_airline_lookup(
    raw_aircraft
):

    raw_aircraft.pop("flight")
    raw_aircraft["r"] = "ACA769"

    plane = normalize_aircraft(raw_aircraft)

    assert plane["callsign"] == "ACA769"

    assert plane["airline_icao"] is None
    assert plane["airline_name"] is None
    assert plane["airline_logo"] is None


def test_hex_not_used_for_airline_lookup(
    raw_aircraft
):

    raw_aircraft.pop("flight")
    raw_aircraft["hex"] = "aca769"

    plane = normalize_aircraft(raw_aircraft)

    assert plane["callsign"] == "ACA769"

    assert plane["airline_icao"] is None
    assert plane["airline_name"] is None
    assert plane["airline_logo"] is None


def test_normalized_private_aircraft(raw_aircraft):

    raw_aircraft["flight"] = "C-FABC"

    plane = normalize_aircraft(raw_aircraft)

    assert plane["airline_icao"] is None
    assert plane["airline_name"] is None
    assert plane["airline_logo"] is None

import json
import re
import sys
from pathlib import Path

import pytest


# Allow imports from the backend and scripts directories.
ROOT = Path(__file__).resolve().parent.parent

sys.path[:0] = [
    str(ROOT / "backend"),
    str(ROOT / "scripts")
]


from aircraft import normalize_aircraft
from aircraft_types import identify, load_types
from build_aircraft_types import choose


# Test known aircraft types.
@pytest.mark.parametrize("code, name", [

    ("B738", "Boeing 737-800"),

    ("DH8D", "De Havilland Canada Dash 8-400 (Q400)"),

    ("C172", "Cessna 172 Skyhawk"),

    ("GLF6", "Gulfstream G650"),

    ("EC35", "Airbus Helicopters H135"),

    ("C17", "Boeing C-17 Globemaster III"),

    (" dh8d ", "De Havilland Canada Dash 8-400 (Q400)"),

])
def test_known(code, name):

    assert identify(code)[1] == name


# Test unknown, missing and malformed aircraft type codes.
@pytest.mark.parametrize("code", [

    None,

    "",

    "   ",

    "ZZZZ",

    "TOOLONG",

    "B-7",

    738,

])
def test_unknown(code):

    assert identify(code) == (None, None)


# Test missing and corrupted database files.
@pytest.mark.parametrize("content", [

    None,

    "not json",

    "{}",

    '{"types": {}}',

    '{"types": []}',

    '{"types": {"TOOLONG": ["Boeing", "737", "vrs"]}}',

    '{"types": {"B738": ["Boeing", "", "vrs"]}}',

    '{"types": {"B738": ["Boeing"]}}',

])
def test_bad_database_fails_loudly(tmp_path, content):

    path = tmp_path / "types.json"

    if content is not None:

        path.write_text(
            content,
            encoding="utf-8"
        )

    with pytest.raises(RuntimeError):

        load_types(path)


# Test deterministic resolution of duplicate aircraft records.
def test_duplicates_choose_the_same_name_in_any_order():

    rows = [

        ("Boeing", "BBJ2"),

        ("Boeing", "737-800"),

        ("Other", "X")

    ]

    assert (
        choose(rows)
        == choose(rows[::-1])
        == ("Boeing", "737-800")
    )


# Test integration with aircraft normalization.
def test_normalization_keeps_code_and_adds_name():

    plane = normalize_aircraft({

        "hex": "abc123",

        "lat": 43.8,

        "lon": -79.5,

        "t": "DH8D",

        "alt_baro": 5000

    })

    assert plane["aircraft_type"] == "DH8D"

    assert (
        plane["aircraft_manufacturer"]
        == "De Havilland Canada"
    )

    assert (
        plane["aircraft_model"]
        == "De Havilland Canada Dash 8-400 (Q400)"
    )


# Unknown aircraft types should retain the original code.
def test_normalization_preserves_unknown_type():

    plane = normalize_aircraft({

        "hex": "abc123",

        "lat": 43.8,

        "lon": -79.5,

        "t": "ZZZZ",

        "alt_baro": 5000

    })

    assert plane["aircraft_type"] == "ZZZZ"

    assert plane["aircraft_manufacturer"] is None

    assert plane["aircraft_model"] is None


# Verify the JavaScript mock names match our Python database.
def test_mock_names_match_database():

    source = (
        ROOT / "frontend" / "mock.js"
    ).read_text(encoding="utf-8")

    block = re.search(

        r"const MOCK_TYPES = (\{.*?\});",

        source,

        re.S

    )

    assert block is not None

    mock_types = json.loads(block.group(1))

    for code, names in mock_types.items():

        assert list(identify(code)) == names
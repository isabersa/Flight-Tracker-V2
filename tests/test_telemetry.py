"""Tests for additional aircraft telemetry."""

import sys
from pathlib import Path

import pytest


sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "backend")
)

from aircraft import normalize_aircraft


@pytest.mark.parametrize("mach", [0.30, 0.59, 0.84, None])
def test_mach_value_preserved(mach):

    raw = {
        "hex": "abc123",
        "flight": "ACA123",
        "lat": 43.8,
        "lon": -79.5,
        "alt_baro": 5000,
        "mach": mach,
    }

    plane = normalize_aircraft(raw)

    assert plane is not None
    assert plane["mach"] == mach


def test_missing_mach_value():

    raw = {
        "hex": "abc123",
        "lat": 43.8,
        "lon": -79.5,
        "alt_baro": 5000,
    }

    plane = normalize_aircraft(raw)

    assert plane is not None
    assert plane["mach"] is None
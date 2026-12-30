"""Tests for restricted device power controls."""

import sys
import subprocess

from pathlib import Path
from unittest.mock import Mock

import pytest


sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "backend")
)

import device_power

from device_power import DevicePower, PowerControlError


@pytest.fixture
def mock_run(monkeypatch):

    runner = Mock()

    monkeypatch.setattr(
        device_power.subprocess,
        "run",
        runner
    )

    return runner


# Test 1: Power controls are disabled by default.
def test_disabled_by_default(monkeypatch, mock_run):

    monkeypatch.delenv(
        "DEVICE_POWER_MODE",
        raising=False
    )

    power = DevicePower()

    assert power.mode == "disabled"

    with pytest.raises(PowerControlError):

        power.request("shutdown")

    mock_run.assert_not_called()


# Test 2: Invalid configuration fails safely.
def test_invalid_configuration(monkeypatch, mock_run):

    monkeypatch.setenv(
        "DEVICE_POWER_MODE",
        "invalid"
    )

    power = DevicePower()

    assert power.mode == "disabled"

    with pytest.raises(PowerControlError):

        power.request("restart")

    mock_run.assert_not_called()


# Tests 3-4: Simulation never executes Linux commands.
@pytest.mark.parametrize(
    "action",
    ["shutdown", "restart"]
)
def test_simulation(monkeypatch, mock_run, action):

    monkeypatch.setenv(
        "DEVICE_POWER_MODE",
        "simulate"
    )

    power = DevicePower()

    result = power.request(action)

    assert result["status"] == "simulated"

    assert result["action"] == action

    mock_run.assert_not_called()


# Test 5: Reject unsupported actions.
def test_invalid_action(monkeypatch, mock_run):

    monkeypatch.setenv(
        "DEVICE_POWER_MODE",
        "system"
    )

    power = DevicePower()

    with pytest.raises(ValueError):

        power.request("invalid")

    mock_run.assert_not_called()


# Tests 6-7: Valid power actions use the correct
# Linux power-management method.
@pytest.mark.parametrize(
    "action, operation",
    [
        ("shutdown", "poweroff"),
        ("restart", "reboot")
    ]
)
def test_system_action(
    monkeypatch,
    mock_run,
    action,
    operation
):

    monkeypatch.setenv(
        "DEVICE_POWER_MODE",
        "system"
    )

    monkeypatch.setattr(
        device_power.time,
        "time_ns",
        lambda: 1_000_000_000
    )

    power = DevicePower()

    result = power.request(action)

    command = mock_run.call_args.args[0]

    assert command[0] == "/usr/bin/busctl"

    assert "ScheduleShutdown" in command

    assert command[-2] == operation

    assert command[-1] == "6000000"

    assert result["status"] == "scheduled"

    assert result["delay_seconds"] == 5

    assert power.pending is True

    mock_run.assert_called_once()


# Test 8: Duplicate power requests are prevented.
def test_duplicate_request(monkeypatch, mock_run):

    monkeypatch.setenv(
        "DEVICE_POWER_MODE",
        "system"
    )

    power = DevicePower()

    power.request("shutdown")

    with pytest.raises(PowerControlError):

        power.request("restart")

    mock_run.assert_called_once()


# Test 9: Failed requests are handled safely.
def test_failed_request(monkeypatch, mock_run):

    monkeypatch.setenv(
        "DEVICE_POWER_MODE",
        "system"
    )

    mock_run.side_effect = subprocess.CalledProcessError(
        1,
        "busctl"
    )

    power = DevicePower()

    with pytest.raises(PowerControlError):

        power.request("shutdown")

    assert power.pending is False


# Test 10: An uncertain timeout cannot cause
# duplicate shutdown requests.
def test_timeout(monkeypatch, mock_run):

    monkeypatch.setenv(
        "DEVICE_POWER_MODE",
        "system"
    )

    mock_run.side_effect = subprocess.TimeoutExpired(
        "busctl",
        4
    )

    power = DevicePower()

    with pytest.raises(PowerControlError):

        power.request("shutdown")

    assert power.pending is True

    with pytest.raises(PowerControlError):

        power.request("shutdown")

    mock_run.assert_called_once()
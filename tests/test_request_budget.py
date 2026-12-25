"""Tests for persistent ADSB.lol request budget protection."""

import sys

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest


sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "backend")
)

from request_budget import (
    DEFAULT_WINDOWS,
    RequestBudget,
    RequestDeferred,
)


class FakeClock:

    """Control time without waiting in real life."""

    def __init__(self):

        self.now = 1_000_000.0

    def __call__(self):

        return self.now

    def advance(self, seconds):

        self.now += seconds


# Test 1: Verify the configured production limits.
def test_default_limits(tmp_path):

    budget = RequestBudget(
        db_path=tmp_path / "budget.sqlite3"
    )

    status = budget.get_status()

    assert status["allowed"] is True

    assert status["windows"]["30s"]["limit"] == 18

    assert status["windows"]["1m"]["limit"] == 100

    assert status["windows"]["1h"]["limit"] == 270

    assert status["windows"]["24h"]["limit"] == 900


# Test 2: Reserving requests updates every counter.
def test_request_count(tmp_path):

    budget = RequestBudget(
        db_path=tmp_path / "budget.sqlite3"
    )

    budget.reserve()
    budget.reserve()

    status = budget.get_status()

    for window in status["windows"].values():

        assert window["requests"] == 2

        assert window["remaining"] == window["limit"] - 2


# Tests 3–6: Verify each rolling time window.
@pytest.mark.parametrize(
    "name,duration,limit",
    DEFAULT_WINDOWS
)
def test_rolling_window(
    tmp_path,
    name,
    duration,
    limit
):

    clock = FakeClock()

    # Use a smaller request limit for faster tests,
    # while preserving the actual window duration.
    budget = RequestBudget(

        db_path=tmp_path / "budget.sqlite3",

        windows=((name, duration, 3),),

        clock=clock
    )

    for _ in range(3):

        budget.reserve()

    with pytest.raises(RequestDeferred) as error:

        budget.reserve()

    assert error.value.reason == f"local_budget_{name}"

    assert error.value.retry_at == clock() + duration

    # Rejected requests must not increase usage.
    assert budget.get_status()["windows"][name]["requests"] == 3

    # The request must still be blocked before expiration.
    clock.advance(duration - 1)

    with pytest.raises(RequestDeferred):

        budget.reserve()

    # The original requests now expire.
    clock.advance(1)

    budget.reserve()

    assert budget.get_status()["windows"][name]["requests"] == 1


# Test 7: Multiple simultaneous window restrictions.
def test_multiple_windows(tmp_path):

    clock = FakeClock()

    budget = RequestBudget(

        db_path=tmp_path / "budget.sqlite3",

        windows=(
            ("30s", 30, 2),
            ("1m", 60, 2),
        ),

        clock=clock
    )

    budget.reserve()
    budget.reserve()

    with pytest.raises(RequestDeferred) as error:

        budget.reserve()

    assert error.value.retry_at == clock() + 60

    clock.advance(30)

    # The shorter window has expired,
    # but the longer window still applies.
    with pytest.raises(RequestDeferred):

        budget.reserve()

    clock.advance(30)

    budget.reserve()


# Test 8: Request history survives a restart.
def test_request_history_survives_restart(tmp_path):

    clock = FakeClock()

    database = tmp_path / "budget.sqlite3"

    windows = (("1h", 3600, 2),)

    first = RequestBudget(
        database,
        windows=windows,
        clock=clock
    )

    first.reserve()
    first.reserve()

    # Simulate restarting the application.
    second = RequestBudget(
        database,
        windows=windows,
        clock=clock
    )

    assert second.get_status()["windows"]["1h"]["requests"] == 2

    with pytest.raises(RequestDeferred):

        second.reserve()


# Test 9: API cooldown survives a restart.
def test_cooldown_survives_restart(tmp_path):

    clock = FakeClock()

    database = tmp_path / "budget.sqlite3"

    first = RequestBudget(
        database,
        clock=clock
    )

    first.defer_until(clock() + 120)

    second = RequestBudget(
        database,
        clock=clock
    )

    with pytest.raises(RequestDeferred) as error:

        second.reserve()

    assert error.value.reason == "provider_cooldown"

    assert second.get_status()["retry_after_s"] == 120

    clock.advance(120)

    second.reserve()

    assert second.get_status()["allowed"] is True


# Test 10: A shorter cooldown cannot override a longer one.
def test_cooldown_cannot_be_shortened(tmp_path):

    clock = FakeClock()

    budget = RequestBudget(
        tmp_path / "budget.sqlite3",
        clock=clock
    )

    budget.defer_until(clock() + 300)

    budget.defer_until(clock() + 60)

    assert budget.get_status()["retry_after_s"] == 300


# Test 11: Concurrent requests cannot bypass the budget.
def test_concurrent_requests(tmp_path):

    clock = FakeClock()

    budget = RequestBudget(

        db_path=tmp_path / "budget.sqlite3",

        windows=(("30s", 30, 3),),

        clock=clock
    )

    def attempt_request(_):

        try:

            budget.reserve()

            return True

        except RequestDeferred:

            return False


    with ThreadPoolExecutor(max_workers=8) as executor:

        results = list(
            executor.map(
                attempt_request,
                range(8)
            )
        )

    assert results.count(True) == 3

    assert results.count(False) == 5

    assert budget.get_status()["windows"]["30s"]["requests"] == 3


# Test 12: Reading status must not consume API quota.
def test_status_does_not_consume_budget(tmp_path):

    budget = RequestBudget(
        tmp_path / "budget.sqlite3"
    )

    for _ in range(10):

        budget.get_status()

    for window in budget.get_status()["windows"].values():

        assert window["requests"] == 0
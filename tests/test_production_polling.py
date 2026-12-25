"""Tests for production polling and recovery scheduling."""

import asyncio
import sys
import time

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from fastapi.testclient import TestClient


sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "backend")
)

import main


def outcome(
    success=True,
    kind=None,
    reason=None,
    retry_at=None,
    retry_delay=None
):

    return success, {

        "aircraft_count": 0,

        "failure_kind": kind,

        "failure_reason": reason,

        "retry_at": retry_at,

        "retry_delay_seconds": retry_delay,
    }


class FakeTracker:

    poll_interval = 15

    def __init__(self, outcomes):

        self.outcomes = iter(outcomes)

        self.calls = 0

        self.snapshot = None


    def update(self):

        self.calls += 1

        success, self.snapshot = next(
            self.outcomes
        )

        return success


    def get_snapshot(self):

        return self.snapshot.copy()


def run_poll(
    monkeypatch,
    outcomes,
    max_updates=2,
    duration=1800,
    stop_after_waits=None
):

    tracker = FakeTracker(outcomes)

    app = SimpleNamespace(

        state=SimpleNamespace(

            tracker=tracker,

            max_updates=max_updates,

            session_duration_seconds=duration,

            updates_attempted=0,

            polling_active=True,

            polling_status="initializing",

            polling_reason=None,

            next_poll_at=None,

            session_ends_at=None
        )
    )


    waits = []

    waiting_states = []


    async def scenario():

        stop_event = asyncio.Event()


        # Simulate waiting without real delays.
        async def fake_wait_for(awaitable, timeout):

            awaitable.close()

            waits.append(timeout)

            waiting_states.append((
                app.state.polling_status,
                app.state.polling_reason
            ))


            if (

                stop_after_waits is not None

                and len(waits) >= stop_after_waits

            ):

                stop_event.set()

                return True


            raise asyncio.TimeoutError


        monkeypatch.setattr(

            main.asyncio,

            "wait_for",

            fake_wait_for
        )


        await main.poll(app, stop_event)


    asyncio.run(scenario())


    return app, tracker, waits, waiting_states


# Test 1: Normal polling respects the update limit.
def test_normal_polling(monkeypatch):

    app, tracker, waits, _ = run_poll(

        monkeypatch,

        [outcome(), outcome(), outcome()],

        max_updates=3
    )

    assert tracker.calls == 3

    assert waits == [15, 15]

    assert app.state.polling_active is False

    assert app.state.polling_status == "paused"

    assert app.state.polling_reason == "update_limit"


# Test 2: Recover after a temporary network failure.
def test_network_recovery(monkeypatch):

    app, tracker, waits, states = run_poll(

        monkeypatch,

        [
            outcome(
                success=False,
                kind="retryable",
                reason="network",
                retry_delay=30
            ),

            outcome()
        ]
    )

    assert tracker.calls == 2

    assert waits == [30]

    assert states == [("retrying", "network")]

    assert app.state.polling_reason == "update_limit"


# Test 3: Wait when the local budget is exhausted.
def test_local_budget_wait(monkeypatch):

    app, tracker, waits, states = run_poll(

        monkeypatch,

        [
            outcome(
                success=False,
                kind="deferred",
                reason="local_budget_1h",
                retry_at=time.time() + 30
            ),

            outcome()
        ]
    )

    assert tracker.calls == 2

    assert 25 <= waits[0] <= 31

    assert states == [
        ("waiting", "local_budget_1h")
    ]


# Test 4: Stop after repeated provider cooldowns.
def test_repeated_provider_cooldown(monkeypatch):

    deferred = outcome(

        success=False,

        kind="deferred",

        reason="provider_cooldown",

        retry_at=time.time() + 120
    )


    app, tracker, waits, _ = run_poll(

        monkeypatch,

        [deferred, deferred],

        max_updates=5
    )

    assert tracker.calls == 2

    assert len(waits) == 1

    assert app.state.polling_active is False

    assert app.state.polling_status == "error"

    assert (
        app.state.polling_reason
        == "repeated_provider_cooldown"
    )


# Test 5: Stop immediately after a fatal error.
def test_fatal_error_stops_polling(monkeypatch):

    app, tracker, waits, _ = run_poll(

        monkeypatch,

        [
            outcome(
                success=False,
                kind="fatal",
                reason="authorization"
            )
        ],

        max_updates=5
    )

    assert tracker.calls == 1

    assert waits == []

    assert app.state.polling_status == "error"

    assert app.state.polling_reason == "authorization"


# Test 6: Do not wait beyond the session duration.
def test_cooldown_exceeds_session(monkeypatch):

    app, tracker, waits, _ = run_poll(

        monkeypatch,

        [
            outcome(
                success=False,
                kind="deferred",
                reason="provider_cooldown",
                retry_at=time.time() + 600
            )
        ],

        duration=60
    )

    assert tracker.calls == 1

    assert waits == []

    assert app.state.polling_status == "paused"

    assert app.state.polling_reason == "retry_after_session"


# Test 7: Shutdown interrupts the waiting period.
def test_shutdown_interrupts_wait(monkeypatch):

    app, tracker, waits, _ = run_poll(

        monkeypatch,

        [outcome()],

        max_updates=None,

        stop_after_waits=1
    )

    assert tracker.calls == 1

    assert waits == [15]

    assert app.state.polling_status == "paused"

    assert app.state.polling_reason == "stopped"


# Test 8: No update is scheduled beyond the session.
def test_session_duration_limit(monkeypatch):

    app, tracker, waits, _ = run_poll(

        monkeypatch,

        [outcome()],

        max_updates=None,

        duration=1
    )

    assert tracker.calls == 1

    assert waits == []

    assert app.state.polling_reason == "session_duration"


# Test 9: Mock mode never polls ADSB.lol.
def test_mock_mode_uses_no_live_budget(monkeypatch):

    tracker = Mock()

    tracker.poll_interval = 15

    tracker.get_snapshot.return_value = {

        "aircraft": [],

        "aircraft_count": 0,

        "last_updated": None,

        "last_error": None,
    }


    monkeypatch.setattr(

        main,

        "FlightTracker",

        lambda: tracker
    )


    monkeypatch.setenv("MOCK_MODE", "true")

    monkeypatch.setenv("MAX_UPDATES", "")

    monkeypatch.setenv(
        "SESSION_DURATION_MINUTES",
        "180"
    )


    with TestClient(main.app) as client:

        response = client.get("/api/status")

        assert response.status_code == 200

        data = response.json()

        assert data["status"] == "mock"

        assert data["polling_active"] is False

        assert data["request_budget"] is None

        tracker.update.assert_not_called()

        tracker.get_budget_status.assert_not_called()


    tracker.close.assert_called_once()



# Test 10: Successful updates reset provider cooldown counting.
def test_separate_provider_cooldowns(monkeypatch):

    deferred = outcome(

        success=False,

        kind="deferred",

        reason="provider_cooldown",

        retry_at=time.time() + 120
    )


    app, tracker, waits, states = run_poll(

        monkeypatch,

        [
            deferred,
            outcome(),
            deferred,
            outcome()
        ],

        max_updates=4
    )


    # All four updates must be attempted.
    assert tracker.calls == 4


    # Both cooldown periods must be respected.
    assert len(waits) == 3

    assert 115 <= waits[0] <= 121

    assert waits[1] == 15

    assert 115 <= waits[2] <= 121


    assert states[0] == (
        "waiting",
        "provider_cooldown"
    )

    assert states[2] == (
        "waiting",
        "provider_cooldown"
    )


    # Polling should finish normally.
    assert app.state.polling_active is False

    assert app.state.polling_status == "paused"

    assert app.state.polling_reason == "update_limit"
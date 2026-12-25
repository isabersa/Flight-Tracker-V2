"""Tests for restarting completed polling sessions."""

import asyncio
import sys

from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest


sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "backend")
)

import main


@pytest.fixture
def setup_resume(monkeypatch):

    tracker = Mock()

    tracker.poll_interval = 15

    tracker.update.return_value = True

    tracker.get_snapshot.side_effect = lambda: {

        "aircraft": [],

        "aircraft_count": 0,

        "last_updated": None,

        "last_error": None,

        "failure_kind": None,
    }


    monkeypatch.setattr(
        main,
        "FlightTracker",
        lambda: tracker
    )

    monkeypatch.setenv("MOCK_MODE", "false")

    monkeypatch.setenv("MAX_UPDATES", "1")

    monkeypatch.setenv("SESSION_DURATION_MINUTES", "1")

    return tracker


# Test 1: Resume a completed polling session.
def test_resume_completed_session(setup_resume):

    tracker = setup_resume

    async def scenario():

        async with main.lifespan(main.app):

            first_task = main.app.state.polling_task

            await first_task

            assert main.can_resume_polling(main.app)

            transport = httpx.ASGITransport(app=main.app)

            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://testserver"
            ) as client:

                response = await client.post(
                    "/api/resume",
                    json={}
                )

                assert response.status_code == 202

                data = response.json()

                assert data["polling_active"] is True

                assert data["updates_attempted"] == 0

                assert data["can_resume"] is False


                second_task = main.app.state.polling_task

                assert second_task is not first_task

                await second_task


                # The original tracker must be retained.
                assert main.app.state.tracker is tracker

                assert tracker.update.call_count == 2

                assert main.app.state.updates_attempted == 1

                assert main.can_resume_polling(main.app)


        tracker.close.assert_called_once()


    asyncio.run(scenario())


# Test 2: Reject duplicate polling sessions.
def test_duplicate_resume(setup_resume, monkeypatch):

    tracker = setup_resume

    original_poll = main.poll


    async def scenario():

        gate = asyncio.Event()


        async def controlled_poll(app, stop_event):

            # Hold the resumed session until the test permits it.
            if tracker.update.call_count > 0:

                await gate.wait()

            await original_poll(app, stop_event)


        monkeypatch.setattr(
            main,
            "poll",
            controlled_poll
        )


        async with main.lifespan(main.app):

            await main.app.state.polling_task

            transport = httpx.ASGITransport(app=main.app)

            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://testserver"
            ) as client:

                try:

                    first = await client.post(
                        "/api/resume",
                        json={}
                    )

                    second = await client.post(
                        "/api/resume",
                        json={}
                    )

                    assert first.status_code == 202

                    assert second.status_code == 409

                finally:

                    gate.set()


                await main.app.state.polling_task


            assert tracker.update.call_count == 2


    asyncio.run(scenario())


# Test 3: Resume is disabled during mock mode.
def test_resume_rejected_in_mock(
    setup_resume,
    monkeypatch
):

    tracker = setup_resume

    monkeypatch.setenv("MOCK_MODE", "true")


    async def scenario():

        async with main.lifespan(main.app):

            transport = httpx.ASGITransport(app=main.app)

            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://testserver"
            ) as client:

                response = await client.post(
                    "/api/resume",
                    json={}
                )

                assert response.status_code == 409

                assert not main.can_resume_polling(main.app)


            tracker.update.assert_not_called()


    asyncio.run(scenario())


# Tests 4–8: Do not resume unresolved or fatal failures.
@pytest.mark.parametrize(
    "status, reason, failure_kind",
    [
        ("error", "authorization", "fatal"),

        ("error", "repeated_provider_cooldown", "deferred"),

        ("paused", "retry_after_session", "deferred"),

        ("paused", "update_limit", "deferred"),

        ("paused", "update_limit", "retryable"),
    ]
)
def test_resume_rejected_after_failure(

    setup_resume,

    status,

    reason,

    failure_kind
):

    tracker = setup_resume


    async def scenario():

        async with main.lifespan(main.app):

            await main.app.state.polling_task


            main.set_polling_state(
                main.app,
                status,
                reason
            )


            tracker.get_snapshot.side_effect = lambda: {

                "failure_kind": failure_kind
            }


            transport = httpx.ASGITransport(app=main.app)

            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://testserver"
            ) as client:

                response = await client.post(
                    "/api/resume",
                    json={}
                )

                assert response.status_code == 409


            assert tracker.update.call_count == 1


    asyncio.run(scenario())


# Test 9: Reject requests without a JSON content type.
def test_resume_requires_json(setup_resume):

    tracker = setup_resume


    async def scenario():

        async with main.lifespan(main.app):

            await main.app.state.polling_task

            transport = httpx.ASGITransport(app=main.app)

            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://testserver"
            ) as client:

                response = await client.post(
                    "/api/resume"
                )

                assert response.status_code == 415


            assert tracker.update.call_count == 1


    asyncio.run(scenario())
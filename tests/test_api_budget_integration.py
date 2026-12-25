"""Tests for ADSB.lol API client request protection."""

import json
import sys

from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests


sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "backend")
)

from api_client import (
    ADSBClient,
    APIAuthorizationError,
    retry_deadline,
)

from request_budget import (
    RequestBudget,
    RequestDeferred,
)


class FakeClock:

    def __init__(self):

        self.now = 1_000_000.0

    def __call__(self):

        return self.now

    def advance(self, seconds):

        self.now += seconds


def make_response(
    status_code=200,
    payload=None,
    headers=None
):

    response = requests.Response()

    response.status_code = status_code

    response.url = "https://example.invalid"

    response.headers.update(headers or {})

    response._content = json.dumps(
        payload
    ).encode("utf-8")

    return response


@pytest.fixture
def setup_client(tmp_path, monkeypatch):

    # Fake configuration: no real credentials.
    monkeypatch.setenv("ADSB_API_KEY", "test-key")

    monkeypatch.setenv(
        "ADSB_API_URL",
        "https://example.invalid"
    )

    monkeypatch.setenv("CENTER_LATITUDE", "43.8")

    monkeypatch.setenv("CENTER_LONGITUDE", "-79.5")

    monkeypatch.setenv("RADIUS_NM", "25")


    clock = FakeClock()

    budget = RequestBudget(

        db_path=tmp_path / "budget.sqlite3",

        windows=(
            ("30s", 30, 2),
            ("1h", 3600, 10),
        ),

        clock=clock
    )


    client = ADSBClient(budget=budget)


    # Replace real network access with simulated responses.
    client.session.get = Mock()


    try:

        yield client, budget, clock

    finally:

        client.close()


# Test 1: Successful requests consume budget.
def test_successful_request(setup_client):

    client, budget, _ = setup_client

    client.session.get.return_value = make_response(
        payload={"ac": []}
    )

    result = client.fetch_aircraft()

    assert result == {"ac": []}

    assert client.session.get.call_count == 1

    assert budget.get_status()["windows"]["1h"]["requests"] == 1


# Test 2: A blocked request never reaches the network.
def test_exhausted_budget_blocks_request(setup_client):

    client, budget, _ = setup_client

    budget.reserve()
    budget.reserve()

    with pytest.raises(RequestDeferred):

        client.fetch_aircraft()

    client.session.get.assert_not_called()


# Test 3: HTTP 429 creates a cooldown.
def test_rate_limit_cooldown(setup_client):

    client, budget, clock = setup_client

    client.session.get.return_value = make_response(

        status_code=429,

        headers={"Retry-After": "120"}
    )

    with pytest.raises(RequestDeferred) as error:

        client.fetch_aircraft()

    assert error.value.retry_at == clock() + 120

    assert budget.get_status()["retry_after_s"] == 120


    # Another attempt must not contact the API.
    with pytest.raises(RequestDeferred):

        client.fetch_aircraft()

    assert client.session.get.call_count == 1


    # Resume after the cooldown expires.
    clock.advance(120)

    client.session.get.return_value = make_response(
        payload={"ac": []}
    )

    client.fetch_aircraft()

    assert client.session.get.call_count == 2


# Test 4: Retry-After HTTP date support.
def test_retry_after_http_date():

    now = 1_000_000.0

    header = format_datetime(

        datetime.fromtimestamp(
            now + 90,
            timezone.utc
        ),

        usegmt=True
    )

    assert retry_deadline(header, now) == now + 90


# Tests 5–7: Missing or invalid Retry-After.
@pytest.mark.parametrize(
    "header",
    [None, "invalid", "-10"]
)
def test_invalid_retry_after(header):

    now = 1_000_000.0

    assert retry_deadline(header, now) == now + 300


# Test 8: Failed network requests still consume budget.
def test_network_failure_counted(setup_client):

    client, budget, _ = setup_client

    client.session.get.side_effect = requests.ConnectionError(
        "Simulated network outage"
    )

    with pytest.raises(requests.ConnectionError):

        client.fetch_aircraft()

    assert budget.get_status()["windows"]["1h"]["requests"] == 1


# Tests 9–10: Authentication and access failures.
@pytest.mark.parametrize("status_code", [401, 403])
def test_authorization_failure(
    setup_client,
    status_code
):

    client, budget, _ = setup_client

    client.session.get.return_value = make_response(
        status_code=status_code
    )

    with pytest.raises(APIAuthorizationError):

        client.fetch_aircraft()

    assert budget.get_status()["windows"]["1h"]["requests"] == 1


# Test 11: Redirects are not automatically followed.
def test_redirect_not_followed(setup_client):

    client, budget, _ = setup_client

    client.session.get.return_value = make_response(

        status_code=302,

        headers={
            "Location": "https://example.invalid/other"
        }
    )

    with pytest.raises(RuntimeError, match="redirect"):

        client.fetch_aircraft()

    assert (
        client.session.get.call_args.kwargs["allow_redirects"]
        is False
    )

    assert budget.get_status()["windows"]["1h"]["requests"] == 1


# Tests 12–13: Invalid payloads are rejected.
@pytest.mark.parametrize(
    "payload",
    [
        {"ac": None},
        [],
    ]
)
def test_invalid_response(
    setup_client,
    payload
):

    client, budget, _ = setup_client

    client.session.get.return_value = make_response(
        payload=payload
    )

    with pytest.raises(ValueError):

        client.fetch_aircraft()

    assert budget.get_status()["windows"]["1h"]["requests"] == 1
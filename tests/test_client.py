"""Tests for the GoPhish client using a fake requests.Session."""

from __future__ import annotations

import json

import pytest

from phish_aware.client import GophishClient, GophishError
from phish_aware.models import Group, Target


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text
        self.content = (json.dumps(payload).encode() if payload is not None else b"") or text.encode()

    def json(self):
        return self._payload


class FakeSession:
    """Records requests and returns queued responses."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    def request(self, method, url, headers=None, json=None, verify=None, timeout=None):
        self.calls.append({"method": method, "url": url, "headers": headers, "json": json})
        return self._responses.pop(0)


def test_create_group_posts_payload():
    session = FakeSession([FakeResponse(201, {"id": 1, "name": "g"})])
    client = GophishClient("https://gp:3333", "KEY", session=session)
    group = Group(name="g", targets=(Target(email="a@internee.pk", first_name="A"),))

    out = client.create_group(group)

    assert out["id"] == 1
    call = session.calls[0]
    assert call["method"] == "POST"
    assert call["url"] == "https://gp:3333/api/groups/"
    assert call["headers"]["Authorization"] == "Bearer KEY"
    assert call["json"]["targets"][0]["email"] == "a@internee.pk"


def test_get_results_url():
    session = FakeSession([FakeResponse(200, {"id": 7, "timeline": [], "results": []})])
    client = GophishClient("https://gp:3333/", "KEY", session=session)
    client.get_campaign_results(7)
    assert session.calls[0]["url"] == "https://gp:3333/api/campaigns/7/results"


def test_error_status_raises():
    session = FakeSession([FakeResponse(401, None, text="unauthorized")])
    client = GophishClient("https://gp:3333", "BAD", session=session)
    with pytest.raises(GophishError, match="HTTP 401"):
        client.list_campaigns()


def test_get_retries_on_5xx_then_succeeds():
    session = FakeSession([
        FakeResponse(503, None, text="busy"),
        FakeResponse(200, [{"id": 1}]),
    ])
    client = GophishClient("https://gp:3333", "KEY", session=session, backoff=0)
    out = client.list_campaigns()
    assert out == [{"id": 1}]
    assert len(session.calls) == 2  # retried once


def test_post_does_not_retry_on_5xx():
    session = FakeSession([FakeResponse(500, None, text="boom")])
    client = GophishClient("https://gp:3333", "KEY", session=session, backoff=0)
    with pytest.raises(GophishError):
        client.create_group(Group(name="g"))
    assert len(session.calls) == 1  # no retry on POST


def test_empty_body_returns_none():
    session = FakeSession([FakeResponse(204, None, text="")])
    client = GophishClient("https://gp:3333", "KEY", session=session)
    assert client.delete_campaign(3) is None

"""Offline negative controls for test instrumentation only. Never connect to a service."""

from dataclasses import replace
from typing import Any
from uuid import UUID

import httpx
import pytest
from persona_probe import Lab, race, snapshot

A, B, C, D, E = (str(UUID(int=n)) for n in range(1, 6))


def client(payload: dict[str, Any]) -> httpx.Client:
    def get(req: httpx.Request) -> httpx.Response:
        assert req.method == "GET"
        return httpx.Response(200, json=payload)

    return httpx.Client(base_url="https://fixture.invalid/", transport=httpx.MockTransport(get))


def catalog() -> dict[str, Any]:
    return {
        "data": [
            {"name": key, "id": key, "version": 1.0, "default": key == A, "users": []}
            for key in (A, B, C)
        ],
        "paging": {"total": 3},
    }


def test_same_session_cannot_witness_concurrency() -> None:
    session = {"loginInstance": "same", "user": {"user_id": "same", "tenant_id": "t"}}
    with client(session) as one, client(session) as two, client(catalog()) as observer:
        lab = Lab(one, two, observer, (A, B, C), D, E, lambda _: None)
        with pytest.raises(AssertionError):
            lab.before()


@pytest.mark.parametrize("fault", ["missing", "double", "duplicate", "cycle"])
def test_partial_observation_is_not_proof(fault: str) -> None:
    body = catalog()
    if fault == "missing":
        body["data"].pop()
    elif fault == "double":
        body["data"][1]["default"] = True
    elif fault == "duplicate":
        body["data"][1] = body["data"][0]
    else:
        body["paging"]["after"] = "again"
    with client(body) as reader, pytest.raises(AssertionError):
        snapshot(reader)


def test_no_double_winner_or_unconfirmed_result() -> None:
    def completed() -> httpx.Response:
        return httpx.Response(
            200, json={"outcome": {"status": "completed"}, "verification": "verified"}
        )

    def conflict() -> httpx.Response:
        return httpx.Response(409)

    assert race(conflict, completed) == 1
    with pytest.raises(AssertionError):
        race(completed, completed)
    with pytest.raises(AssertionError):
        race(
            conflict,
            lambda: httpx.Response(
                200, json={"outcome": {"status": "completed"}, "verification": "unverified"}
            ),
        )


def test_unchanged_version_and_rollback_residue_rejected() -> None:
    with client(catalog()) as observer:
        before = snapshot(observer)
        lab = Lab(observer, observer, observer, (A, B, C), D, E, lambda _: None)
        with pytest.raises(AssertionError):
            lab.verify(before, {A: before[A]})
        before[B] = replace(before[B], members=frozenset({D}))
        with pytest.raises(AssertionError):
            lab.verify(before, {})

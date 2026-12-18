from collections.abc import Callable
from dataclasses import replace
from typing import cast

from bff_fakes import user_context
from fastapi import FastAPI
from my_data_samples import BASE, client

from contexture_bff.api.deps import current_context
from contexture_core.auth import RequestContext


def test_cookie_role_and_authority_are_independent() -> None:
    assert client(cookie=False).get(BASE + "/stats").status_code == 401
    assert client(roles=()).get(BASE + "/stats").status_code == 403
    for roles in (("admin",), ("ai-engineer",)):
        r = client(roles=roles).get(BASE + "/stats")
        assert r.status_code == 503
        assert r.headers["cache-control"] == "private, no-store"
        assert r.json()["code"] == "mydata.unconfigured"


def _identity(value: RequestContext) -> Callable[[], RequestContext]:
    return lambda: value


def test_mismatched_scope_and_cross_origin() -> None:
    for ctx in (
        replace(user_context(), tenant_id="other"),
        replace(user_context(), user_id="other"),
    ):
        c = client()
        cast(FastAPI, c.app).dependency_overrides[current_context] = _identity(ctx)
        assert c.get(BASE + "/stats").status_code == 403
    assert (
        client()
        .post(
            BASE + "/search",
            json={"page": 1, "tab": "owned"},
            headers={"Origin": "https://other.invalid"},
        )
        .status_code
        == 403
    )

import json
from typing import Any

import httpx
import pytest
from bff_fakes import user_context
from sources_helpers import FakeExchanger

from contexture_bff.adapters.om_client import OmClient
from contexture_core.errors import ContextureError

ID = "fc1154d2-325e-400f-bf31-ffe299f15bd7"
PATH = "/users/" + ID
PATCH = [{"op": "replace", "path": "/description", "value": "new"}]


def make(version: Any, reply: int = 200) -> tuple[OmClient, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def send(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if req.method == "GET":
            return httpx.Response(
                200, json={"id": ID, "version": version}, headers={"ETag": '"projection"'}
            )
        return httpx.Response(reply, json={"id": ID})

    return OmClient(
        om_url="http://om",
        exchanger=FakeExchanger(),
        http=httpx.AsyncClient(transport=httpx.MockTransport(send)),
    ), seen


@pytest.mark.parametrize(("version", "expected"), [(1, 'W/"1.0"'), (1.25, 'W/"1.25"')])
async def test_version_condition(version: float, expected: str) -> None:
    om, seen = make(version)
    ctx = user_context()
    _, tag = await om.request_versioned(ctx, PATH)
    assert tag and tag.if_match == expected
    _, outcome = await om.request_write_if_match(ctx, "PATCH", PATH, etag=tag, patch=PATCH)
    assert seen[-1].headers["If-Match"] == expected and outcome.status == "completed"
    assert "If-Match" not in seen[0].headers


@pytest.mark.parametrize("version", [None, -1, True, "1.0", "*", "bad\\n", "1,2"])
async def test_no_fallback(version: object) -> None:
    om, seen = make(version)
    ctx = user_context()
    _, tag = await om.request_versioned(ctx, PATH)
    assert tag is None
    with pytest.raises(ContextureError) as exc:
        await om.request_write_if_match(ctx, "PATCH", PATH, etag=tag, patch=PATCH)
    assert exc.value.code == "om.conditional_write_unavailable" and len(seen) == 1


async def test_conflict_binding() -> None:
    om, seen = make(1, 412)
    ctx = user_context()
    _, tag = await om.request_versioned(ctx, PATH)
    for actor, path in [(user_context(), PATH), (ctx, "/personas/" + ID)]:
        with pytest.raises(ContextureError):
            await om.request_write_if_match(actor, "PATCH", path, etag=tag, patch=PATCH)
    assert len(seen) == 1
    with pytest.raises(ContextureError) as exc:
        await om.request_write_if_match(ctx, "PATCH", PATH, etag=tag, patch=PATCH)
    assert exc.value.code == "om.precondition_failed" and len(seen) == 2


@pytest.mark.parametrize("invalid", [float("nan"), float("inf"), float("-inf"), -0.0])
async def test_reject_nonfinite_or_negative_zero(invalid: float) -> None:
    def reply(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=json.dumps({"id": ID, "version": invalid}))

    async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as http:
        om = OmClient(om_url="http://om", exchanger=FakeExchanger(), http=http)
        _, tag = await om.request_versioned(user_context(), PATH)
        assert tag is None


async def test_no_browser_header_passthrough_or_blind_write() -> None:
    from inspect import signature

    om, seen = make(1)
    for method in (om.request, om.request_write, om.request_versioned, om.request_write_if_match):
        assert "headers" not in signature(method).parameters
    actor = user_context()
    body, tag = await om.request_versioned(actor, PATH)
    assert tag and tag.response_etag == '"projection"'
    assert body["id"] == ID
    with pytest.raises(ContextureError):
        await om.request_write_if_match(
            actor, "PATCH", "/users/00000000-0000-0000-0000-000000000000", etag=tag, patch=PATCH
        )
    assert len(seen) == 1
    await om.request(actor, "GET", PATH)
    _, result = await om.request_write(actor, "PATCH", PATH, patch=PATCH)
    assert result.status == "completed"
    assert all("if-match" not in r.headers for r in seen)

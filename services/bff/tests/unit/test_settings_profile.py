import asyncio
import json
from typing import Any
from uuid import uuid4

import httpx
import pytest
from bff_fakes import user_context
from sources_helpers import FakeExchanger

from contexture_bff.adapters.om_client import OmClient
from contexture_bff.app.settings_profile import save_bio
from contexture_core.errors import ContextureError


@pytest.mark.parametrize(
    "mode", ["off", "ok", "clear", "stale", "conflict", "pending", "mismatch", "deny"]
)
async def test_single_field(mode: str) -> None:
    actor = user_context()
    uid = str(uuid4())
    user: dict[str, Any] = {"id": uid, "version": 1.1, "description": "old", "name": "user1"}
    writes = []

    def handle(r: httpx.Request) -> httpx.Response:
        if "permissions" in r.url.path:
            return httpx.Response(
                200,
                json={
                    "resource": "user",
                    "permissions": [
                        {"operation": "EditAll", "access": "deny" if mode == "deny" else "allow"},
                        {"operation": "EditDescription", "access": "deny"},
                    ],
                },
            )
        if r.method == "GET":
            return httpx.Response(200, json=user)
        assert r.headers["if-match"] == 'W/"1.1"'
        writes.append(json.loads(r.content))
        if mode == "conflict":
            return httpx.Response(412)
        if mode == "pending":
            return httpx.Response(
                202, json={}, headers={"X-OpenMetadata-Pending-Change": str(uuid4())}
            )
        if mode != "mismatch":
            user["description"] = writes[-1][0]["value"]
            user["version"] = 1.2
        return httpx.Response(200, json=user)

    om = OmClient(
        om_url="http://om",
        exchanger=FakeExchanger(),
        http=httpx.AsyncClient(transport=httpx.MockTransport(handle)),
    )
    text = "" if mode == "clear" else "  保留\n空白  "
    try:
        result = await save_bio(
            om, actor, uid, "other" if mode == "stale" else "old", text, verified=mode != "off"
        )
    except ContextureError as exc:
        assert (
            exc.status_code
            == {"deny": 403, "stale": 409, "conflict": 409, "mismatch": 502, "off": 503}[mode]
        )
    else:
        assert mode in ("ok", "clear", "pending")
        assert result["outcome"]["status"] == (
            "pending_approval" if mode == "pending" else "completed"
        )
    assert writes == (
        []
        if mode in ("stale", "off", "deny")
        else [[{"path": "/description", "op": "replace", "value": text}]]
    )


@pytest.mark.parametrize("mode", ["subject", "unknown", "reread"])
async def test_bio_checks_latest_subject_and_original_before_writing(mode: str) -> None:
    uid = str(uuid4())
    calls: list[str] = []

    def handle(req: httpx.Request) -> httpx.Response:
        if "permissions" in req.url.path:
            return httpx.Response(
                200,
                json={
                    "resource": "user",
                    "permissions": [{"operation": "EditAll", "access": "allow"}],
                },
            )
        calls.append(req.method)
        if mode == "reread" and req.url.path.endswith("/loggedInUser"):
            return httpx.Response(503)
        entity: dict[str, Any] = {"id": uid, "name": "user1", "version": 1.2}
        if mode != "unknown":
            entity["description"] = None
        if mode == "subject":
            entity["identityProviderSubject"] = "other"
        return httpx.Response(200, json=entity)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as http:
        om = OmClient(om_url="http://om", exchanger=FakeExchanger(), http=http)
        with pytest.raises(ContextureError) as exc:
            await save_bio(om, user_context(), uid, None, "new", verified=True)
    assert exc.value.status_code == {"subject": 403, "unknown": 503, "reread": 502}[mode]
    assert calls == (["GET", "PATCH", "GET"] if mode == "reread" else ["GET"])


@pytest.mark.parametrize("interleave", ["bio", "extension"])
async def test_concurrent_bio_snapshot(interleave: str) -> None:
    """仅验证 BFF 在受控交错下的请求与反馈，无法证明上游原子性。"""
    uid = str(uuid4())
    state: dict[str, Any] = {
        "id": uid,
        "name": "user1",
        "version": 1.2,
        "description": "old",
        "extension": {"k": "old"},
    }
    ready = asyncio.Barrier(2)
    attempts: list[str] = []

    async def handle(req: httpx.Request) -> httpx.Response:
        if "/permissions/" in req.url.path:
            return httpx.Response(
                200,
                json={
                    "resource": "user",
                    "permissions": [{"operation": "EditDescription", "access": "allow"}],
                },
            )
        if req.method == "GET":
            return httpx.Response(200, json=state)
        assert req.method == "PATCH" and req.url.path.endswith("/users/" + uid)
        attempts.append(req.headers["if-match"])
        if interleave == "extension":
            state.update(version=1.3, extension={"k": "new"})
        else:
            async with asyncio.timeout(5):
                await ready.wait()
        if state["version"] != 1.2:
            return httpx.Response(412)
        ops = json.loads(req.content)
        assert ops == [{"op": "replace", "path": "/description", "value": ops[0]["value"]}]
        state.update(version=1.3, description=ops[0]["value"])
        return httpx.Response(200, json=state)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as http:
        om = OmClient(om_url="http://om", exchanger=FakeExchanger(), http=http)

        async def submit(value: str) -> str:
            try:
                result = await save_bio(om, user_context(), uid, "old", value, verified=True)
            except ContextureError as exc:
                assert exc.code == "settings.bio_conflict" and exc.status_code == 409
                return "conflict"
            assert result["description"] == value == state["description"]
            return result["outcome"]["status"]

        if interleave == "bio":
            results = await asyncio.gather(submit("new"), submit("other"))
            assert sorted(results) == ["completed", "conflict"]
            assert state["extension"] == {"k": "old"}
            assert await submit("") == "conflict"
            assert state["description"] in ("new", "other")
            assert attempts == ['W/"1.2"'] * 2
        else:
            assert await submit("new") == "conflict"
            assert state["description"] == "old" and state["extension"] == {"k": "new"}
            assert attempts == ['W/"1.2"']


@pytest.mark.parametrize(
    "mode", ["malformed", "redirect", "stale_version", "invalid_version", "revoked"]
)
async def test_bio_requires_trustworthy_original_and_confirmation(mode: str) -> None:
    uid = str(uuid4())
    writes = []

    def handle(req: httpx.Request) -> httpx.Response:
        if "permissions" in req.url.path:
            assert req.url.path.endswith(f"/permissions/user/{uid}")
            return httpx.Response(
                200,
                json={
                    "resource": "user",
                    "permissions": [{"operation": "EditDescription", "access": "allow"}],
                },
            )
        entity = {"id": uid, "name": "user1", "version": 1.2, "description": "old"}
        if req.method == "PATCH":
            writes.append(req.headers["if-match"])
            return httpx.Response(307 if mode == "redirect" else 200, json=entity)
        if req.url.path.endswith("/loggedInUser"):
            if mode == "revoked":
                return httpx.Response(403)
            return httpx.Response(
                200,
                json={
                    **entity,
                    "description": "new",
                    "version": {"stale_version": 1.2, "invalid_version": True}.get(mode, 1.3),
                },
            )
        return httpx.Response(
            200, json={**entity, "description": {} if mode == "malformed" else "old"}
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as http:
        om = OmClient(om_url="http://om", exchanger=FakeExchanger(), http=http)
        with pytest.raises(ContextureError) as exc:
            await save_bio(om, user_context(), uid, "old", "new", verified=True)
    assert exc.value.code == (
        "settings.profile_incomplete" if mode == "malformed" else "settings.write_unconfirmed"
    )
    assert writes == ([] if mode == "malformed" else ['W/"1.2"'])

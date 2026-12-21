"""047 浏览器契约，离线替换最外层身份和已核权读取依赖。"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from unittest.mock import AsyncMock, Mock

import jsonschema
import pytest
from bff_fakes import user_context
from contract_helpers import ERROR, SPEC, check
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

from contexture_bff.adapters.sessions import SessionRecord
from contexture_bff.api.deps import current_context, session_row
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

ID = "00000000-0000-4000-8000-000000000001"
PREFIX = "/bff/v1/members"
USER = {"type": "user", "id": ID, "name": "甲"}
BLOCK = {"state": "unavailable"}
NODE = {
    "team": dict(USER, type="team"),
    "teamType": "Group",
    "path": [ID],
    "hasVisibleChildren": False,
}
CASES = {
    "/organization": {"name": "组织", "owners": [USER], "userCount": 1},
    "/users": {"items": [{"user": USER}]},
    "/users/{userId}": {"user": USER, "teams": BLOCK, "roles": BLOCK, "personas": BLOCK},
    "/teams": {"items": [NODE]},
    "/teams/{teamId}": {
        "node": NODE,
        "defaultRoles": BLOCK,
        "defaultPersona": {"state": "ready", "value": None},
    },
    "/teams/{teamId}/users": {"items": []},
    "/teams/{teamId}/assets": {"state": "unverified"},
    "/teams/{teamId}/assets/{assetId}": {
        "asset": {"entityType": "table", "id": ID, "name": "t", "fqn": "x.t"},
        "teams": BLOCK,
        "domains": BLOCK,
    },
}


def url(path: str) -> str:
    return (
        PREFIX
        + path.format(userId=ID, teamId=ID, assetId=ID)
        + ("?path=" + ID if "{teamId}/" in path else "")
    )


class LocalClient(AsyncClient):
    app: FastAPI


@pytest.fixture
async def local(authed_client: TestClient) -> AsyncIterator[LocalClient]:
    app = cast(FastAPI, authed_client.app)

    async def context() -> RequestContext:
        return user_context()

    app.dependency_overrides[current_context] = context
    async with LocalClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        client.app = app
        yield client


@pytest.fixture
def session(local: LocalClient) -> tuple[LocalClient, Any]:
    svc = local.app.state.services
    expires = datetime.now(UTC) + timedelta(hours=1)
    svc.sessions.sessions["local"] = SessionRecord(
        "user-1-id", "access-token", "", "", expires, expires
    )
    local.cookies.set("ctx_session", "local")
    runtime = Mock(
        timeout=5.0,
        personal=AsyncMock(),
        access=AsyncMock(return_value={"memberUsers": "visible", "memberTeams": "visible"}),
        read=AsyncMock(),
        audit=AsyncMock(),
    )
    svc.members = runtime
    return local, runtime


@pytest.mark.parametrize("path", CASES)
async def test_members_session_only(path: str, local: LocalClient) -> None:
    contract = SPEC["paths"][PREFIX + path]
    assert list(contract) == ["get"]
    op = contract["get"]
    assert op["security"] == [{"session": []}]
    assert set(op["responses"]) == set(
        ["200", "401", "403", "404", "409", "422", "502", "503", "504"]
    )
    response = await local.get(
        url(path), headers={"Authorization": "Bearer fixture", "X-User": "admin"}
    )
    assert response.status_code == 401
    jsonschema.validate(response.json(), ERROR)
    assert (await local.post(url(path))).status_code == 405


@pytest.mark.parametrize("path", CASES)
async def test_members_projection(session: tuple[LocalClient, Any], path: str) -> None:
    client, rt = session
    rt.read.return_value = CASES[path]
    result = await client.get(url(path))
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "no-store"
    assert result.json() == CASES[path]
    operation = SPEC["paths"][PREFIX + path]["get"]
    check(
        result.json(),
        operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].split("/")[
            -1
        ],
    )
    assert (
        client.app.openapi()["paths"][PREFIX + path]["get"]["operationId"]
        == operation["operationId"]
    )
    rt.personal.assert_awaited_once()
    rt.audit.assert_awaited_once()


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (403, "auth.om_forbidden"),
        (404, "upstream.not_found"),
        (409, "members.changed"),
        (502, "upstream.unavailable"),
        (503, "members.not_configured"),
        (503, "members.access_unknown"),
        (503, "members.unavailable"),
        (504, "members.timeout"),
    ],
)
async def test_failure(session: tuple[LocalClient, Any], status: int, code: str) -> None:
    client, rt = session
    rt.read.side_effect = ContextureError(code, "upstream private", status_code=status)
    r = await client.get(url("/users"), params={"after": "abc"})
    assert r.status_code == status
    assert r.json()["code"] == code and "upstream private" not in r.text
    jsonschema.validate(r.json(), ERROR)
    rt.audit.assert_awaited_once()


@pytest.mark.parametrize(
    "q",
    [
        "limit=0",
        "limit=101",
        "after=!",
        "after=" + "x" * 513,
        "domain=D",
        "userId=" + ID,
        "q=x&q=y",
    ],
)
async def test_invalid(session: tuple[LocalClient, Any], q: str) -> None:
    client, rt = session
    assert (await client.get(url("/users") + "?" + q)).status_code == 422
    rt.read.assert_not_awaited()


@pytest.mark.parametrize("users", ["visible", "denied", "unknown"])
@pytest.mark.parametrize(("teams", "status"), [("visible", 200), ("denied", 403), ("unknown", 503)])
async def test_organization_permissions(
    session: tuple[LocalClient, Any], users: str, teams: str, status: int
) -> None:
    client, rt = session
    rt.access.return_value = {"memberUsers": users, "memberTeams": teams}
    path = "/organization"
    team_only = {"name": "组织", "owners": [NODE["team"]]}
    expected = CASES[path] if users == "visible" else team_only
    rt.read.return_value = expected
    response = await client.get(url(path))
    assert response.status_code == status
    rt.personal.assert_awaited_once()
    event = rt.audit.await_args.args[1]
    assert event["operation"] == "getMemberOrganization"
    assert event["basis"] == "personal+memberTeams" and event["status"] == status
    if status == 200:
        assert response.json() == expected
        rt.read.assert_awaited_once()
        assert rt.read.await_args.args[3] == rt.access.return_value
    else:
        rt.read.assert_not_awaited()
        assert response.json()["code"] == (
            "auth.om_forbidden" if status == 403 else "members.access_unknown"
        )


async def test_protected_refs(session: tuple[LocalClient, Any]) -> None:
    client, rt = session
    rt.access.return_value = {"memberUsers": "unknown", "memberTeams": "visible"}
    assert (await client.get(url("/teams/{teamId}/users"))).status_code == 503
    rt.read.assert_not_awaited()
    path = "/teams/{teamId}/assets/{assetId}"
    rt.read.return_value = {**CASES[path], "users": {"state": "ready", "value": [USER]}}
    result = await client.get(url(path))
    assert result.status_code == 200 and "users" not in result.json()
    rt.read.return_value = {"items": [dict(NODE, userCount=1)]}
    assert (await client.get(url("/teams"))).status_code == 502


async def test_missing_runtime(session: tuple[LocalClient, Any]) -> None:
    client, _ = session
    client.app.state.services.members = None
    r = await client.get(url("/users"))
    assert r.status_code == 503 and r.json()["code"] == "members.not_configured"


async def test_unknown_code_and_no_teams(session: tuple[LocalClient, Any]) -> None:
    client, rt = session
    rt.read.side_effect = ContextureError("settings.access_unknown", "private", status_code=503)
    response = await client.get(url("/users"))
    assert response.json()["code"] == "members.access_unknown"
    rt.read.side_effect = None
    rt.access.return_value = {"memberUsers": "visible", "memberTeams": "denied"}
    rt.read.return_value = {"items": [{"user": USER, "teams": [NODE["team"]]}]}
    assert (await client.get(url("/users"))).json() == CASES["/users"]


@pytest.mark.parametrize("path", [ID + "," + ID, "invalid", "", ID[:-1] + "2"])
async def test_bad_path(session: tuple[LocalClient, Any], path: str) -> None:
    client, rt = session
    r = await client.get(PREFIX + "/teams/" + ID + "/users", params={"path": path})
    assert r.status_code == 422
    rt.read.assert_not_awaited()


async def test_public_audit_and_scope_binding(session: tuple[LocalClient, Any]) -> None:
    import re

    from bff_fakes import user_context

    from contexture_bff.api import members

    factory = members.build_runtime
    assert callable(factory), "047 must bind public audit before serving any data"
    client, _ = session
    service = client.app.state.services
    record = Mock()
    personal = AsyncMock(return_value={"isAdmin": True})
    get = AsyncMock(return_value={"data": [], "paging": {}})
    runtime = factory(personal=personal, get=get, audit_operation=record, timeout=5)
    service.members = runtime
    result = await client.get(url("/users"), params={"q": "sensitive"})
    assert result.status_code == 200
    args = record.call_args
    assert args.args[0].user_id == user_context().user_id
    assert args.kwargs["outcome"] == "completed"
    assert args.kwargs["caller"] == "members"
    assert re.fullmatch(r"[A-Za-z0-9_./:{}-]{1,180}", args.kwargs["basis"])
    assert "sensitive" not in str(args.kwargs)
    personal.side_effect = ContextureError("authz.denied", "private", status_code=403)
    assert (await client.get(url("/users"))).status_code == 403
    assert record.call_args.kwargs["outcome"] == "denied"
    get.assert_awaited_once()


async def test_public_denial_before_handler(local: LocalClient) -> None:
    from contexture_bff.api.members import build_runtime

    record = Mock()
    runtime = build_runtime(
        personal=AsyncMock(), get=AsyncMock(), audit_operation=record, timeout=3
    )
    local.app.state.services.members = runtime
    assert (await local.get(url("/users"), headers={"X-User": "admin"})).status_code == 401
    record.assert_called_once()
    assert record.call_args.args[0] is None
    assert record.call_args.kwargs["outcome"] == "denied"
    assert record.call_args.kwargs["token_source"] == "unknown"


async def test_invalid_session_target_is_audited(session: tuple[LocalClient, Any]) -> None:
    from contexture_bff.api.members import build_runtime

    client, _ = session
    record = Mock()
    client.app.state.services.members = build_runtime(
        personal=AsyncMock(), get=AsyncMock(), audit_operation=record, timeout=3
    )
    assert (await client.get(PREFIX + "/users/private-name")).status_code == 422
    record.assert_called_once()
    assert record.call_args.kwargs["outcome"] == "failed"
    assert "private-name" not in str(record.call_args.kwargs)


async def test_missing_budget_no_calls(session: tuple[LocalClient, Any]) -> None:
    client, rt = session
    rt.timeout = None
    r = await client.get(url("/teams"))
    assert r.status_code == 503 and r.json()["code"] == "members.not_configured"
    rt.personal.assert_not_awaited()
    rt.read.assert_not_awaited()
    rt.audit.assert_awaited_once()


async def test_budget_cancels_slow_read(
    session: tuple[LocalClient, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    import asyncio

    client, rt = session
    loop = asyncio.get_running_loop()
    clock = loop.time
    started = asyncio.Event()
    stopped = asyncio.Event()

    async def slow(*args: Any) -> None:
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            stopped.set()

    rt.read.side_effect = slow
    rt.timeout = 0.1
    # 准入阶段不消耗虚拟时间。读取挂起后推进时钟，由真实 timeout_at 取消请求。
    with monkeypatch.context() as patch:
        start = clock()
        patch.setattr(loop, "time", lambda: start)
        async with asyncio.TaskGroup() as tasks:
            request = tasks.create_task(client.get(url("/users")))
            ready = tasks.create_task(started.wait())
            await asyncio.wait((request, ready), return_when=asyncio.FIRST_COMPLETED)
            assert started.is_set() and not request.done()
            patch.setattr(loop, "time", lambda: clock() + rt.timeout)
            response = await asyncio.wait_for(request, timeout=5)

    assert stopped.is_set()
    assert response.status_code == 504
    assert response.json()["code"] == "members.timeout"
    rt.audit.assert_awaited_once()
    assert rt.audit.await_args.args[1]["status"] == 504


async def test_no_invalid_projection(session: tuple[LocalClient, Any]) -> None:
    client, rt = session
    rt.read.return_value = {"items": [{"user": dict(USER, displayName=None)}]}
    response = await client.get(url("/users"))
    assert response.status_code == 502 or "displayName" not in response.json()["items"][0]["user"]


@pytest.mark.parametrize("path", CASES)
async def test_disconnect_cancels_read(
    session: tuple[LocalClient, Any], monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    import asyncio

    from fastapi import Request

    from contexture_bff.api import members

    client, rt = session
    started = asyncio.Event()
    stopped = asyncio.Event()
    extra = Mock()

    async def receive() -> dict[str, Any]:
        await started.wait()
        return {"type": "http.disconnect"}

    async def install(request: Request) -> Any:
        monkeypatch.setattr(request, "_receive", receive)
        return await session_row(request)

    async def slow(*args: Any) -> Any:
        started.set()
        try:
            await asyncio.sleep(0.15)
            extra()
            return {"items": []}
        finally:
            stopped.set()

    monkeypatch.setattr(members, "session_row", install)
    rt.read.side_effect = slow
    response = await client.get(url(path))
    assert stopped.is_set()
    extra.assert_not_called()
    assert response.status_code == 504
    rt.audit.assert_awaited_once()


async def test_expired_trusted_deadline_stops_before_personal(
    session: tuple[LocalClient, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    import asyncio

    from fastapi import Request

    from contexture_bff.api import members

    client, rt = session

    async def install(request: Request) -> Any:
        request.state.member_deadline = asyncio.get_running_loop().time() - 1
        return await session_row(request)

    monkeypatch.setattr(members, "session_row", install)
    rt.read.return_value = {"items": []}
    r = await client.get(url("/users"), headers={"X-Deadline": "999999999"})
    assert r.status_code == 504
    rt.personal.assert_not_awaited()


@pytest.mark.parametrize("path", CASES)
async def test_member_operation_failures(session: tuple[LocalClient, Any], path: str) -> None:
    client, rt = session
    endpoint = url(path)
    sep = "&" if "?" in endpoint else "?"
    invalid = await client.get(endpoint + sep + "actor=admin")
    assert invalid.status_code == 422
    jsonschema.validate(invalid.json(), ERROR)
    rt.read.assert_not_awaited()
    op = SPEC["paths"][PREFIX + path]["get"]["operationId"]
    for code, status in [
        ("auth.om_forbidden", 403),
        ("upstream.not_found", 404),
        ("members.changed", 409),
        ("upstream.unavailable", 502),
        ("members.access_unknown", 503),
        ("members.not_configured", 503),
        ("members.unavailable", 503),
        ("members.timeout", 504),
    ]:
        if status == 409 and not op.startswith("list"):
            continue
        rt.read.side_effect = ContextureError(code, "private candidate", status_code=status)
        result = await client.get(endpoint + (sep + "after=stale" if status == 409 else ""))
        assert result.status_code == status
        assert result.json()["code"] == code and "private candidate" not in result.text
        jsonschema.validate(result.json(), ERROR)
        assert rt.read.await_args.args[1] == op


def test_parameter_schemas() -> None:
    params = SPEC["components"]["parameters"]
    assert params["MemberLimit"]["schema"] == {
        "type": "integer",
        "default": 20,
        "minimum": 1,
        "maximum": 100,
    }
    assert params["MemberAfter"]["schema"] == {
        "type": "string",
        "pattern": "^[A-Za-z0-9_-]+$",
        "minLength": 1,
        "maxLength": 512,
    }
    for key in ("MemberParent", "MemberPath", "MemberLocate"):
        item = params[key]
        assert item["style"] == "form" and item["explode"] is False
        assert item["required"] is (key == "MemberPath")
        assert item["schema"] == {
            "type": "array",
            "uniqueItems": True,
            "minItems": 1,
            "items": {"type": "string", "format": "uuid"},
        }
    for key in ("MemberUserId", "MemberTeamId", "MemberAssetId"):
        item = params[key]
        assert item["in"] == "path" and item["required"] is True
        assert item["schema"] == {"type": "string", "format": "uuid"}


async def test_deadline_spans_all_user_pages(session: tuple[LocalClient, Any]) -> None:
    import asyncio

    from contexture_bff.api.members import build_runtime

    client, _ = session
    attempts: list[str | None] = []

    async def get(ctx: RequestContext, path: str, params: dict[str, Any]) -> Any:
        attempts.append(params.get("after"))
        if len(attempts) == 1:
            return {"data": [], "paging": {"after": "second"}}
        await asyncio.Event().wait()

    client.app.state.services.members = build_runtime(
        personal=AsyncMock(return_value={"isAdmin": True}),
        get=get,
        audit_operation=Mock(),
        timeout=0.1,
    )
    r = await asyncio.wait_for(client.get(url("/users")), timeout=4)
    assert r.status_code == 504 and attempts == [None, "second"]


async def test_wire_query_and_detail_projection(session: tuple[LocalClient, Any]) -> None:
    client, rt = session
    rt.read.return_value = {"items": [{"user": USER}], "next": "Ab_1"}
    response = await client.get(url("/users"), params={"limit": 1, "q": " 甲 "})
    assert response.json() == rt.read.return_value
    assert rt.read.await_args.args[2] == {"limit": 1, "q": " 甲 ", "after": None}
    assert (await client.get(PREFIX + "/users/bad-id")).status_code == 422
    rt.read.return_value = {**CASES["/users/{userId}"], "user": dict(USER, email="private")}
    invalid = await client.get(url("/users/{userId}"))
    assert invalid.status_code == 502 and "private" not in invalid.text
    for path in (
        "/teams/{teamId}/users",
        "/teams/{teamId}/assets",
        "/teams/{teamId}/assets/{assetId}",
    ):
        assert (await client.get(url(path).split("?")[0])).status_code == 422


@pytest.mark.parametrize("conflict", ["bearer", "user", "tenant"])
async def test_common_settings_admission(session: tuple[LocalClient, Any], conflict: str) -> None:
    from dataclasses import replace

    client, rt = session
    if conflict == "user":
        records = client.app.state.services.sessions.sessions
        records["local"] = replace(records["local"], user_id="other")
    if conflict == "tenant":

        async def other_context() -> RequestContext:
            return replace(user_context(), tenant_id="other")

        client.app.dependency_overrides[current_context] = other_context
    rt.read.return_value = {"items": []}
    r = await client.get(
        url("/users"), headers={"Authorization": "Bearer wrong"} if conflict == "bearer" else {}
    )
    assert r.status_code == 403
    rt.personal.assert_not_awaited()
    rt.admission_audit.assert_called_once()
    assert rt.admission_audit.call_args.kwargs["outcome"] == "denied"


@pytest.mark.parametrize("second", ["visible", "hidden", "unknown", "missing"])
async def test_joint_runtime(
    session: tuple[LocalClient, Any], second: str, caplog: pytest.LogCaptureFixture
) -> None:
    import json
    import logging
    from dataclasses import replace
    from pathlib import Path
    from uuid import UUID

    import httpx

    from contexture_bff.adapters.om_client import OmClient
    from contexture_bff.api.members import create_runtime
    from contexture_bff.audit import AUDIT_LOGGER

    client, _ = session
    svc = client.app.state.services
    records = svc.sessions.sessions
    records["local"] = replace(records["local"], domain_fqn="D")
    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    own, first, other, group = [str(UUID(int=i)) for i in range(20, 24)]
    p = {"type": "persona", "id": first, "name": "fixed", "displayName": "重名"}
    team = {
        "id": group,
        "name": "G",
        "type": "team",
        "teamType": "Group",
        "defaultPersona": p,
        "defaultRoles": [],
    }
    user = {
        **USER,
        "isBot": False,
        "teams": [team],
        "personas": [p],
        "inheritedPersonas": [p],
        "roles": [],
        "inheritedRoles": [],
    }
    calls: list[str] = []
    denied: set[str] = set()

    def reply(req: httpx.Request) -> httpx.Response:
        path = req.url.path.removeprefix("/api/v1")
        calls.append(path)
        assert req.method == "GET" and req.headers["authorization"] == "Bearer delegated"
        assert "domain" not in req.url.params
        if path == "/users/loggedInUser":
            data = {"name": "user1", "id": own, "isAdmin": False}
        elif path.startswith("/permissions/"):
            resource = path.split("/")[2]
            if path.endswith(other) and second == "unknown":
                return httpx.Response(503, json={})
            access = (
                "deny"
                if path in denied or (path.endswith(other) and second == "hidden")
                else "allow"
            )
            data = {
                "resource": resource,
                "permissions": [{"operation": "ViewAll", "access": access}],
            }
        elif path == "/personas":
            assert "fields" not in req.url.params
            data = (
                {"data": [dict(p, id=other, name="other")], "paging": {"total": 2}}
                if "after" in req.url.params
                else {
                    "data": [p],
                    "paging": {"total": 2, **({} if second == "missing" else {"after": "cursor"})},
                }
            )
        elif path == "/teams":
            assert req.url.params["parentTeam"] == "Organization"
            data = {"data": [team], "paging": {}}
        elif path == "/teams/" + group:
            data = team
        elif path == "/users":
            assert req.url.params["isBot"] == "false"
            if "team" in req.url.params:
                assert req.url.params["team"] == "G"
            data = {"data": [user], "paging": {}}
        else:
            assert path == "/users/" + ID
            data = user
        return httpx.Response(200, json=data)

    async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as http:
        exchanger = Mock(exchange=AsyncMock(return_value="delegated"))
        om = OmClient(om_url="https://om.invalid", exchanger=exchanger, http=http)
        svc.members = create_runtime(om)
        assert (await client.get(url("/users"))).status_code == 503 and not calls
        # 让联合 Services 的组合点注入 047 可见性，不在测试中代填入口结果。
        svc = replace(svc, shell=Mock(om=om), members=create_runtime(om, timeout=5))
        client.app.state.services = svc
        entry = await client.get("/bff/v1/settings/access")
        assert entry.status_code == 200
        assert entry.json()["members"] == entry.json()["memberUsers"] == "visible"
        r = await client.get(url("/users/{userId}"))
        assert r.status_code == 200, r.text
        block = r.json()["personas"]
        if second in ("unknown", "missing"):
            assert block == {"state": "unavailable"}
        else:
            expected = dict(p, disambiguate=second == "visible")
            assert block["value"]["direct"] == [expected]
            assert block["value"]["inherited"][0]["persona"] == expected
            assert block["value"]["inherited"][0]["sources"][0]["id"] == group
        assert (await client.get(PREFIX + "/users?q=private-query")).json() == {"items": []}
        route = PREFIX + "/teams/" + group
        assert (await client.get(route + "/users?path=" + group)).json()["items"][0]["user"][
            "id"
        ] == ID
        denied.add("/permissions/user")
        before = len(calls)
        assert (await client.get(route + "/users?path=" + group)).status_code == 403
        assert (await client.get(route)).status_code == 200
        after = (await client.get("/bff/v1/settings/access")).json()
        assert after["members"] == after["memberTeams"] == "visible"
        assert after["memberUsers"] == "denied"
        assert "/users" not in calls[before:]
        assert (await client.get(route + "/assets?path=" + group)).status_code == 503
        assert "/search/query" not in calls
    schema = json.loads(
        (Path(__file__).resolve().parents[4] / "contracts/schemas/audit-event.json").read_text()
    )
    events = [json.loads(r.getMessage()) for r in caplog.records if r.name == AUDIT_LOGGER]
    assert all("private-query" not in str(e) and "delegated" not in str(e) for e in events)
    own_events = [e for e in events if e["result_summary"]["caller"] == "members"]
    assert {e["result_summary"]["outcome"] for e in own_events} == {"failed", "completed", "denied"}
    for event in own_events:
        summary = event["result_summary"]
        if summary["outcome"] == "completed":
            expected_rows = 0 if event["resource"]["ref"] == "listMemberUsers" else 1
            assert summary["row_count"] == expected_rows
        else:
            assert "row_count" not in summary
        jsonschema.validate(event, schema)
        assert event["resource"]["ref"] != "redacted"
        assert event["user_id"] == user_context().user_id and event["policy_refs"]
        assert event["tenant_id"] == user_context().tenant_id
        assert event["agent_id"] == user_context().agent_id
        assert event["token_id"] == user_context().token_id
        assert event["trace_id"] and user_context().token not in str(event)
        assert event["result_summary"]["token_source"] == "session"
        assert event["action"] in ("read", "authz_deny")


async def test_no_runtime_still_audits_refusals(
    local: LocalClient, caplog: pytest.LogCaptureFixture
) -> None:
    import json
    import logging

    from contexture_bff.audit import AUDIT_LOGGER

    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    local.app.state.services.members = None
    assert (await local.get(url("/users") + "?q=hidden-input")).status_code == 401
    records = [json.loads(r.getMessage()) for r in caplog.records if r.name == AUDIT_LOGGER]
    assert len(records) == 1
    assert records[0]["action"] == "authz_deny"
    assert records[0]["user_id"] is None
    assert "hidden-input" not in str(records)


async def test_member_telemetry(session: tuple[LocalClient, Any], spans: Any) -> None:
    client, rt = session
    rt.read.return_value = CASES["/users"]
    r = await client.get(url("/users") + "?q=hidden-input")
    assert r.status_code == 200
    finished = spans.get_finished_spans()
    assert finished
    assert all("hidden-input" not in str(s.attributes) for s in finished)
    read = [s for s in finished if s.name == "members.read"]
    assert len(read) == 1
    assert read[0].attributes["operation"] == "listMemberUsers"
    assert read[0].attributes["rows"] == 1
    assert read[0].attributes["status"] == 200
    assert "甲" not in str(read[0].attributes)


async def test_asset_unknown_cannot_coexist_with_results(session: tuple[LocalClient, Any]) -> None:
    client, rt = session
    rt.read.return_value = {"state": "unverified", "items": []}
    r = await client.get(url("/teams/{teamId}/assets"))
    assert r.status_code == 502
    assert "items" not in r.json()
    rt.access.return_value = {"memberUsers": "visible", "memberTeams": "denied"}
    rt.read.reset_mock()
    for path in ["/teams/{teamId}/assets", "/teams/{teamId}/assets/{assetId}"]:
        assert (await client.get(url(path))).status_code == 403
    rt.read.assert_not_awaited()


def test_merged_contract_keeps_members_read_only() -> None:
    from pathlib import Path

    import yaml

    source = Path(__file__).resolve().parents[4]
    draft = yaml.safe_load((source / "specs/047-members/contracts/members.yaml").read_text())
    merged = {p: v for p, v in SPEC["paths"].items() if p.startswith(PREFIX + "/")}
    assert len(merged) == 8
    assert set(merged) == {PREFIX + path for path in CASES}
    assert merged == draft["paths"]
    for operations in merged.values():
        assert set(operations) == {"get"}
        assert operations["get"]["security"] == [{"session": []}]
    for section, entries in draft["components"].items():
        for name, component in entries.items():
            if section == "schemas" and name == "MemberError":
                # 独立契约和正式契约的外部错误引用相对路径不同。
                continue
            assert component == SPEC["components"][section][name], name


@pytest.mark.parametrize("verified", [False, True])
async def test_only_confirmed_empty_is_audited_as_zero(
    session: tuple[LocalClient, Any], spans: Any, verified: bool
) -> None:
    from dataclasses import replace

    from contexture_bff.api.members import build_runtime

    client, rt = session
    audit = Mock()
    actual = build_runtime(personal=rt.personal, get=AsyncMock(), audit_operation=audit, timeout=3)
    client.app.state.services.members = replace(actual, access=rt.access, read=rt.read)
    rt.read.return_value = {"state": "ready", "items": []} if verified else {"state": "unverified"}
    r = await client.get(url("/teams/{teamId}/assets"))
    assert r.status_code == 200
    assert audit.call_args.kwargs["outcome"] == ("completed" if verified else "unverified")
    span = next(s for s in spans.get_finished_spans() if s.name == "members.read")
    assert span.attributes.get("rows") == (0 if verified else None)
    assert span.attributes["unverified"] is (not verified)


async def test_budget_includes_stalled_session(
    session: tuple[LocalClient, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    import asyncio

    from contexture_bff.api import members

    client, rt = session
    rt.timeout = 0.1

    async def stuck(request: Any) -> None:
        await asyncio.sleep(0.5)

    monkeypatch.setattr(members, "session_row", stuck)
    response = await client.get(url("/users"))
    assert response.status_code == 504
    assert response.json()["code"] == "members.timeout"
    rt.personal.assert_not_awaited()
    rt.admission_audit.assert_called_once()


async def test_elapsed_budget_stops_synchronous_replay(
    session: tuple[LocalClient, Any], spans: Any
) -> None:
    import time

    from contexture_bff.api.members import build_runtime

    client, _ = session
    calls: list[str] = []

    async def get(ctx: RequestContext, path: str, params: dict[str, Any]) -> Any:
        calls.append(path)
        if len(calls) == 1:
            # 模拟解析已到达的响应占满时限，事件循环还未执行取消回调。
            time.sleep(0.15)
            return {"data": [], "paging": {"after": "last"}}
        return {"data": [], "paging": {}}

    client.app.state.services.members = build_runtime(
        personal=AsyncMock(return_value={"isAdmin": True}),
        get=get,
        audit_operation=Mock(),
        timeout=0.1,
    )
    response = await client.get(url("/users"))
    assert calls == ["/users"]
    assert response.status_code == 504
    span = next(s for s in spans.get_finished_spans() if s.name == "members.read")
    assert span.attributes["status"] == 504
    assert span.attributes["budget.source"] == "runtime"
    assert span.attributes["upstream.calls"] == 1


@pytest.mark.parametrize("status", [200, 403, 503])
async def test_safe_read_metrics(
    session: tuple[LocalClient, Any],
    status: int,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import logging

    from opentelemetry import metrics
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import InMemoryMetricReader

    client, rt = session
    reader = InMemoryMetricReader()
    provider = MeterProvider(metric_readers=[reader], shutdown_on_exit=False)
    monkeypatch.setattr(metrics, "get_meter", provider.get_meter)
    caplog.set_level(logging.INFO, logger="contexture_bff.api.members")
    rt.read.return_value = CASES["/users"]
    if status != 200:
        rt.access.return_value = {"memberUsers": "denied" if status == 403 else "unknown"}
    try:
        response = await client.get(url("/users") + "?q=private-text")
        assert response.status_code == status
        data = reader.get_metrics_data()
        assert data
        values: dict[str, list[Any]] = {
            m.name: list(m.data.data_points)
            for resource in data.resource_metrics
            for scope in resource.scope_metrics
            for m in scope.metrics
            if m.name.startswith("members.")
        }
        expected = {"operation": "listMemberUsers", "status": status, "unverified": False}
        for name in ("members.duration", "members.upstream.calls"):
            assert len(values[name]) == 1 and values[name][0].attributes == expected
        assert values["members.duration"][0].sum >= 0
        logs = [r for r in caplog.records if r.name == "contexture_bff.api.members"]
        assert len(logs) == 1 and vars(logs[0])["status"] == status
        assert vars(logs[0])["rows"] == (1 if status == 200 else None)
        assert vars(logs[0])["trace_id"] == rt.audit.await_args.args[1]["trace_id"]
        assert all(
            word not in str([vars(logs[0]), values])
            for word in ("private-text", "甲", user_context().token)
        )
    finally:
        provider.shutdown()


async def test_members_and_adjacent_public_routes(local: LocalClient) -> None:
    """核对联合装配，不请求其他分区的业务数据。"""
    from pathlib import Path

    generated = (Path(__file__).resolve().parents[4] / "packages/ts-api/src/bff.d.ts").read_text()
    paths = local.app.openapi()["paths"]
    assert {p for p in paths if p.startswith(PREFIX + "/")} == {PREFIX + p for p in CASES}
    for path, operations in SPEC["paths"].items():
        if not path.startswith((PREFIX + "/", "/bff/v1/shell/", "/bff/v1/assets/")):
            continue
        # 042 使用 Python 路径参数名，实际 URL 位置与公开契约一致。
        mounted = path.replace("{personaId}", "{persona_id}")
        assert mounted in paths
        block = generated.split(f'    "{path}": {{', 1)[1].split("\n    };", 1)[0]
        methods = set(operations).intersection({"get", "put", "patch", "post", "delete"})
        assert set(paths[mounted]) == methods
        for method in methods:
            op = operations[method]["operationId"]
            assert f'{method}: operations["{op}"]' in block
            if path.startswith(PREFIX + "/"):
                assert method == "get" and paths[path][method]["operationId"] == op


@pytest.mark.parametrize("path", CASES)
async def test_route_deadline_and_revocation(
    session: tuple[LocalClient, Any], path: str, spans: Any
) -> None:
    import asyncio

    client, rt = session
    rt.timeout = None
    rt.read.return_value = CASES[path]
    req = url(path)
    spoof = {"X-Deadline": "999999999", "X-Request-Timeout": "60"}
    absent = await client.get(req, headers=spoof)
    assert absent.status_code == 503 and absent.json()["code"] == "members.not_configured"
    rt.personal.assert_not_awaited()
    state = client.app.state
    state.member_deadline = asyncio.get_running_loop().time() + 15

    # ASGITransport does not copy lifespan state. Inject as trusted ASGI middleware.
    async def ingress(scope: Any, receive: Any, send: Any) -> None:
        scope.setdefault("state", {})["member_deadline"] = state.member_deadline
        await client.app(scope, receive, send)

    async with AsyncClient(
        transport=ASGITransport(app=ingress), base_url=client.base_url, cookies=client.cookies
    ) as incoming:
        assert (await incoming.get(req)).status_code == 200
        span = [s for s in spans.get_finished_spans() if s.name == "members.read"][-1]
        assert span.attributes["budget.source"] == "ingress"
        rt.access.return_value = {"memberUsers": "denied", "memberTeams": "denied"}
        assert (await incoming.get(req)).status_code == 403
        state.member_deadline = asyncio.get_running_loop().time() - 1
        assert (await incoming.get(req, headers=spoof)).status_code == 504
        rt.read.assert_awaited_once()
        assert rt.audit.await_count + rt.admission_audit.call_count == 4


@pytest.mark.parametrize("bad", [True, "30", float("inf"), float("nan")])
async def test_invalid_runtime_budget_is_not_authority(
    session: tuple[LocalClient, Any], bad: Any
) -> None:
    client, rt = session
    rt.timeout = bad
    rt.read.return_value = CASES["/users"]
    response = await client.get(url("/users"))
    assert response.status_code == 503 and response.json()["code"] == "members.not_configured"
    rt.personal.assert_not_awaited()
    rt.audit.assert_awaited_once()


@pytest.mark.parametrize("path", CASES)
async def test_admission_uses_same_503_boundary(
    session: tuple[LocalClient, Any], path: str
) -> None:
    client, rt = session

    async def cannot_confirm() -> RequestContext:
        raise ContextureError("settings.access_unknown", "sensitive-admission", status_code=503)

    client.app.dependency_overrides[current_context] = cannot_confirm
    response = await client.get(url(path))
    assert response.status_code == 503
    assert response.json()["code"] == "members.access_unknown"
    assert "sensitive-admission" not in response.text
    rt.admission_audit.assert_called_once()
    rt.read.assert_not_awaited()


@pytest.mark.parametrize("path", CASES)
async def test_formal_audit_across_routes(
    session: tuple[LocalClient, Any], path: str, caplog: pytest.LogCaptureFixture
) -> None:
    import json
    import logging
    from dataclasses import replace

    from contexture_bff.api.members import build_runtime
    from contexture_bff.audit import AUDIT_LOGGER, audit_operation

    client, rt = session
    # 包装公共回调后仍应按正式契约传递行数，不依赖包装器公开参数名。
    sink = Mock(wraps=audit_operation)
    runtime = build_runtime(personal=rt.personal, get=AsyncMock(), audit_operation=sink, timeout=5)
    client.app.state.services.members = replace(runtime, access=rt.access, read=rt.read)
    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    rt.read.return_value = CASES[path]
    route = url(path)
    accepted = await client.get(route)
    assert accepted.status_code == 200
    rt.access.return_value = {"memberUsers": "denied", "memberTeams": "denied"}
    denied = await client.get(route)
    assert denied.status_code == 403
    rt.read.assert_awaited_once()
    events = [json.loads(r.message) for r in caplog.records if r.name == AUDIT_LOGGER]
    assert len(events) == 2
    operation = SPEC["paths"][PREFIX + path]["get"]["operationId"]
    assert "no-store" in accepted.headers["cache-control"]
    assert "甲" not in denied.text and user_context().token not in denied.text
    for event in events:
        assert event["resource"]["ref"] == "/".join([operation, *([ID] * path.count("{"))])
        assert event["result_summary"]["caller"] == "members"
        assert event["result_summary"]["token_source"] == "session"
        assert "甲" not in str(event) and user_context().token not in str(event)
    assert events[1]["action"] == "authz_deny" and events[1]["decision"] == "deny"
    assert "row_count" not in events[1]["result_summary"]
    assert events[0]["action"] == "read"
    summary = events[0]["result_summary"]
    if accepted.json().get("state") == "unverified":
        assert summary["outcome"] == "unverified" and "row_count" not in summary
    else:
        assert summary["row_count"] == len(accepted.json().get("items", [None]))


@pytest.mark.parametrize("path", CASES)
async def test_admission_limit_survives_session_refresh(
    session: tuple[LocalClient, Any], path: str, spans: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    import asyncio

    from fastapi import Request

    from contexture_bff.api import members

    client, rt = session
    rt.read.return_value = CASES[path]

    loop = asyncio.get_running_loop()
    start = float(int(loop.time()))
    now = start
    cutoff = start + 2

    async def ingress(scope: Any, receive: Any, send: Any) -> None:
        scope.setdefault("state", {})["member_deadline"] = cutoff
        await client.app(scope, receive, send)

    async def refresh(request: Request) -> Any:
        nonlocal now
        assert request.state.member_admission.when() == cutoff
        now = start + 0.5
        request.state.member_deadline = now + 10
        return await session_row(request)

    # 只测会话刷新前后是否沿用同一个绝对截止点，不把调度耗时算进夹具。
    async with AsyncClient(
        transport=ASGITransport(app=ingress), base_url=client.base_url, cookies=client.cookies
    ) as incoming:
        with monkeypatch.context() as patch:
            patch.setattr(loop, "time", lambda: now)
            patch.setattr(members, "session_row", refresh)
            response = await incoming.get(url(path))
    assert now == start + 0.5
    assert response.status_code == 200
    rt.read.assert_awaited_once()
    span = [s for s in spans.get_finished_spans() if s.name == "members.read"][-1]
    assert span.attributes["budget.source"] == "ingress"
    assert span.attributes["budget.seconds"] == cutoff - start


async def test_services_default_requires_trusted_budget(session: tuple[LocalClient, Any]) -> None:
    from dataclasses import replace

    client, _ = session
    om = Mock(request=AsyncMock())
    svc = replace(
        client.app.state.services, shell=Mock(om=om), members=None, member_visibility=None
    )
    svc.bind_settings_reads()
    client.app.state.services = svc
    assert svc.members is not None and svc.members.timeout is None
    for path in CASES:
        reply = await client.get(
            url(path), headers={"X-Deadline": "999999999", "X-Request-Timeout": "30"}
        )
        assert reply.status_code == 503 and reply.json()["code"] == "members.not_configured"
    om.request.assert_not_awaited()

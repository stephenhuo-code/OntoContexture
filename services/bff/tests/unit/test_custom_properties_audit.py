"""045 依赖只在测试内替换，校验 049 传递的审计字段与授权边界。"""

from unittest.mock import AsyncMock, Mock

import pytest
from custom_properties_helpers import TYPE, USER, item, permissions, property_client

from contexture_bff import audit
from contexture_bff.adapters.om_client import OmClient
from contexture_bff.api import deps
from contexture_core.errors import ContextureError

ROOT = "/bff/v1/custom-properties"


async def test_reject_mixed_identity() -> None:
    response = await property_client(shared=True).get(
        ROOT + "/me/values", headers={"Authorization": "Bearer fake"}
    )
    assert response.status_code == 403


async def test_shared_access_and_audit(monkeypatch: pytest.MonkeyPatch) -> None:
    record = Mock()
    access = AsyncMock()
    access.require_personal.return_value = {"id": USER}
    access.resolve_access.return_value = {"properties": "visible"}
    monkeypatch.setattr(audit, "audit_operation", record, raising=False)
    monkeypatch.setattr(deps, "settings_access", Mock(return_value=access), raising=False)
    data = {"name": "user", "id": TYPE, "customProperties": [item()]}
    perm = permissions("user", ViewCustomFields="allow", EditCustomFields="allow")
    read = AsyncMock(
        side_effect=[
            [item()],
            data,
            permissions("type", Create="allow"),
            perm,
            data,
            {"id": USER, "extension": {"a.b": "private"}},
        ]
    )
    monkeypatch.setattr(OmClient, "request", read)
    client = property_client(shared=True)
    assert (await client.get(ROOT + "/creation/glossary")).status_code == 200
    access.resolve_access.assert_not_awaited()
    access.require_personal.assert_not_awaited()
    assert (await client.get(ROOT + "/definitions/user")).status_code == 200
    access.resolve_access.assert_awaited_once()
    assert (
        await client.patch(
            ROOT + "/me/values", json={"revision": "secretRev", "value": "private", "name": "a.b"}
        )
    ).status_code == 503
    access.require_personal.assert_awaited_once()
    access.resolve_access.return_value = {"properties": "denied"}
    assert (await client.get(ROOT + "/definitions/user")).status_code == 403
    access.resolve_access.return_value = {"properties": "unknown"}
    assert (await client.get(ROOT + "/definitions/user")).status_code == 503
    assert read.await_count == 6
    assert all(c.args[1] == "GET" for c in read.await_args_list)
    assert [(c.kwargs["action"], c.kwargs["outcome"]) for c in record.call_args_list] == [
        ("read", "completed"),
        ("read", "completed"),
        ("write", "failed"),
        ("read", "denied"),
        ("read", "failed"),
    ]
    for call in record.call_args_list:
        ctx = call.args[0]
        assert ctx.user_id == "user-1-id" and ctx.tenant_id == "local"
        assert ctx.trace_id and call.kwargs["token_source"] == "session"
        assert all(call.kwargs[k] for k in ("basis", "caller", "target"))
        assert all(s not in str(call.kwargs) for s in ("private", "secretRev", "access-token"))


async def test_missing_audit_stops_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    read = AsyncMock(return_value=[])
    monkeypatch.setattr(OmClient, "request", read)
    monkeypatch.setattr(audit, "audit_operation", None, raising=False)
    monkeypatch.setattr(deps, "settings_access", Mock(), raising=False)
    assert (await property_client(shared=True).get(ROOT + "/creation/glossary")).status_code == 503
    read.assert_not_awaited()


async def test_audit_denied_and_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    record = Mock()
    monkeypatch.setattr(audit, "audit_operation", record, raising=False)
    read = AsyncMock(side_effect=ContextureError("auth.om_forbidden", "secret", status_code=403))
    monkeypatch.setattr(OmClient, "request", read)
    assert (await property_client(cookie=False).get(ROOT + "/creation/glossary")).status_code == 401
    response = await property_client(shared=True).get(ROOT + "/creation/glossary")
    assert response.status_code == 403 and "secret" not in response.text
    assert [c.kwargs["outcome"] for c in record.call_args_list] == ["denied", "denied"]


async def test_no_injection_can_skip_audit(monkeypatch: pytest.MonkeyPatch) -> None:
    from custom_properties_helpers import configured

    client, read, _ = configured(monkeypatch, [item()])
    monkeypatch.setattr(audit, "audit_operation", None, raising=False)
    response = await client.get(ROOT + "/creation/glossary")
    assert response.status_code == 503
    read.assert_not_awaited()


@pytest.mark.parametrize("case", ["read", "deny", "conflict", "unavailable"])
async def test_schema_and_measurements(case: str, caplog: pytest.LogCaptureFixture) -> None:
    import json
    import logging
    from pathlib import Path

    from jsonschema import Draft202012Validator

    from contexture_bff.app.custom_properties import CustomProperties

    caplog.set_level(logging.INFO, logger="contexture_bff")
    om = AsyncMock(spec=OmClient)
    om.request.side_effect = [
        {"name": "user", "id": TYPE, "customProperties": [item()]},
        permissions("type", Create="deny" if case == "deny" else "allow"),
    ]
    async with property_client(service=CustomProperties(om, AsyncMock())) as client:
        path = ROOT + "/definitions/user"
        response = (
            await client.get(path)
            if case == "read"
            else await client.post(
                path,
                json={
                    "name": "a.b" if case == "conflict" else "new",
                    "fieldType": "string",
                    "description": "sensitive",
                    "revision": "privateRev",
                },
            )
        )
    assert (
        response.status_code
        == {"read": 200, "deny": 403, "conflict": 409, "unavailable": 503}[case]
    )
    (event,) = [
        json.loads(r.getMessage()) for r in caplog.records if r.name == "contexture_bff.audit"
    ]
    schema = Path(__file__).resolve().parents[4] / "contracts/schemas/audit-event.json"
    Draft202012Validator(json.loads(schema.read_text())).validate(event)
    assert event["action"] == {"read": "read", "deny": "authz_deny"}.get(case, "write")
    summary = event["result_summary"]
    assert summary["token_source"] == "session" and event["policy_refs"]
    (metric,) = [
        json.loads(r.getMessage())
        for r in caplog.records
        if r.name == "contexture_bff.custom_properties"
    ]
    assert metric["operation"] == summary["caller"] and metric["outcome"] == summary["outcome"]
    assert metric["trace_id"] == event["trace_id"]
    assert metric["upstream_ms"] >= 0 and metric["calls"] == 2 and metric["pages"] == 0
    assert metric["readback_ms"] is None
    assert not any(s in caplog.text for s in ("sensitive", "privateRev", "access-token", "a.b"))


async def test_request_scoped_real_access_rechecks_identity(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    import json
    import logging

    caplog.set_level(logging.INFO, logger="contexture_bff")
    read = AsyncMock(
        side_effect=[
            {"id": USER, "name": "user1", "isAdmin": True},
            permissions("user", ViewCustomFields="allow"),
            {"name": "user", "id": TYPE, "customProperties": [item()]},
            {"id": USER, "extension": {"a.b": "privateBody"}},
            {"id": USER, "name": "user1", "deleted": True},
            {"id": USER, "name": "user1", "isAdmin": True},
            permissions("user", ViewCustomFields="deny", ViewAll="allow"),
        ]
    )
    monkeypatch.setattr(OmClient, "request", read)
    async with property_client(shared=True) as client:
        path = ROOT + "/me/values"
        assert "privateBody" in (await client.get(path)).text
        for _ in range(2):
            response = await client.get(path)
            assert response.status_code == 403 and "privateBody" not in response.text
    assert [c.args[2] for c in read.await_args_list].count("/users/loggedInUser") == 3
    assert all(c.args[1] == "GET" for c in read.await_args_list)
    events = [json.loads(r.message) for r in caplog.records if r.name == "contexture_bff.audit"]
    assert [
        e["action"] for e in events if e["result_summary"]["caller"] == "getMyCustomPropertyValues"
    ] == ["read", "authz_deny", "authz_deny"]
    assert "privateBody" not in caplog.text


@pytest.mark.parametrize("category", ["user", "table", "glossaryTerm"])
async def test_catalog_audits_actual_category_permission(
    category: str, caplog: pytest.LogCaptureFixture
) -> None:
    import json
    import logging

    from contexture_bff.app.custom_properties import CustomProperties

    caplog.set_level(logging.INFO, logger="contexture_bff")
    om = AsyncMock(spec=OmClient)
    om.request.side_effect = [
        {"name": category, "id": TYPE, "customProperties": [item()]},
        permissions("type", Create="allow"),
    ]
    async with property_client(service=CustomProperties(om, AsyncMock())) as client:
        assert (await client.get(ROOT + "/definitions/" + category)).status_code == 200
    (event,) = [json.loads(r.message) for r in caplog.records if r.name == "contexture_bff.audit"]
    assert event["policy_refs"] == [category + ".ViewCustomFields"]
    assert event["resource"]["ref"] == f"type/{TYPE}/customProperties"


async def test_field_directory_pages_recorded_without_cursor(
    caplog: pytest.LogCaptureFixture,
) -> None:
    import json
    import logging

    from contexture_bff.adapters.om_custom_properties import PropertyReader
    from contexture_core.auth import RequestContext

    caplog.set_level(logging.INFO, logger="contexture_bff")
    om = AsyncMock(spec=OmClient)
    om.request.side_effect = [
        {
            "data": [{"id": USER, "name": "string", "category": "field"}],
            "paging": {"after": "privateCursor"},
        },
        {"data": [{"id": TYPE, "name": "integer", "category": "field"}], "paging": {}},
    ]

    async def probe(ctx: RequestContext, *args: object) -> None:
        await PropertyReader(om, ctx).field_types()
        raise ContextureError("om.conditional_write_unavailable", "不可写", status_code=503)

    service = AsyncMock()
    service.catalog.side_effect = probe
    async with property_client(service=service) as client:
        response = await client.post(
            ROOT + "/definitions/user",
            json={
                "name": "privateKey",
                "description": "privateDraft",
                "fieldType": "integer",
                "revision": "privateRev",
            },
        )
    assert response.status_code == 503
    (metric,) = [
        json.loads(r.message)
        for r in caplog.records
        if r.name == "contexture_bff.custom_properties"
    ]
    assert metric["pages"] == metric["calls"] == 2
    assert metric["upstream_ms"] >= 0 and metric["outcome"] == "failed"
    assert all(
        word not in caplog.text
        for word in ("privateCursor", "privateKey", "privateDraft", "privateRev")
    )


@pytest.mark.parametrize(
    "code,result",
    [
        ("upstream.rejected", "failed"),
        ("om.precondition_failed", "conflict"),
        ("properties.conflict", "conflict"),
        ("properties.name_conflict", "conflict"),
    ],
)
async def test_audit_409_basis(monkeypatch: pytest.MonkeyPatch, code: str, result: str) -> None:
    record = Mock()
    monkeypatch.setattr(audit, "audit_operation", record)
    service = AsyncMock()
    service.values.side_effect = ContextureError(code, "拒绝", status_code=409)
    async with property_client(service=service) as client:
        res = await client.patch(
            ROOT + "/me/values", json={"name": "a.b", "value": "2", "revision": "old"}
        )
    assert res.status_code == 409 and record.call_args.kwargs["outcome"] == result


@pytest.mark.parametrize("method", ["get", "patch"])
@pytest.mark.parametrize("case", ["fallback", "explicit", "denied", "hidden"])
async def test_actual_permission_basis(
    monkeypatch: pytest.MonkeyPatch, method: str, case: str
) -> None:
    from custom_properties_helpers import configured

    rules = {"ViewAll": "allow", "EditAll": "allow"}
    if case in ("explicit", "denied"):
        rules.update(ViewCustomFields="allow", EditCustomFields="allow")
        if case == "denied":
            rules["ViewCustomFields" if method == "get" else "EditCustomFields"] = "deny"
    if case == "hidden":
        rules["ViewCustomFields"] = "deny"
    client, requests, _ = configured(
        monkeypatch,
        permissions("user", **rules),
        {"name": "user", "id": TYPE, "customProperties": [item()]},
        {"id": USER, "extension": {}},
    )
    record = Mock()
    monkeypatch.setattr(audit, "audit_operation", record)
    async with client:
        response = await client.request(
            method,
            ROOT + "/me/values",
            json=None
            if method == "get"
            else {"revision": "draft", "name": "a.b", "value": "value"},
        )
    denied = case in ("denied", "hidden")
    assert response.status_code == (403 if denied else 200 if method == "get" else 503)
    assert requests.await_count == (1 if denied else 3)
    operation = "View" if method == "get" or case == "hidden" else "Edit"
    expected = operation + ("All" if case == "fallback" else "CustomFields")
    assert record.call_args.kwargs["basis"] == "user." + expected


@pytest.mark.parametrize("action", ["create", "edit", "value"])
async def test_unverified_success_is_never_returned(
    monkeypatch: pytest.MonkeyPatch, action: str
) -> None:
    service = AsyncMock()
    service.catalog.return_value = service.values.return_value = {
        "status": "completed",
        "message": "private",
    }
    record = Mock()
    monkeypatch.setattr(audit, "audit_operation", record)
    body = {"name": "a.b", "revision": "draft"}
    body.update({"value": "x"} if action == "value" else {"description": "x"})
    if action == "create":
        body["fieldType"] = "string"
    async with property_client(service=service) as client:
        res = await client.request(
            "post" if action == "create" else "patch",
            ROOT + ("/me/values" if action == "value" else "/definitions/table"),
            json=body,
        )
    assert res.status_code == 502 and res.json()["code"] == "properties.unconfirmed"
    assert "private" not in res.text and record.call_args.kwargs["outcome"] == "failed"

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

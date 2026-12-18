"""049 离线契约测试通过 ASGI 直接调用应用，不打开网络端口。"""

from typing import cast
from unittest.mock import AsyncMock, Mock

import pytest
from bff_fakes import user_context
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from om_fake import FakeOM
from shell_helpers import make_shell

from contexture_bff import audit
from contexture_bff.adapters.om_client import OmClient
from contexture_bff.api.deps import current_context
from contexture_core.auth import RequestContext


def property_client(
    *, cookie: bool = True, service: object = None, shared: bool = False
) -> AsyncClient:
    client, _ = make_shell(FakeOM(), cookie=cookie)

    async def current() -> RequestContext:
        return user_context()

    cast(FastAPI, client.app).dependency_overrides[current_context] = current
    cast(FastAPI, client.app).state.services.custom_properties = service
    if not shared:
        cast(FastAPI, client.app).state.services.shell = None
    return AsyncClient(
        transport=ASGITransport(app=cast(FastAPI, client.app)),
        base_url="http://testserver",
        cookies=dict(client.cookies),
    )


def item(name: str = "a.b", kind: str = "string") -> dict[str, object]:
    return {"name": name, "description": "说明", "propertyType": {"name": kind, "type": "type"}}


def permissions(resource: str, **rules: str) -> dict[str, object]:
    return {
        "resource": resource,
        "permissions": [{"operation": k, "access": v} for k, v in rules.items()],
    }


USER = "317779f1-a47c-4885-a205-3d49b53c70b1"
TYPE = "5323219b-c546-4639-aff7-0b91e87b00a8"


def configured(
    monkeypatch: pytest.MonkeyPatch, *responses: object
) -> tuple[AsyncClient, AsyncMock, AsyncMock]:
    from contexture_bff.app.custom_properties import CustomProperties

    monkeypatch.setattr(audit, "audit_operation", Mock(), raising=False)
    om = AsyncMock(spec=OmClient)
    om.request.side_effect = responses
    # 仅夹具提供 045 的个人资料与管理入口核权结果。
    personal = AsyncMock(return_value=USER)
    return property_client(service=CustomProperties(om, personal)), om.request, personal

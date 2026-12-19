"""联验 045 的受信版本与 049 控制。仅 MockTransport 收到 test，不改实体。"""

import json
from typing import Any
from uuid import UUID

import httpx
import pytest
from bff_fakes import user_context
from custom_properties_helpers import TYPE, USER
from sources_helpers import FakeExchanger

from contexture_bff.adapters import om_custom_properties as adapter
from contexture_bff.adapters.om_client import PERSONA_HEADER, OmClient, OmScope, current_om_scope
from contexture_core.errors import ContextureError


@pytest.mark.parametrize("op", ["edit", "append", "value"])
@pytest.mark.parametrize(
    "state", ["closed", "wrong_route", "foreign", "wildcard", "allowed", "invalid_version"]
)
async def test_bound_condition(monkeypatch: pytest.MonkeyPatch, op: Any, state: str) -> None:
    resource: Any = "user" if op == "value" else "type"
    uid = USER if op == "value" else TYPE
    path = ("/users/" if op == "value" else "/metadata/types/") + uid
    sent = []
    patch = [{"op": "test", "path": "/id", "value": uid}]

    def reply(r: httpx.Request) -> httpx.Response:
        sent.append(r.method)
        assert r.url.path == "/api/v1" + path and "domain" not in r.url.params
        assert r.headers[PERSONA_HEADER] == USER
        if r.method == "GET":
            return httpx.Response(
                200,
                json={
                    "id": uid,
                    "version": "1" if state == "invalid_version" else 1,
                    "customProperties": [],
                    "extension": {},
                },
                headers={"etag": '"other-projection"'},
            )
        assert r.headers["if-match"] == 'W/"1.0"' and json.loads(r.content) == patch
        return httpx.Response(412)

    token = current_om_scope.set(OmScope(persona_id=USER, domain_fqn="division"))
    try:
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as http:
            om = OmClient(om_url="https://om.invalid", exchanger=FakeExchanger(), http=http)
            reader = adapter.PropertyReader(om, user_context())
            _, tag = await reader.versioned(resource, UUID(uid))
            if state != "closed":
                approved = op if state != "wrong_route" else ("edit" if op != "edit" else "append")
                monkeypatch.setattr(adapter, "_VERIFIED_OPERATIONS", frozenset({approved}))
            if state == "foreign":
                reader = adapter.PropertyReader(om, user_context())
            candidate: Any = "*" if state == "wildcard" else tag
            with pytest.raises(ContextureError) as exc:
                await reader.conditional(op, UUID(uid), candidate, patch)
            if state == "allowed":
                assert exc.value.code == "om.precondition_failed" and sent == ["GET", "PATCH"]
            else:
                assert exc.value.code == "om.conditional_write_unavailable" and sent == ["GET"]
    finally:
        current_om_scope.reset(token)

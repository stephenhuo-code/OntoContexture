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


@pytest.mark.parametrize("value", [False, True], ids=["definition", "extension"])
@pytest.mark.parametrize(
    "case,expected",
    [
        ("closed", "om.conditional_write_unavailable"),
        ("same", "unchanged"),
        ("stale", "properties.conflict"),
        ("missing", "upstream.not_found"),
        ("revoked", "auth.om_forbidden"),
        ("category_denied", "auth.om_forbidden"),
        ("changed_id", "properties.conflict"),
        ("category_drift", "properties.conflict"),
        ("denied_readback", "auth.om_forbidden"),
        ("timeout", "properties.unconfirmed"),
        ("conflict", "properties.conflict"),
        ("ordinary", "upstream.rejected"),
        ("empty", "properties.unconfirmed"),
        ("pending", "pending_approval"),
        ("drift", "properties.unconfirmed"),
        ("no_version_step", "properties.unconfirmed"),
        ("changed", "completed"),
    ],
)
async def test_recheck_existing(
    monkeypatch: pytest.MonkeyPatch, value: bool, case: str, expected: str
) -> None:
    from custom_properties_helpers import item, permissions

    from contexture_bff.app import custom_properties as cp

    name = "A.b~/0"
    uid = USER if value else TYPE
    sent = []
    stage = "initial"
    readback = []

    def reply(r: httpx.Request) -> httpx.Response:
        path = r.url.path.removeprefix("/api/v1")
        if r.method == "PATCH":
            sent.append(path)
            assert r.headers["if-match"] == 'W/"1.0"'
            assert json.loads(r.content) == [{"op": "test", "path": "/id", "value": uid}]
            if case == "timeout":
                raise httpx.ReadTimeout("private")
            if case in ("conflict", "ordinary"):
                return httpx.Response(412 if case == "conflict" else 409, text="secret")
            if case == "empty":
                return httpx.Response(202)
            if case == "pending":
                return httpx.Response(202, headers={"X-OpenMetadata-Pending-Change": "request"})
            return httpx.Response(200, json={"id": uid})
        assert r.method == "GET"
        if sent:
            readback.append(path)
        denied = stage == "submit" and (case == "revoked" or (case == "denied_readback" and sent))
        current = "deny" if denied else "allow"
        version = 2 if sent and case != "no_version_step" else 1
        data = "fresh" if sent else "old"
        rows = [item(name) | {"description": "old" if value else data}, item("a.b~/0", "integer")]
        if stage == "submit" and case == "missing":
            rows.pop(0)
        if path == "/metadata/types/name/user":
            if case == "category_denied":
                return httpx.Response(403)
            return httpx.Response(
                200,
                json={
                    "id": USER if case == "changed_id" else TYPE,
                    "name": "user",
                    "customProperties": [] if case == "category_drift" else rows,
                },
            )
        if sent and case == "drift":
            rows[1]["description"] = "other"
        return httpx.Response(
            200,
            json={
                "/users/loggedInUser": {"id": USER, "name": "user1"},
                f"/permissions/user/{USER}": permissions(
                    "user", ViewAll="allow", EditAll="allow", EditCustomFields=current
                ),
                "/permissions/type": permissions("type", ViewBasic="allow"),
                f"/permissions/type/{TYPE}": permissions("type", Create="allow", EditAll=current),
                f"/metadata/types/{TYPE}": {
                    "id": TYPE,
                    "name": "user",
                    "version": 1 if value else version,
                    "customProperties": rows,
                },
                f"/users/{USER}": {
                    "id": USER,
                    "version": version,
                    "extension": {name: data, "a.b~/0": 9007199254740993},
                },
            }[path],
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as http:
        reader = adapter.PropertyReader(
            OmClient(om_url="https://om.invalid", exchanger=FakeExchanger(), http=http),
            user_context(),
        )
        base = await cp.edit_baseline(reader, "user", UUID(TYPE), UUID(USER) if value else None)
        stage = "submit"
        if case != "closed":
            monkeypatch.setattr(
                adapter, "_VERIFIED_OPERATIONS", frozenset({"value" if value else "edit"})
            )
        revision = "stale" if case == "stale" else base.revision
        text = " old " if case in ("same", "stale") else " fresh "
        draft = (
            cp.MyPropertyEdit(name=name, revision=revision, value=text)
            if value
            else cp.PropertyEdit(name=name, revision=revision, description=text)
        )

        def test_only(snapshot: cp.EditBaseline) -> list[dict[str, Any]]:
            assert snapshot.tag.entity_id == uid
            return [{"op": "test", "path": "/id", "value": uid}]

        try:
            result = await cp.check_and_submit(
                reader, "user", UUID(TYPE), UUID(USER), draft, test_only
            )
        except ContextureError as err:
            assert err.code == expected
            if case == "ordinary":
                assert err.status_code == 409
            if expected == "properties.unconfirmed":
                assert err.status_code == 502
        else:
            assert (result["status"] if result is not None else "unchanged") == expected
        assert len(sent) == int(
            case
            not in (
                "closed",
                "same",
                "stale",
                "missing",
                "revoked",
                "category_denied",
                "changed_id",
                "category_drift",
            )
        )
        if case in ("changed", "no_version_step", "drift", "denied_readback"):
            assert "/users/loggedInUser" in readback
        else:
            assert not readback

"""联合基线的真实资格、委托、审计及目录策略，传输只在内存中。"""

import json
import logging
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest
from bff_fakes import user_context
from custom_properties_helpers import TYPE, USER, item, permissions, property_client
from sources_helpers import FakeExchanger

from contexture_bff.adapters.om_client import PERSONA_HEADER, OmClient, OmScope, current_om_scope
from contexture_bff.adapters.om_custom_properties import PropertyReader
from contexture_bff.app import custom_properties
from contexture_core.errors import ContextureError

ROOT = "/bff/v1/custom-properties"


def transport(handler: Any) -> OmClient:
    return OmClient(
        om_url="https://om.invalid",
        exchanger=FakeExchanger(),
        http=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )


@pytest.mark.parametrize(
    "case,status",
    [
        ("ok", 200),
        ("wrong", 403),
        ("personal", 403),
        ("type", 403),
        ("unknown", 503),
        ("category", 403),
        ("timeout", 503),
    ],
)
async def test_runtime(case: str, status: int, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="contexture_bff.audit")
    paths = []

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        path = request.url.path.removeprefix("/api/v1")
        paths.append(path)
        if path == "/metadata/types/name/user":
            if case == "category":
                return httpx.Response(403, text="private")
            if case == "timeout":
                raise httpx.ReadTimeout("private")
        return httpx.Response(
            200,
            json={
                "/users/loggedInUser": {
                    "id": USER,
                    "name": "other" if case == "wrong" else "user1",
                },
                f"/permissions/user/{USER}": permissions(
                    "user",
                    ViewAll="deny" if case == "personal" else "allow",
                    EditCustomFields="allow",
                ),
                "/permissions/type": {}
                if case == "unknown"
                else permissions(
                    "type", ViewBasic="deny" if case == "type" else "allow", ViewAll="deny"
                ),
                "/metadata/types/name/user": {
                    "id": TYPE,
                    "name": "user",
                    "customProperties": [item()],
                },
                f"/permissions/type/{TYPE}": permissions("type", Create="allow", EditAll="allow"),
                f"/users/{USER}": {"id": USER, "extension": {"a.b": "private"}},
                "/metadata/types/name/glossary/customProperties": [item()],
            }[path],
        )

    async with property_client(
        service=custom_properties.build_custom_properties(transport(respond))
    ) as client:
        result = await client.get(ROOT + "/definitions/user")
        assert result.status_code == status
        if status == 200:
            assert not result.json()["canEdit"] and not result.json()["canCreate"]
            assert "revision" not in result.json()
        else:
            assert "items" not in result.text
        paths.clear()
        values = await client.get(ROOT + "/me/values")
        assert "/permissions/type" not in paths
        if case in ("ok", "type", "unknown"):
            assert values.json()["items"][0]["editable"] is False
            assert paths.count(f"/users/{USER}") == 1
            assert (
                await client.patch(
                    ROOT + "/me/values",
                    json={"name": "a.b", "revision": "secretRev", "value": "private"},
                )
            ).status_code == 503
        else:
            assert values.status_code == status and "private" not in values.text
        paths.clear()
        assert (await client.get(ROOT + "/creation/glossary")).status_code == 200
        assert paths == ["/metadata/types/name/glossary/customProperties"]
    events = [
        json.loads(r.getMessage()) for r in caplog.records if r.name == "contexture_bff.audit"
    ]
    assert {
        "read",
        *(["write"] if case == "ok" else []),
        *(["authz_deny"] if status == 403 else []),
    } <= {e["action"] for e in events}
    assert all(
        e["trace_id"]
        and e["tenant_id"] == "local"
        and e["user_id"] == "user-1-id"
        and e["resource"]["kind"] == "api"
        for e in events
    )
    if case == "ok":
        assert any(e["resource"]["ref"] == f"user/{USER}/extension" for e in events)
        assert any(e["resource"]["ref"] == f"type/{TYPE}/customProperties" for e in events)
    assert not any(s in caplog.text for s in ("private", "secretRev", "access-token", "om-token"))


STRING = {"id": USER, "category": "field", "name": "string"}
INTEGER = {"id": TYPE, "category": "field", "name": "integer"}


@pytest.mark.parametrize("domain", [None, "division"])
async def test_field_directory(domain: str | None) -> None:
    def respond(r: httpx.Request) -> httpx.Response:
        assert r.headers[PERSONA_HEADER] == USER
        assert r.method == "GET"
        if r.url.path.endswith("/tables"):
            assert r.url.params.get("domain") == domain
            return httpx.Response(200, json={})
        assert "domain" not in r.url.params
        if r.url.path.endswith("/permissions/type"):
            return httpx.Response(200, json={})
        assert r.url.params["category"] == "field" and r.url.params["limit"] == "100"
        return httpx.Response(
            200,
            json={"data": [STRING, INTEGER], "paging": {}}
            if r.url.params.get("after") == "next"
            else {"data": [STRING], "paging": {"after": "next"}},
        )

    token = current_om_scope.set(OmScope(persona_id=USER, domain_fqn=domain))
    try:
        om = transport(respond)
        ctx = user_context()
        for path in ("/tables", "/permissions/type"):
            await om.request(ctx, "GET", path)
        assert await PropertyReader(om, ctx).field_types() == {
            "string": {"id": USER, "type": "type"},
            "integer": {"id": TYPE, "type": "type"},
        }
    finally:
        current_om_scope.reset(token)


@pytest.mark.parametrize(
    "other",
    [
        {},
        INTEGER | {"deleted": True},
        INTEGER | {"category": "entity"},
        INTEGER | {"id": USER},
        INTEGER | {"name": "string"},
        INTEGER | {"id": "bad"},
    ],
)
async def test_unsafe_directory(other: dict[str, Any]) -> None:
    om = AsyncMock(spec=OmClient)
    om.request.return_value = {"data": [STRING, other], "paging": {}}
    with pytest.raises(ContextureError):
        await PropertyReader(om, user_context()).field_types()


async def test_repeated_cursor() -> None:
    om = AsyncMock(spec=OmClient)
    om.request.side_effect = [{"data": [STRING, INTEGER], "paging": {"after": "next"}}] * 2
    with pytest.raises(ContextureError):
        await PropertyReader(om, user_context()).field_types()


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        (1, 'W/"1.0"'),
        (1.25, 'W/"1.25"'),
        (True, None),
        ("1", None),
        ("*", None),
        (-1, None),
        (float("inf"), None),
    ],
)
async def test_045_read_version_owned_by_same_subject(
    version: object, expected: str | None
) -> None:
    """仅 MockTransport 验 045 适配契约，无生产写入开关。"""
    path = f"/metadata/types/{TYPE}"

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        headers = {"etag": '"different-projection"'} if version == 1.25 else {}
        return httpx.Response(
            200, content=json.dumps({"id": TYPE, "version": version}), headers=headers
        )

    om = transport(respond)
    ctx = user_context()
    _, tag = await om.request_versioned(ctx, path)
    if expected:
        assert tag and tag.if_match == expected and tag.belongs_to(om, ctx)
        assert not tag.belongs_to(om, user_context())
    else:
        assert tag is None
    for wrong in (f"/metadata/types/{USER}", f"/users/{TYPE}"):
        with pytest.raises(ContextureError):
            await om.request_write_if_match(
                ctx,
                "PATCH",
                wrong,
                etag=tag,
                patch=[{"op": "test", "path": "/name", "value": "user"}],
            )


@pytest.mark.parametrize("case", ["pending", "empty", "timeout", "conflict"])
async def test_condition_signal_no_replay(case: str, caplog: pytest.LogCaptureFixture) -> None:
    """045 的信号契约。仅在内存测试同实体 test 操作，不构造任何变更。"""
    path = f"/metadata/types/{TYPE}"
    seen = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request.method)
        if request.method == "GET":
            return httpx.Response(200, json={"id": TYPE, "version": 1.25})
        assert request.headers["if-match"] == 'W/"1.25"'
        if case == "timeout":
            raise httpx.ReadTimeout("private-body")
        if case == "conflict":
            return httpx.Response(412)
        if case == "pending":
            return httpx.Response(202, headers={"X-OpenMetadata-Pending-Change": "pending-id"})
        return httpx.Response(202)

    om = transport(respond)
    ctx = user_context()
    _, tag = await om.request_versioned(ctx, path)
    result = om.request_write_if_match(
        ctx, "PATCH", path, etag=tag, patch=[{"op": "test", "path": "/id", "value": TYPE}]
    )
    if case in ("timeout", "conflict"):
        with pytest.raises(ContextureError) as exc:
            await result
        if case == "conflict":
            assert exc.value.code == "om.precondition_failed"
        else:
            assert exc.value.status_code >= 500
    else:
        body, outcome = await result
        if case == "pending":
            assert outcome.status == "pending_approval"
        else:
            # 没有正文就没有可供核对的实体，无论公共 outcome 如何均不可证明成功。
            assert body is None
    assert seen == ["GET", "PATCH"]
    assert not any(
        s in caplog.text for s in ("private-body", "pending-id", "access-token", "om-token")
    )


async def test_read_baseline_binds_entity_context_and_projection() -> None:
    from dataclasses import replace
    from uuid import UUID

    from contexture_bff.app.custom_properties import check_revision, edit_revision

    version = 1

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path.endswith("/users/" + USER)
        assert request.url.params["fields"] == "extension"
        return httpx.Response(
            200, json={"id": USER, "version": version, "extension": {"A.b~/0": 0}}
        )

    ctx = replace(user_context(), session_id="session-one")
    om = transport(respond)
    reader = PropertyReader(om, ctx)
    body, tag = await reader.versioned("user", UUID(USER))
    projection = {"definitions": [item("A.b~/0", "integer")], "extension": body["extension"]}
    base = edit_revision(reader, tag, "user", projection)
    assert base and "A.b" not in base and USER not in base
    check_revision(
        base, edit_revision(reader, tag, "user", dict(reversed(list(projection.items()))))
    )
    for delta in (
        {"extension": {}},
        {"extension": {"A.b~/0": "0"}},
        {"definitions": [item("a.b~/0", "integer")]},
        {"definitions": [item("A.b~/0", "string")]},
    ):
        with pytest.raises(ContextureError) as err:
            check_revision(base, edit_revision(reader, tag, "user", projection | delta))
        assert err.value.status_code == 409
    other_tag = None
    for field in ("session_id", "tenant_id", "user_id"):
        other = replace(ctx, **{field: "other"})
        _, other_tag = await PropertyReader(om, other).versioned("user", UUID(USER))
        assert edit_revision(PropertyReader(om, other), other_tag, "user", projection) != base
    version = 2
    _, new = await reader.versioned("user", UUID(USER))
    assert edit_revision(reader, new, "user", projection) != base
    for invalid in (None, other_tag):
        with pytest.raises(ContextureError):
            edit_revision(reader, invalid, "user", projection)


async def test_type_versioned_baseline() -> None:
    from uuid import UUID

    from contexture_bff.app.custom_properties import Category, edit_revision

    ctx = user_context()

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET" and request.url.path.endswith("/metadata/types/" + TYPE)
        assert request.url.params["fields"] == "customProperties"
        return httpx.Response(200, json={"id": TYPE, "version": 1.25, "customProperties": [item()]})

    reader = PropertyReader(transport(respond), ctx)
    body, tag = await reader.versioned("type", UUID(TYPE))
    categories: tuple[Category, ...] = ("user", "table", "glossaryTerm")
    assert len({edit_revision(reader, tag, category, body) for category in categories}) == 3


async def test_foreign_issuer_and_wrong_readback_target() -> None:
    from uuid import UUID

    from contexture_bff.adapters.om_client import WriteOutcome
    from contexture_bff.app.custom_properties import confirm_result, edit_revision

    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": USER, "version": 1.25, "extension": {}})

    ctx = user_context()
    reader = PropertyReader(transport(respond), ctx)
    body, tag = await reader.versioned("user", UUID(USER))
    with pytest.raises(ContextureError):
        edit_revision(PropertyReader(transport(respond), ctx), tag, "user", body)
    verify = AsyncMock(return_value=True)
    with pytest.raises(ContextureError):
        await confirm_result(
            {"id": TYPE}, WriteOutcome(status="completed"), verify, expected_id=UUID(USER)
        )
    verify.assert_not_awaited()


@pytest.mark.parametrize("name,old", [("rolesCode", "x"), ("roles", None), ("x", 1), ("x", False)])
async def test_restricted_or_wrong_type(
    monkeypatch: pytest.MonkeyPatch, name: str, old: object
) -> None:
    from custom_properties_helpers import configured

    client, req, _ = configured(
        monkeypatch,
        permissions("user", ViewAll="allow", EditAll="allow"),
        {"id": TYPE, "name": "user", "customProperties": [item(name)]},
        {"id": USER, "extension": {name: old}},
    )
    res = await client.patch(
        ROOT + "/me/values", json={"revision": "r", "name": name, "value": None}
    )
    assert res.status_code == 403
    assert all(c.args[1] == "GET" for c in req.await_args_list)


@pytest.mark.parametrize(
    "resource,field,bad",
    [("user", "extension", None), ("type", "customProperties", {}), ("user", "extension", [])],
)
async def test_invalid_baseline_shape(resource: Any, field: str, bad: object) -> None:
    from uuid import UUID

    uid = USER if resource == "user" else TYPE

    def respond(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": uid, field: bad, "version": 1})

    om = transport(respond)
    with pytest.raises(ContextureError) as err:
        await PropertyReader(om, user_context()).versioned(resource, UUID(uid))
    assert err.value.status_code == 502


async def test_bound_snapshot_and_exact_definition_readback() -> None:
    from uuid import UUID

    from contexture_bff.app.custom_properties import (
        PropertyEdit,
        check_revision,
        edit_baseline,
        matches_definitions,
    )

    key = "A.b~/0"
    rows = [item("a.b~/0", "integer"), item(key) | {"config": {"n": 0}, "displayName": "old"}]
    body = {"id": TYPE, "name": "user", "customProperties": rows, "version": 1}

    def respond(r: httpx.Request) -> httpx.Response:
        assert r.method == "GET"
        return httpx.Response(
            200,
            json=body
            if r.url.path.endswith(TYPE)
            else {"id": USER, "version": 1, "extension": {key: "old"}},
        )

    reader = PropertyReader(transport(respond), user_context())
    first = await edit_baseline(reader, "user", UUID(TYPE), UUID(USER))
    management = await edit_baseline(reader, "user", UUID(TYPE))
    assert management.revision != first.revision and first.tag.entity_id == USER
    draft = PropertyEdit.model_validate(
        {"name": key, "revision": management.revision, "displayName": None}
    )
    changed = rows[1].copy()
    del changed["displayName"]
    assert matches_definitions(rows, [changed, rows[0]], draft)
    for bad in [
        [changed, changed],
        [changed],
        [changed | {"config": {"n": False}}, rows[0]],
        [changed, item("a.b~/0")],
        rows,
    ]:
        assert not matches_definitions(rows, bad, draft)
    assert not matches_definitions(rows, None, draft)
    assert not matches_definitions(rows, [rows[0]], draft)
    rows[1]["config"] = {"n": 1}
    with pytest.raises(ContextureError) as conflict:
        check_revision(
            first.revision, (await edit_baseline(reader, "user", UUID(TYPE), UUID(USER))).revision
        )
    assert conflict.value.status_code == 409
    with pytest.raises(ContextureError):
        await edit_baseline(reader, "table", UUID(TYPE))


@pytest.mark.parametrize(
    "case",
    [
        "edit",
        "append",
        "clear",
        "zero",
        "revoked",
        "duplicate",
        "create_only",
        "stale",
        "same_after_change",
        "masked_text",
        "field_changed",
        "bad_reference",
        "missing_root",
        "empty_array",
    ],
)
async def test_gate_preflight(case: str, caplog: pytest.LogCaptureFixture) -> None:
    from uuid import UUID

    from custom_properties_gate import Probe

    from contexture_bff.adapters.om_client import MASK

    caplog.set_level(logging.INFO, logger="contexture_bff.audit")
    calls = []
    allowed = True
    version = 1
    key = "t049.a~/0"
    action = "append" if case in ("append", "duplicate", "create_only") else case
    if case == "masked_text":
        action = "text"
    if case in ("missing_root", "empty_array", "field_changed", "bad_reference"):
        action = "append"
    if action in ("revoked", "stale", "same_after_change"):
        action = "zero"

    def respond(r: httpx.Request) -> httpx.Response:
        path = r.url.path.removeprefix("/api/v1")
        if path == "/metadata/types/name/user":
            path = f"/metadata/types/{TYPE}"
        if r.method != "GET":
            calls.append(json.loads(r.content))
            assert r.method == "PATCH" and r.headers["if-match"] == 'W/"1.0"'
            return httpx.Response(412)
        rules = permissions(
            "user",
            ViewAll="allow",
            EditAll="allow",
            EditCustomFields="allow" if allowed else "deny",
        )
        rows = [
            item("t049.key") | {"propertyType": {"id": TYPE, "type": "type", "name": "string"}},
            item(key, "integer")
            | {"propertyType": {"id": USER, "type": "type", "name": "integer"}},
        ]
        if case == "bad_reference":
            rows[0]["propertyType"] = {"name": "string", "type": "type", "id": USER}
        if case == "duplicate":
            rows.append(item("T049.NEW"))
        if case == "empty_array":
            rows.clear()
        return httpx.Response(
            200,
            json={
                "/users/loggedInUser": {"id": USER, "name": "user1"},
                f"/permissions/user/{USER}": rules,
                "/permissions/type": permissions("type", ViewBasic="allow"),
                f"/permissions/type/{TYPE}": permissions(
                    "type", Create="allow", EditAll="deny" if case == "create_only" else "allow"
                ),
                "/metadata/types": {
                    "data": [
                        {"name": n, "id": i, "category": "field"}
                        for n, i in [
                            ("integer", USER),
                            (
                                "string",
                                TYPE if version == 1 else "b83b2930-7b7f-4e33-b3fb-f52a1ac21fee",
                            ),
                        ]
                    ],
                    "paging": {},
                },
                f"/metadata/types/{TYPE}": {
                    "id": TYPE,
                    "version": 1,
                    "name": "user",
                    **({} if case == "missing_root" else {"customProperties": rows}),
                },
                f"/users/{USER}": {
                    "id": USER,
                    "version": version,
                    "extension": {"t049.key": MASK}
                    if case == "masked_text"
                    else {key: 0 if case == "same_after_change" and version == 2 else 5},
                },
            }[path],
        )

    probe = Probe(transport(respond), user_context(), UUID(TYPE), UUID(USER))
    if case in ("duplicate", "missing_root", "empty_array"):
        from custom_properties_gate import check_collection

        await check_collection(probe, case)
        assert not calls
        return
    if case in ("create_only", "masked_text"):
        with pytest.raises(ContextureError) as rejected:
            await probe.prepare(action)
        assert rejected.value.status_code == 403
        assert not calls
        return
    if case == "bad_reference":
        with pytest.raises(ContextureError) as refused:
            await probe.prepare(action)
        assert refused.value.status_code in (409, 503) and not calls
        return
    start = await probe.prepare(action)
    assert sum('"caller": "049.gate"' in rec.getMessage() for rec in caplog.records) == 1
    if case == "revoked":
        allowed = False
    if case in ("stale", "same_after_change", "field_changed"):
        version = 2
    with pytest.raises(ContextureError) as err:
        await probe.attempt(action, start.revision)
    if case in ("revoked", "stale", "same_after_change", "field_changed"):
        assert not calls and err.value.status_code == (403 if case == "revoked" else 409)
    else:
        assert err.value.code == "om.precondition_failed" and len(calls) == 1
        assert (
            calls[0][-1]["path"]
            == {
                "edit": "/customProperties/0/description",
                "append": "/customProperties/-",
                "clear": "/extension/t049.a~0~10",
                "zero": "/extension/t049.a~0~10",
            }[case]
        )
        if case == "edit":
            assert calls[0][0] == {
                "op": "test",
                "path": "/customProperties/0/name",
                "value": "t049.key",
            }
        if case == "clear":
            assert calls[0] == [{"op": "remove", "path": "/extension/t049.a~0~10"}]
        if case == "zero":
            assert calls[0][0]["value"] == 0
    assert "049.gate" in caplog.text and "t049.key" not in caplog.text


@pytest.mark.parametrize(
    "case",
    [
        "race",
        "rollback",
        "revoked",
        "bio",
        "last",
        "unapproved",
        "drift",
        "ordinary",
        "pending",
        "unknown",
        "shared_http",
    ],
)
async def test_gate_driver_in_memory(case: str, caplog: pytest.LogCaptureFixture) -> None:
    from dataclasses import replace
    from types import SimpleNamespace
    from uuid import UUID

    from custom_properties_gate import NUMBER, Evidence, Probe, exercise

    ctx = replace(user_context(), session_id="isolated")
    caplog.set_level(logging.INFO, logger="contexture_bff.audit")
    version = 1
    writes = 0
    commits = 0
    field = "allow"
    extension = {NUMBER: 4}
    if case != "last":
        extension["t049.huge"] = 9007199254740993

    def respond(r: httpx.Request) -> httpx.Response:
        nonlocal version, writes, commits
        if r.method == "PATCH":
            writes += 1
            if case == "pending":
                return httpx.Response(202, headers={"X-OpenMetadata-Pending-Change": TYPE})
            if case == "unknown":
                return httpx.Response(202)
            if case == "rollback":
                return httpx.Response(500, json={})
            if r.headers["if-match"] != f'W/"{version}.0"':
                return httpx.Response(412)
            extension.pop(NUMBER)
            if case == "drift":
                extension["t049.huge"] -= 1
            version += 1
            commits += 1
            return httpx.Response(200, json={"id": USER})
        path = r.url.path.removeprefix("/api/v1")
        if path == "/metadata/types/name/user":
            path = f"/metadata/types/{TYPE}"
        return httpx.Response(
            200,
            json={
                "/users/loggedInUser": {"id": USER, "name": "user1"},
                f"/permissions/user/{USER}": permissions(
                    "user", ViewAll="allow", EditCustomFields=field
                ),
                "/metadata/types": {
                    "data": [
                        {"name": n, "id": i, "category": "field"}
                        for n, i in [("integer", USER), ("string", TYPE)]
                    ],
                    "paging": {},
                },
                f"/metadata/types/{TYPE}": {
                    "id": TYPE,
                    "version": 1,
                    "name": "user",
                    "customProperties": [
                        item(NUMBER, "integer")
                        | {"propertyType": {"id": USER, "type": "type", "name": "integer"}}
                    ],
                },
                f"/users/{USER}": {"id": USER, "version": version, "extension": extension},
            }[path],
        )

    async def change(event: str) -> None:
        nonlocal field, version
        if event == "revoked":
            field = "deny"
        elif event == "ordinary":
            extension[NUMBER] = 73
            version += 1
        elif event == "bio":
            version += 1

    async def evidence() -> Evidence:
        return Evidence(
            True,
            frozenset(),
            writes,
            commits=commits,
            rollback=case == "rollback",
            relations_intact=True,
            bio_intact=True,
        )

    def actor() -> Probe:
        return Probe(transport(respond), ctx, UUID(TYPE), UUID(USER))

    scenario = "race" if case in ("unapproved", "drift", "shared_http") else case
    env: Any = SimpleNamespace(
        primary=actor(),
        replica=actor(),
        authorized=frozenset() if case == "unapproved" else frozenset({"clear_" + scenario}),
        transition=change,
        evidence=evidence,
    )
    if case == "shared_http":
        env.replica.om.http = env.primary.om.http
    if case in ("unapproved", "drift", "shared_http"):
        with pytest.raises((ContextureError, AssertionError)):
            await exercise(env, "clear", scenario)
        assert writes == (2 if case == "drift" else 0)
    else:
        await exercise(env, "clear", scenario)
        if case in ("ordinary", "pending", "unknown"):
            assert writes == 1 and commits == 0
            assert extension[NUMBER] == (73 if case == "ordinary" else 4)
        results = [
            json.loads(r.message)["result_summary"]["outcome"]
            for r in caplog.records
            if r.name == "contexture_bff.audit" and json.loads(r.message)["action"] == "write"
        ]
        if case == "pending":
            assert results == ["pending_approval"]
        if case == "unknown":
            assert "completed" not in results and "failed" in results


@pytest.mark.parametrize("category", ["table", "user"])
async def test_baseline_disallows_other_type_and_missing_user_version(category: Any) -> None:
    from uuid import UUID

    def respond(r: httpx.Request) -> httpx.Response:
        if r.url.path.endswith(USER):
            assert category == "user"
            return httpx.Response(200, json={"id": USER, "extension": {}})
        return httpx.Response(
            200, json={"id": TYPE, "version": 1, "name": category, "customProperties": []}
        )

    with pytest.raises(ContextureError) as refusal:
        await custom_properties.edit_baseline(
            PropertyReader(transport(respond), user_context()), category, UUID(TYPE), UUID(USER)
        )
    assert refusal.value.status_code == 503


@pytest.mark.parametrize(
    "case", ["ok", "extra_search", "extra_clear", "wrong_category", "empty", "write"]
)
async def test_live_measurement_fixture(case: str) -> None:
    from types import SimpleNamespace

    from custom_properties_gate import measure_reads, verify_filtering

    forwarded = []

    def respond(r: httpx.Request) -> httpx.Response:
        forwarded.append(r.method)
        return httpx.Response(200, json=[])

    om = transport(respond)

    class Panel:
        filtered = False

        def get_by_role(self, role: str, *, name: str) -> Any:
            assert (role, name) in (("searchbox", "搜索属性名称"), ("button", "清除筛选"))
            return self

        async def fill(self, text: str) -> None:
            assert text and not self.filtered
            self.filtered = True
            if case == "extra_search":
                await om.http.get(om.base + "/metadata/types/name/table")

        async def click(self) -> None:
            assert self.filtered
            self.filtered = False
            if case == "extra_clear":
                await om.http.get(om.base + "/metadata/types/name/table")

        def locator(self, selector: str) -> Any:
            assert selector == "li strong"
            return self

        @property
        def first(self) -> Any:
            return self

        async def wait_for(self, *, state: str) -> None:
            assert state == "visible"

        async def all_inner_texts(self) -> list[str]:
            return [] if self.filtered else ["t049.key", "t049.other"]

    def feed() -> Any:
        return SimpleNamespace(table_panel=Panel())

    async with om.http:
        original = list(om.http.event_hooks["request"])
        with measure_reads(om) as calls:
            if case == "write":
                with pytest.raises(AssertionError):
                    await om.http.post(om.base + "/metadata/types")
                assert not forwarded
            elif case in ("wrong_category", "empty"):
                if case != "empty":
                    await om.http.get(om.base + "/metadata/types/name/glossary/customProperties")
                with pytest.raises(AssertionError):
                    calls.assert_creation("glossaryTerm")
            else:
                await om.http.get(om.base + "/metadata/types/name/glossaryTerm/customProperties")
                calls.assert_creation("glossaryTerm")
                await om.http.get(
                    om.base + "/metadata/types/name/table", params={"fields": "customProperties"}
                )
                if case == "ok":
                    await verify_filtering(feed(), calls, ["t049.key", "t049.other"])
                else:
                    with pytest.raises(AssertionError):
                        await verify_filtering(feed(), calls, ["t049.key", "t049.other"])
        assert om.http.event_hooks["request"] == original


@pytest.mark.parametrize(
    "action,category,case",
    [
        ("edit", "user", "race"),
        ("append", "glossaryTerm", "race"),
        ("clear", "table", "race"),
        ("edit", "table", "last"),
        ("append", "table", "display"),
        ("zero", "user", "case_race"),
        ("unknown", "user", "race"),
    ],
)
async def test_gate_rejects_unapproved_target_before_io(
    action: str, category: Any, case: str
) -> None:
    from dataclasses import replace
    from types import SimpleNamespace
    from uuid import UUID

    from custom_properties_gate import Probe, exercise

    ctx = replace(user_context(), session_id="isolated")

    def unexpected(request: httpx.Request) -> httpx.Response:
        raise AssertionError("预约范围不符，禁止访问任何对象")

    def actor() -> Probe:
        return Probe(transport(unexpected), ctx, UUID(TYPE), UUID(USER), category)

    env: Any = SimpleNamespace(
        primary=actor(), replica=actor(), authorized=frozenset({action + "_" + case})
    )
    with pytest.raises(ContextureError) as exc:
        await exercise(env, action, case)
    assert exc.value.status_code == 503


@pytest.mark.parametrize(
    "case", ["case_race", "neighbor_drift", "wrong_winner", "both_success", "display"]
)
async def test_management_race(case: str, caplog: pytest.LogCaptureFixture) -> None:
    from dataclasses import replace
    from types import SimpleNamespace
    from uuid import UUID

    from custom_properties_gate import NEW, TEXT, Evidence, Probe, exercise

    caplog.set_level(logging.INFO, logger="contexture_bff.audit")
    ctx = replace(user_context(), session_id="isolated")
    field = {"name": "string", "id": TYPE, "type": "type"}
    rows: list[dict[str, Any]] = [item(TEXT) | {"propertyType": field, "config": {"n": 0}}]
    writes: list[str] = []
    version = 1
    action = "edit" if case == "display" else "append"
    scenario = "display" if action == "edit" else "case_race"

    def respond(req: httpx.Request) -> httpx.Response:
        nonlocal version
        path = req.url.path.removeprefix("/api/v1")
        if req.method != "GET":
            assert req.method == "PATCH" and path == f"/metadata/types/{TYPE}"
            assert req.headers["if-match"] == 'W/"1.0"'
            patch = json.loads(req.content)
            if action == "edit":
                assert patch == [
                    {"op": "test", "path": "/customProperties/0/name", "value": TEXT},
                    {
                        "op": "add",
                        "path": "/customProperties/0/displayName",
                        "value": "t049 display",
                    },
                ]
                rows[0]["displayName"] = "t049 display"
                writes.append(TEXT)
            else:
                assert (
                    len(patch) == 1
                    and patch[0]["path"] == "/customProperties/-"
                    and patch[0]["op"] == "add"
                )
                entry = patch[0]["value"]
                assert entry["propertyType"] == {"id": TYPE, "type": "type"}
                writes.append(entry["name"])
                if version > 1 and case != "both_success":
                    return httpx.Response(412)
                if case == "wrong_winner":
                    entry["name"] = entry["name"].swapcase()
                rows.append(entry | {"propertyType": field})
                if case == "neighbor_drift":
                    rows[0]["config"]["n"] = False
            version += 1
            return httpx.Response(200, json={"id": TYPE})
        if path == "/metadata/types/name/table":
            path = f"/metadata/types/{TYPE}"
        return httpx.Response(
            200,
            json={
                "/users/loggedInUser": {"id": USER, "name": "user1"},
                f"/permissions/user/{USER}": permissions("user", ViewAll="allow"),
                "/permissions/type": permissions("type", ViewBasic="allow"),
                f"/permissions/type/{TYPE}": permissions("type", Create="allow", EditAll="allow"),
                "/metadata/types": {
                    "data": [
                        {"name": n, "id": i, "category": "field"}
                        for n, i in [("string", TYPE), ("integer", USER)]
                    ],
                    "paging": {},
                },
                f"/metadata/types/{TYPE}": {
                    "id": TYPE,
                    "version": version,
                    "name": "table",
                    "customProperties": rows,
                },
            }[path],
        )

    def actor() -> Probe:
        return Probe(transport(respond), ctx, UUID(TYPE), UUID(USER), "table")

    async def evidence() -> Evidence:
        return Evidence(
            True,
            frozenset(),
            len(writes),
            commits=version - 1,
            relations_intact=True,
            bio_intact=True,
        )

    env: Any = SimpleNamespace(
        primary=actor(),
        replica=actor(),
        authorized=frozenset({action + "_" + scenario}),
        evidence=evidence,
    )
    if case in ("case_race", "display"):
        await exercise(env, action, scenario)
    else:
        with pytest.raises((ContextureError, AssertionError)):
            await exercise(env, action, scenario)
    assert sorted(writes) == ([TEXT] if case == "display" else sorted([NEW, NEW.upper()]))
    verified = [
        json.loads(r.message)["result_summary"]["outcome"]
        for r in caplog.records
        if r.name == "contexture_bff.audit"
        and json.loads(r.message)["result_summary"]["caller"] == "049.gate.verify"
    ]
    assert verified == (
        []
        if case == "both_success"
        else ["completed" if case in ("case_race", "display") else "failed"]
    )


@pytest.mark.parametrize("operation", ["append", "edit"])
@pytest.mark.parametrize("status,expected", [(503, 503), (403, 403)])
async def test_management_access_on_recheck(operation: Any, status: int, expected: int) -> None:
    from uuid import UUID

    def respond(req: httpx.Request) -> httpx.Response:
        assert req.method == "GET"
        if req.url.path.endswith("/permissions/user/" + USER):
            return httpx.Response(200, json=permissions("user", ViewAll="allow"))
        if req.url.path.endswith("/permissions/type"):
            return httpx.Response(status)
        assert req.url.path.endswith("/users/loggedInUser")
        return httpx.Response(200, json={"id": USER, "name": "user1"})

    reader = PropertyReader(transport(respond), user_context())
    with pytest.raises(ContextureError) as failure:
        await custom_properties.authorized_baseline(
            reader, "table", UUID(TYPE), UUID(USER), operation
        )
    assert failure.value.status_code == expected
    if expected == 503:
        assert failure.value.code == "settings.access_unknown"

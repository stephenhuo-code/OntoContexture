import jsonschema
import pytest
from contract_helpers import ERROR, check
from custom_properties_helpers import TYPE, configured, item, permissions, property_client

from contexture_core.errors import ContextureError

ROOT = "/bff/v1/custom-properties/definitions/"


@pytest.mark.parametrize("category", ["user", "table", "glossaryTerm"])
async def test_catalog_needs_configured_access(category: str) -> None:
    client = property_client()
    resp = await client.get(ROOT + category)
    assert resp.status_code == 503
    jsonschema.validate(resp.json(), ERROR)
    assert (await client.get(ROOT + "glossary")).status_code == 422


async def test_create_and_edit_schema() -> None:
    base = {"name": "x", "revision": "v"}
    client = property_client()
    for method, model, extra in [
        ("post", "PropertyCreate", {"fieldType": "integer", "description": "d"}),
        ("patch", "PropertyEdit", {"displayName": None}),
    ]:
        body = {**base, **extra}
        check(body, model)
        for invalid in (base, {**body, "config": {}}, {**body, "description": " "}):
            with pytest.raises(jsonschema.ValidationError):
                check(invalid, model)
            assert (await client.request(method, ROOT + "user", json=invalid)).status_code == 422
        assert (await client.request(method, ROOT + "user", json=body)).status_code == 503
    for status in ("completed", "in_progress", "pending_approval"):
        check({"status": status}, "WriteOutcome")


@pytest.mark.parametrize("category", ["user", "table", "glossaryTerm"])
async def test_read_definitions(monkeypatch: pytest.MonkeyPatch, category: str) -> None:
    client, req, access = configured(
        monkeypatch,
        {"name": category, "id": TYPE, "customProperties": [item(), item("a", "enum")]},
        permissions("type", Create="allow", EditAll="allow"),
    )
    resp = await client.get(ROOT + category)
    assert resp.status_code == 200
    catalog = resp.json()
    check(catalog, "PropertyCatalog")
    assert catalog["typeRef"] == {"id": TYPE, "type": "type"}
    assert not catalog["canCreate"] and not catalog["canEdit"] and not catalog["createTypes"]
    assert "revision" not in catalog
    assert catalog["items"][1]["fieldType"] == "enum"
    assert req.await_count == 2
    assert access.await_args and access.await_args.kwargs == {"management": True}


async def test_denied_before_fetch_and_no_upsert(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, req, access = configured(
        monkeypatch,
    )
    access.side_effect = ContextureError("auth.om_forbidden", "sensitive", status_code=403)
    resp = await client.get(ROOT + "user")
    assert resp.status_code == 403 and "sensitive" not in resp.text
    req.assert_not_awaited()
    for permission, expected in (("deny", 403), ("allow", 503)):
        client, req, _ = configured(
            monkeypatch,
            {"id": TYPE, "name": "user", "customProperties": []},
            permissions("type", Create=permission),
        )
        resp = await client.post(
            ROOT + "user",
            json={"name": "x", "revision": "r", "fieldType": "string", "description": "d"},
        )
        assert resp.status_code == expected
        assert all(call.args[1] == "GET" for call in req.await_args_list)


@pytest.mark.parametrize(
    ("method", "body", "expected"),
    [
        ("post", {"name": "A.B  ", "fieldType": "integer", "description": "d"}, 409),
        ("patch", {"name": "a.b", "description": "d"}, 403),
        ("patch", {"name": "missing", "description": "d"}, 404),
        ("patch", {"name": "a.b", "fieldType": "integer", "description": "d"}, 422),
    ],
)
async def test_definitions_protected(
    monkeypatch: pytest.MonkeyPatch, method: str, body: dict[str, str], expected: int
) -> None:
    client, req, _ = configured(
        monkeypatch,
        {"id": TYPE, "name": "user", "customProperties": [item("a.b", "enum")]},
        permissions("type", Create="allow", EditAll="allow"),
    )
    resp = await client.request(method, ROOT + "user", json={"revision": "r", **body})
    assert resp.status_code == expected
    assert all(call.args[1] == "GET" for call in req.await_args_list)

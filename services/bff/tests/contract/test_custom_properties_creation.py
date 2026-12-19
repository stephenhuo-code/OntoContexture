import jsonschema
import pytest
from contract_helpers import ERROR, SPEC, check
from custom_properties_helpers import configured, item, property_client

from contexture_core.errors import ContextureError

ROOT = "/bff/v1/custom-properties/creation/"


async def test_creation_contract() -> None:
    client = property_client()
    for target in ("glossary", "glossaryTerm"):
        response = await client.get(ROOT + target)
        assert response.status_code == 503
        jsonschema.validate(response.json(), ERROR)
        schema = SPEC["paths"][ROOT + "{target}"]["get"]["responses"]["200"]["content"][
            "application/json"
        ]["schema"]
        jsonschema.validate(
            {"target": target, "items": []}, {**schema, "components": SPEC["components"]}
        )
    assert (await client.get(ROOT + "user")).status_code == 422


@pytest.mark.parametrize("target", ["glossary", "glossaryTerm"])
@pytest.mark.parametrize(
    ("result", "status"),
    [
        ([], 200),
        ([item(), item("constructor", "enum")], 200),
        (ContextureError("auth.om_forbidden", "sensitive", status_code=403), 403),
        (ContextureError("upstream.not_found", "sensitive", status_code=404), 503),
        ({"data": []}, 502),
        ([{}], 502),
        ([item(), item()], 502),
    ],
)
async def test_creation_read(
    monkeypatch: pytest.MonkeyPatch, target: str, result: object, status: int
) -> None:
    client, request, access = configured(monkeypatch, result)
    resp = await client.get(ROOT + target)
    assert resp.status_code == status
    assert "sensitive" not in resp.text
    assert "no-store" in resp.headers["cache-control"]
    access.assert_not_awaited()
    request.assert_awaited_once()
    assert request.await_args and request.await_args.args[1:] == (
        "GET",
        f"/metadata/types/name/{target}/customProperties",
    )
    if status != 200:
        jsonschema.validate(resp.json(), ERROR)
        return
    items = resp.json()["items"]
    assert resp.json() == {"target": target, "items": items}
    assert bool(items) == bool(result)
    if items:
        assert [i["supported"] for i in items] == [True, False]
        assert items[0]["name"] == "a.b"
        for row in items:
            check(row, "PropertyDefinition")


@pytest.mark.parametrize("target", ["glossary", "glossaryTerm"])
@pytest.mark.parametrize("status", [403, 503])
async def test_creation_revoked_same_session(
    monkeypatch: pytest.MonkeyPatch, target: str, status: int
) -> None:
    """与预约脚本分开。ASGI 会话不复用上一请求的授权或响应。"""
    key = target + ".key"
    client, request, access = configured(
        monkeypatch,
        [item(key)],
        ContextureError(
            "auth.om_forbidden" if status == 403 else "upstream.unavailable",
            key,
            status_code=status,
        ),
    )
    async with client:
        first = await client.get(ROOT + target)
        assert first.status_code == 200 and first.json()["items"][0]["name"] == key
        denied = await client.get(ROOT + target)
    assert denied.status_code == status and key not in denied.text
    assert "items" not in denied.json() and "no-store" in denied.headers["cache-control"]
    access.assert_not_awaited()
    assert [call.args[1:] for call in request.await_args_list] == [
        ("GET", f"/metadata/types/name/{target}/customProperties")
    ] * 2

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

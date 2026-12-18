import jsonschema
import pytest
from contract_helpers import ERROR, check
from custom_properties_helpers import property_client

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

import jsonschema
from contract_helpers import ERROR, SPEC
from custom_properties_helpers import property_client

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

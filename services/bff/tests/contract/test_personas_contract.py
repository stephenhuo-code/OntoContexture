"""046 incremental browser contract and session boundary."""

from pathlib import Path

import jsonschema
import pytest
import yaml
from contract_helpers import SPEC, schema

DRAFT = yaml.safe_load(
    (Path(__file__).resolve().parents[4] / "specs/046-personas/contracts/personas.yaml").read_text()
)
OPS = [(path, m) for path, item in DRAFT["paths"].items() for m in item if m != "parameters"]


@pytest.mark.parametrize(("path", "method"), OPS)
def test_persona_contract(path: str, method: str) -> None:
    item = SPEC["paths"][path]
    operation = item[method]
    expected = DRAFT["paths"][path][method]
    assert operation["security"] == [{"session": []}]
    assert operation["operationId"] == expected["operationId"]
    assert operation["responses"] == expected["responses"]
    assert operation.get("requestBody") == expected.get("requestBody")
    assert operation.get("parameters") == expected.get("parameters")
    if "{personaId}" in path:
        assert item["parameters"] == DRAFT["paths"][path]["parameters"]
        assert SPEC["components"]["parameters"]["PersonaId"]["schema"]["format"] == "uuid"


def test_incremental_schema() -> None:
    for key, value in DRAFT["components"]["schemas"].items():
        normalized = str(value).replace("../../../contracts/openapi/bff.yaml#", "#")
        assert str(SPEC["components"]["schemas"][key]) == normalized
    page = jsonschema.Draft202012Validator(schema("ManagedPersonaPage"))
    for create in (True, False):
        for initial in (True, False):
            assert page.is_valid(
                dict(items=[], canCreate=create, canCreateWithMembers=initial)
            ) == (create or not initial)
    assert not page.is_valid({"items": []})
    for model in ("PersonaCreate", "PersonaEdit", "PersonaMemberChange", "PersonaDefaultChange"):
        assert SPEC["components"]["schemas"][model]["additionalProperties"] is False

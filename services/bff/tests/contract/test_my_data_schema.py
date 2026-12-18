from typing import Any, cast

import pytest
from contract_helpers import SPEC
from fastapi import FastAPI
from jsonschema import Draft202012Validator
from my_data_samples import BASE, client

OPS = [
    (path, method, op)
    for path, methods in SPEC["paths"].items()
    if path.startswith(BASE + "/")
    for method, op in methods.items()
    if method != "parameters"
]


def test_session_contract() -> None:
    assert len(OPS) == len({op["operationId"] for _, _, op in OPS}) == 6
    for _, _, op in OPS:
        assert op["security"] == [{"session": []}]
        assert op["responses"]["default"]["$ref"] == "#/components/responses/Error"
    for name, model in SPEC["components"]["schemas"].items():
        if name.startswith("MyData"):
            Draft202012Validator.check_schema(model)


@pytest.mark.parametrize(("path", "method", "op"), OPS, ids=[op["operationId"] for _, _, op in OPS])
def test_routes(path: str, method: str, op: dict[str, Any]) -> None:
    app = cast(FastAPI, client().app)
    assert (
        app.openapi()["paths"].get(path, {}).get(method, {}).get("operationId") == op["operationId"]
    )

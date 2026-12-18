import jsonschema
import pytest
from contract_helpers import check
from custom_properties_helpers import property_client

URL = "/bff/v1/custom-properties/me/values"


async def test_values_contract() -> None:
    client = property_client()
    assert (await client.get(URL)).status_code == 503
    body = {"name": "a.b", "revision": "v", "value": "0"}
    for value in ("0", None, "  "):
        check({**body, "value": value}, "MyPropertyEdit")
        assert (await client.patch(URL, json={**body, "value": value})).status_code == 503
    for extra in (
        {"userId": "other"},
        {"value": 0},
        {"extension": {}},
        {"editable": True},
        {"patch": []},
    ):
        with pytest.raises(jsonschema.ValidationError):
            check({**body, **extra}, "MyPropertyEdit")
        assert (await client.patch(URL, json={**body, **extra})).status_code == 422


def test_values_distinguish_zero_and_unknown() -> None:
    item = {
        "definition": {"name": "x", "fieldType": "integer", "supported": True},
        "editable": False,
    }
    for state in ("absent", "present", "unrepresentable"):
        row = {**item, "state": state}
        shown = {**row, "displayValue": "0"}
        check(shown if state == "present" else row, "MyPropertyRow")
        with pytest.raises(jsonschema.ValidationError):
            check(row if state == "present" else shown, "MyPropertyRow")

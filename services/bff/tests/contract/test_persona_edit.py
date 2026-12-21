import pytest
from fastapi.testclient import TestClient
from persona_fixtures import persona_client as persona_client

BASE = "/bff/v1/personas"
KEY = "274df593-e8d2-4e05-a75e-6d7c4d2c1c03"


@pytest.mark.parametrize(
    "value", ["", "   ", "x::y", 'a"', "a>", "a\x00", "a\x1f", "a\n", "字" * 129]
)
def test_invalid_fixed_name(persona_client: TestClient, value: str) -> None:
    assert persona_client.post(BASE, json={"name": value}).status_code == 422


def test_valid_names_and_closed_writes(persona_client: TestClient) -> None:
    valid = " " + ("名" * 128) + " "
    assert persona_client.post(BASE, json={"name": valid, "displayName": valid}).status_code == 503
    assert (
        persona_client.post(BASE, json={"name": "x", "displayName": "名" * 129}).status_code == 422
    )
    user = {"id": KEY, "type": "user"}
    assert (
        persona_client.post(BASE, json={"name": "x", "directMembers": [user, user]}).status_code
        == 422
    )
    for fields in [{}, {"name": "rename"}, {"description": 42}, {"displayName": "x" * 129}]:
        assert (
            persona_client.patch(BASE + "/" + KEY, json={"baseline": "x", **fields}).status_code
            == 422
        )
    assert (
        persona_client.patch(
            BASE + "/" + KEY, json={"baseline": "x", "displayName": None}
        ).status_code
        == 503
    )


@pytest.mark.parametrize(
    "fields",
    [
        {"description": "changed"},
        {"baseline": "", "description": "changed"},
        {"baseline": "private", "name": "other", "displayName": "x"},
        {"baseline": "private", "unknown": "x", "displayName": "x"},
    ],
)
def test_edit_requires_baseline_and_only_editable_fields(
    persona_client: TestClient, fields: dict[str, str]
) -> None:
    assert persona_client.patch(BASE + "/" + KEY, json=fields).status_code == 422


@pytest.mark.parametrize(
    "extra", ["id", "default", "systemDefault", "baseline", "users", "unknown"]
)
def test_create_rejects_unsupported_fields(persona_client: TestClient, extra: str) -> None:
    assert persona_client.post(BASE, json={"name": "t046", extra: "x"}).status_code == 422

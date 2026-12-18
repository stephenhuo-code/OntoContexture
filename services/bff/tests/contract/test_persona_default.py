import pytest
from fastapi.testclient import TestClient
from persona_fixtures import PersonaOM
from persona_fixtures import persona_client as persona_client
from shell_helpers import make_shell


def test_invalid_defaults(persona_client: TestClient) -> None:
    key = "274df593-e8d2-4e05-a75e-6d7c4d2c1c03"
    path = "/bff/v1/personas/system-default"
    for old, new in [(None, None), (key, key), ("invalid", key)]:
        assert (
            persona_client.put(
                path, json={"baseline": "x", "expectedId": old, "targetId": new}
            ).status_code
            == 422
        )


def test_reserved_default_path_never_matches_persona_patch(persona_client: TestClient) -> None:
    path = "/bff/v1/personas/system-default"
    for method in ("OPTIONS", "PATCH"):
        response = persona_client.request(method, path)
        assert response.status_code == 405
        assert set(response.headers["Allow"].split(", ")) == {"GET", "PUT"}
    assert persona_client.get("/bff/v1/personas/invalid").status_code == 422


@pytest.mark.parametrize("state", ["empty", "none", "last", "multiple", "unknown", "short"])
def test_current_requires_complete_authoritative_default(state: str) -> None:
    om = PersonaOM(0 if state == "empty" else 101)
    rows = list(om.personas.values())
    if state in ("last", "multiple"):
        rows[-1]["default"] = True
    if state == "multiple":
        rows[0]["default"] = True
    if state == "unknown":
        rows[-1].pop("default")
    if state == "short":
        om.failure = "short"
    client, _ = make_shell(om)
    response = client.get("/bff/v1/personas/system-default")
    if state in ("unknown", "multiple", "short"):
        assert response.status_code == 502
        assert "current" not in response.json()
        return
    assert response.status_code == 200
    result = response.json()
    assert result["canChange"] is False
    if state == "last":
        assert result["current"]["id"] == rows[-1]["id"]
        assert result["current"]["nameCollision"] is True
    else:
        assert result["current"] is None


def test_default_requires_explicit_ids_even_when_null(persona_client: TestClient) -> None:
    path = "/bff/v1/personas/system-default"
    key = "274df593-e8d2-4e05-a75e-6d7c4d2c1c03"
    body = {"baseline": "v", "expectedId": None, "targetId": key}
    for field in body:
        assert (
            persona_client.put(path, json={k: v for k, v in body.items() if k != field}).status_code
            == 422
        )
    for patch in ({"baseline": ""}, {"targetId": "bad"}, {"extra": True}):
        assert persona_client.put(path, json={**body, **patch}).status_code == 422
    for old, new in [(None, key), (key, None), (key, "129abe66-6fb6-49a9-bb82-d23685cf3a61")]:
        assert (
            persona_client.put(
                path, json={"baseline": "v", "expectedId": old, "targetId": new}
            ).status_code
            == 503
        )

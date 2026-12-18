from fastapi.testclient import TestClient
from persona_fixtures import persona_client as persona_client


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

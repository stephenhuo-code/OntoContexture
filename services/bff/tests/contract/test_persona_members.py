from fastapi.testclient import TestClient
from persona_fixtures import persona_client as persona_client


def test_invalid_changes(persona_client: TestClient) -> None:
    key = "274df593-e8d2-4e05-a75e-6d7c4d2c1c03"
    path = f"/bff/v1/personas/{key}/direct-members"
    user = {"id": key, "type": "user"}
    for add, remove in [
        ([], []),
        ([user], [user]),
        ([user, user], []),
        ([], [user, user]),
        ([dict(user, type="team")], []),
    ]:
        assert (
            persona_client.patch(
                path, json={"baseline": "x", "add": add, "remove": remove}
            ).status_code
            == 422
        )


def test_change_requires_complete_delta_and_no_extra_fields(persona_client: TestClient) -> None:
    key = "274df593-e8d2-4e05-a75e-6d7c4d2c1c03"
    path = f"/bff/v1/personas/{key}/direct-members"
    user = {"id": key, "type": "user"}
    body = {"baseline": "v", "add": [user], "remove": []}
    for field in body:
        assert (
            persona_client.patch(
                path, json={k: v for k, v in body.items() if k != field}
            ).status_code
            == 422
        )
    for patch in ({"baseline": ""}, {"extra": True}, {"add": [dict(user, name="extra")]}):
        assert persona_client.patch(path, json={**body, **patch}).status_code == 422
    assert persona_client.patch(path, json=body).status_code == 503

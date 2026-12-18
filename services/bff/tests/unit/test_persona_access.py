import pytest
from persona_fixtures import PersonaOM, provide_test_audit
from shell_helpers import make_shell

BASE = "/bff/v1/personas"


@pytest.mark.parametrize("access", ["missing", "realm-only", "neither", "revoked"])
def test_management_requires_own_session_and_om_admin(access: str) -> None:
    om = PersonaOM(1, admin=access != "realm-only")
    client, _ = make_shell(
        om, roles=() if access == "neither" else ("admin",), cookie=access != "missing"
    )
    if access == "revoked":
        assert client.get(BASE).status_code == 200
        om.admin = False
    for path in (BASE, BASE + "/system-default", BASE + "/" + next(iter(om.personas))):
        result = client.get(
            path, headers={"Authorization": "Bearer ignored", "X-Persona": "forged"}
        )
        assert result.status_code == (401 if access == "missing" else 403), result.text
    if access == "missing":
        assert not om.calls


def test_unverified_writes_rejected_without_mutation() -> None:
    om = PersonaOM(1)
    client, _ = make_shell(om)
    key = next(iter(om.personas))
    operations = [
        ("POST", "", {"name": "new"}),
        ("PATCH", f"/{key}", {"baseline": "old", "displayName": "changed"}),
        (
            "PATCH",
            f"/{key}/direct-members",
            {"baseline": "x", "add": [{"type": "user", "id": om.me["id"]}], "remove": []},
        ),
        ("PUT", "/system-default", {"baseline": "x", "expectedId": None, "targetId": key}),
    ]
    for method, path, payload in operations:
        response = client.request(method, BASE + path, json=payload)
        assert response.status_code == 503, response.text
        assert response.json()["code"] == "om.conditional_write_unavailable"
        assert (
            client.request(method, BASE + path, json={**payload, "headers": {}}).status_code == 422
        )
    client.cookies.clear()
    for method, path, payload in operations:
        assert (
            client.request(
                method, BASE + path, json=payload, headers={"Authorization": "Bearer fake"}
            ).status_code
            == 401
        )
    assert all(m == "GET" for m, _ in om.calls)


def test_default_unknown_and_collision() -> None:
    om = PersonaOM(2)
    client, _ = make_shell(om)
    path = BASE + "/system-default"
    assert client.get(path).json() == {"current": None, "canChange": False}
    a, b = om.personas.values()
    a["default"] = True
    current = client.get(path).json()["current"]
    assert current["id"] == a["id"] and current["nameCollision"]
    b["default"] = True
    assert client.get(path).status_code == 502


@pytest.fixture(autouse=True)
def audit_sink(monkeypatch: pytest.MonkeyPatch) -> None:
    provide_test_audit(monkeypatch)

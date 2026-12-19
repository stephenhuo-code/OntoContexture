import pytest
from persona_fixtures import PersonaOM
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


def test_public_personal_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, Mock

    from contexture_bff.api import deps

    om = PersonaOM(1)
    client, _ = make_shell(om)
    gate = AsyncMock(return_value={"id": om.me["id"], "isAdmin": False})
    monkeypatch.setattr(
        deps,
        "settings_access",
        Mock(return_value=SimpleNamespace(require_personal=gate)),
        raising=False,
    )
    assert client.get(BASE).status_code == 403
    gate.assert_awaited_once()
    assert not om.calls


def test_session_mismatch_and_cross_site_rejected() -> None:
    om = PersonaOM(1)
    client, _ = make_shell(om)
    assert client.get(BASE, headers={"Authorization": "Bearer ignored"}).status_code == 403
    assert (
        client.post(
            BASE, headers={"Origin": "https://other.invalid"}, json={"name": "x"}
        ).status_code
        == 403
    )
    assert not om.calls


def test_unknown_admin_flag_with_personal_admission_never_grants_read_or_write(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, Mock

    from contexture_bff.api import deps

    om = PersonaOM(1)
    client, _ = make_shell(om)
    gate = AsyncMock(return_value={"id": om.me["id"], "isAdmin": "true"})
    monkeypatch.setattr(
        deps, "settings_access", Mock(return_value=SimpleNamespace(require_personal=gate))
    )
    for response in (client.get(BASE), client.post(BASE, json={"name": "private"})):
        assert response.status_code == 503
        assert response.json()["code"] == "persona.access_unknown"
    assert gate.await_count == 2
    assert not om.calls

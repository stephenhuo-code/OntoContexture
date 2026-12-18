"""045 FR-014–017，使用离线 OM 夹具验证读回和持有关系。"""

from typing import Any

import pytest
from om_fake import FakeOM
from shell_helpers import SESSION_ID, make_shell


def choose(client: Any, persona: dict[str, Any]) -> Any:
    return client.put(
        "/bff/v1/shell/persona", json={"action": "select", "personaId": persona["id"]}
    )


@pytest.mark.parametrize("key", ["personas", "inheritedPersonas"])
def test_incomplete_holdings_are_not_empty(key: str) -> None:
    om = FakeOM()
    a = om.add_persona("A")
    om.assign(a)
    om.me[key] = None
    client, _ = make_shell(om)
    assert client.get("/bff/v1/shell/session").status_code == 502
    assert choose(client, a).status_code == 502
    assert all(r.method != "PATCH" for r in om.requests)


def test_default_from_a_to_system_b_and_new_login() -> None:
    om = FakeOM()
    a = om.add_persona("A")
    b = om.add_persona("B", default=True)
    om.assign(a, inherited=(b,))
    client, _ = make_shell(om)
    assert choose(client, a).json()["savedAsDefault"]
    assert not choose(client, b).json()["savedAsDefault"]
    assert client.get("/bff/v1/shell/session").json()["currentPersona"]["persona"]["id"] == b["id"]
    new, _ = make_shell(om)
    assert new.get("/bff/v1/shell/session").json()["currentPersona"]["needsChoice"]
    a["default"], b["default"] = True, False
    assert new.get("/bff/v1/shell/session").json()["currentPersona"]["persona"]["id"] == b["id"]


class Revoked(FakeOM):
    def _logged_in_user(self, fields: str) -> dict[str, Any]:
        if self.me["defaultPersona"]:
            self.assign()
        return super()._logged_in_user(fields)


def test_revoked_on_reread_never_reported_saved() -> None:
    om = Revoked()
    a = om.add_persona("A")
    om.assign(a)
    client, sessions = make_shell(om)
    response = choose(client, a)
    assert response.status_code == 409
    assert response.json()["details"]["personas"] == []
    assert sessions.sessions[SESSION_ID].persona_id is None

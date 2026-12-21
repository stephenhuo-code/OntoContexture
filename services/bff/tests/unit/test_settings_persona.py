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


def test_lost_current_and_target_clears_session() -> None:
    om = FakeOM()
    first = om.add_persona("First")
    other = om.add_persona("Other")
    om.assign(first, inherited=(other,))
    client, sessions = make_shell(om)
    assert choose(client, first).status_code == 200
    om.assign()
    om.requests.clear()
    assert choose(client, other).status_code == 409
    assert sessions.sessions[SESSION_ID].persona_id is None
    assert not any(req.method == "PATCH" for req in om.requests)


@pytest.mark.parametrize("phase", ["before", "reread"])
def test_mismatched_subject_never_commits_session(phase: str) -> None:
    class WrongSubject(FakeOM):
        def _logged_in_user(self, fields: str) -> dict[str, Any]:
            user = super()._logged_in_user(fields)
            if phase == "before" or self.me["defaultPersona"]:
                user["identityProviderSubject"] = "another-login"
            return user

    om = WrongSubject()
    first = om.add_persona("first")
    om.assign(first)
    client, sessions = make_shell(om)
    if phase == "before":
        assert client.get("/bff/v1/shell/session").status_code == 403
    assert choose(client, first).status_code == 403
    assert sessions.sessions[SESSION_ID].persona_id is None
    assert sum(req.method == "PATCH" for req in om.requests) == int(phase == "reread")


@pytest.mark.parametrize("fault", ["user", "id", "label", "default", "deleted"])
def test_unverifiable_persona_references_block_selection(fault: str) -> None:
    om = FakeOM()
    target = om.add_persona("first")
    om.assign(target)
    if fault == "user":
        om.me["id"] = "unknown"
    elif fault == "default":
        om.me["defaultPersona"] = om.ref(target, "team")
    elif fault == "deleted":
        om.me["personas"][0]["deleted"] = True
    else:
        om.me["inheritedPersonas"] = [
            {
                **om.ref(om.add_persona("second"), "persona"),
                **({"id": "invalid"} if fault == "id" else {"displayName": 42}),
            }
        ]
    client, sessions = make_shell(om)
    assert client.get("/bff/v1/shell/session").status_code == 502
    assert choose(client, target).status_code == 502
    assert sessions.sessions[SESSION_ID].persona_id is None
    assert all(r.method == "GET" for r in om.requests)

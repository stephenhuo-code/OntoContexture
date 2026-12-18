"""046 V5. Run the existing 042 selection logic against independent in-memory records."""

import pytest
from persona_fixtures import PersonaOM
from shell_helpers import make_shell

SESSION = "/bff/v1/shell/session"
CHOOSE = "/bff/v1/shell/persona"


@pytest.mark.parametrize("has_old", [True, False])
def test_select_system_then_relogin(has_old: bool) -> None:
    om = PersonaOM(2)
    a, b = om.personas.values()
    b["default"] = True
    om.assign(a, inherited=(b,))
    om.set_default(a if has_old else None)
    client, _ = make_shell(om)
    response = client.put(CHOOSE, json={"action": "select", "personaId": b["id"]})
    assert response.status_code == 200
    result = response.json()
    assert result["currentPersona"]["persona"]["id"] == b["id"]
    assert not result["savedAsDefault"] and result["notSavedReason"] == "not_persisted"
    assert client.get(SESSION).json()["currentPersona"]["persona"]["id"] == b["id"]
    new, _ = make_shell(om)
    assert new.get(SESSION).json()["currentPersona"] == {"state": "unselected", "needsChoice": True}
    assert not new.put(CHOOSE, json={"action": "defer"}).json()["currentPersona"]["needsChoice"]
    b["default"] = False
    a["default"] = True
    fresh, _ = make_shell(om)
    current = fresh.get(SESSION).json()["currentPersona"]
    if has_old:
        assert current["persona"]["id"] == b["id"]
    else:
        # Without a prior personal default OM did not persist the system fallback.
        assert current == {"state": "unselected", "needsChoice": True}
    om.assign(a)
    assert fresh.get(SESSION).json()["currentPersona"]["persona"]["id"] == a["id"]
    assert fresh.put(CHOOSE, json={"action": "select", "personaId": b["id"]}).status_code == 409
    om.assign()
    assert fresh.get(SESSION).json()["currentPersona"] == {"state": "none"}

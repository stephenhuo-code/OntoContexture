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


def test_recheck_same_session_overlap_loss_and_regrant() -> None:
    om = PersonaOM(3)
    a, b, c = om.personas.values()
    om.assign(a, b, inherited=(a, c))
    om.set_default(b)
    client, _ = make_shell(om)
    start = client.get(SESSION).json()
    assert [p["id"] for p in start["personas"]] == [a["id"], b["id"], c["id"]]
    assert [p["fixedName"] for p in start["personas"] if p["disambiguate"]] == ["P000", "P002"]
    assert start["currentPersona"]["persona"]["id"] == b["id"]
    assert client.put(CHOOSE, json={"action": "select", "personaId": a["id"]}).status_code == 200
    om.assign(b, inherited=(a, c))
    om.set_default(b)
    assert client.get(SESSION).json()["currentPersona"]["persona"]["id"] == a["id"]
    om.assign(b, inherited=(c,))
    lost = client.get(SESSION).json()
    assert lost["currentPersona"]["persona"]["id"] == b["id"]
    assert not any(p["disambiguate"] for p in lost["personas"])
    before = len(om.calls)
    assert client.put(CHOOSE, json={"action": "select", "personaId": a["id"]}).status_code == 409
    assert all(method == "GET" for method, _ in om.calls[before:])
    b["default"] = True
    assert client.get(SESSION).json()["currentPersona"] == {
        "state": "unselected",
        "needsChoice": True,
    }
    om.assign(inherited=(c,))
    assert client.get(SESSION).json()["currentPersona"]["persona"]["id"] == c["id"]
    om.assign()
    assert client.get(SESSION).json()["currentPersona"] == {"state": "none"}


async def test_shared_current_reloads_identity_before_resolving_and_never_writes() -> None:
    from assets_helpers import om_client
    from bff_fakes import user_context

    from contexture_bff.adapters.om_personas import collisions
    from contexture_bff.adapters.om_shell import ShellService, holdings
    from contexture_bff.app.personas import load_current_persona
    from contexture_core.errors import ContextureError

    om = PersonaOM(2, admin=False)
    a, b = om.personas.values()
    om.assign(a, inherited=(a, b))
    om.set_default(b)
    b["default"] = True
    svc = ShellService(om_client(om))
    svc.collisions = collisions
    ctx = user_context()
    user, prior = await load_current_persona(svc, ctx, persona_id=a["id"], persona_state="selected")
    assert [p["id"] for p in holdings(user)] == [a["id"], b["id"]]
    assert prior.persona_id == a["id"]
    _, login = await load_current_persona(svc, ctx, persona_id=None, persona_state=None)
    assert login.current == {"state": "unselected", "needsChoice": True}
    b["default"] = False
    _, latest = await load_current_persona(svc, ctx, persona_id=None, persona_state=None)
    assert latest.current["persona"]["id"] == b["id"]
    om.assign(a)
    _, lost = await load_current_persona(svc, ctx, persona_id=b["id"], persona_state="selected")
    assert lost.persona_id == a["id"]
    om.me["name"] = "changed"
    with pytest.raises(ContextureError) as denied:
        await load_current_persona(svc, ctx, persona_id=None, persona_state=None)
    assert denied.value.status_code == 403
    assert all(method == "GET" for method, _ in om.calls)

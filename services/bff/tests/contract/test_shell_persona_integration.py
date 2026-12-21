"""045 外壳复用 046 本人重判，核验单体导航读审计。"""

import json
import logging
from unittest.mock import patch

import pytest
from persona_fixtures import PersonaOM
from shell_helpers import make_shell

from contexture_bff.app import personas
from contexture_bff.audit import AUDIT_LOGGER


def test_shell_rechecks_personal_projection_after_loss() -> None:
    om = PersonaOM(2)
    first, second = om.personas.values()
    om.assign(first, inherited=(second,))
    client, _ = make_shell(om)
    root = "/bff/v1/shell"
    with patch.object(
        personas, "load_current_persona", wraps=personas.load_current_persona
    ) as load:
        assert client.get(root + "/session").status_code == 200
        selected = client.put(
            root + "/persona", json={"action": "select", "personaId": first["id"]}
        )
        assert selected.status_code == 200
        om.assign(second)
        refreshed = client.get(root + "/session").json()
        assert [p["id"] for p in refreshed["personas"]] == [second["id"]]
        assert refreshed["currentPersona"]["persona"]["id"] == second["id"]
        assert load.await_count == 2
        assert load.await_args_list[-1].kwargs["persona_id"] == first["id"]
    assert not any(path == "/personas" for _, path in om.calls)


@pytest.mark.parametrize("admin", [True, False])
def test_navigation_success_read_audits_target(
    admin: bool, caplog: pytest.LogCaptureFixture
) -> None:
    om = PersonaOM(1, admin=False)
    target = next(iter(om.personas.values()))
    om.assign(target)
    client, _ = make_shell(om, roles=("admin",) if admin else ("ai-engineer",))
    assert client.get("/bff/v1/shell/session").status_code == 200
    with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER):
        response = client.get("/bff/v1/shell/navigation/" + target["id"])
    assert response.status_code == 200
    assert ("raw" in response.json()) == admin
    [event] = [json.loads(r.message) for r in caplog.records if r.name == AUDIT_LOGGER]
    assert event["resource"]["ref"] == f"persona/{target['id']}/navigation"
    assert event["action"] == "read"
    assert event["result_summary"]["outcome"] == "completed"
    assert event["result_summary"]["caller"] == "shell.navigation"
    assert event["policy_refs"] == ["shell.admin.om" if admin else "shell.current_persona.om"]
    assert event["trace_id"] and event["user_id"]
    assert target["name"] not in caplog.text

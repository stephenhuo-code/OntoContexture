"""042 US2：Persona 切换与“稍后”（data-model 3.2，FR-033、FR-035、FR-036、FR-062）。"""

import json
import logging
from typing import Any

import pytest
from om_fake import FakeOM
from shell_helpers import SESSION_ID, make_shell

from contexture_bff.audit import AUDIT_LOGGER


def setup() -> tuple[FakeOM, dict[str, Any], dict[str, Any]]:
    om = FakeOM()
    qe = om.add_persona("QualityEngineer", display="质量工程师")
    sqe = om.add_persona("SupplierQualityEngineer", display="供应商质量工程师")
    om.assign(qe, inherited=(sqe,))
    return om, qe, sqe


def user_patches(om: FakeOM) -> list[Any]:
    return [r for r in om.requests if r.method == "PATCH" and "/users/" in r.url.path]


def select(client: Any, persona_id: str) -> Any:
    return client.put("/bff/v1/shell/persona", json={"action": "select", "personaId": persona_id})


def test_not_held_is_409_and_does_not_write() -> None:
    om, _, _ = setup()
    other = om.add_persona("Other")
    client, sessions = make_shell(om)
    resp = select(client, other["id"])
    assert resp.status_code == 409, resp.text
    assert resp.json()["code"] == "shell.persona_not_held"
    assert user_patches(om) == []
    assert sessions.sessions[SESSION_ID].persona_id is None


def test_select_writes_session_and_default_then_reads_back() -> None:
    om, qe, _ = setup()
    client, sessions = make_shell(om)
    resp = select(client, qe["id"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["savedAsDefault"] is True
    assert "notSavedReason" not in body
    row = sessions.sessions[SESSION_ID]
    assert (row.persona_id, row.persona_state) == (qe["id"], "selected")
    [patch] = user_patches(om)
    ops = json.loads(patch.content)
    assert ops[0]["path"] == "/defaultPersona"
    assert ops[0]["value"]["id"] == qe["id"]
    assert om.me["defaultPersona"]["id"] == qe["id"]
    # 读回：PATCH 之后再读一次 loggedInUser
    gets = [r for r in om.requests if r.url.path.endswith("/users/loggedInUser")]
    assert om.requests.index(gets[-1]) > om.requests.index(patch)


def test_system_default_not_persisted() -> None:
    om, qe, _ = setup()
    sysdef = om.add_persona("Default", default=True)
    om.assign(qe, sysdef)
    client, sessions = make_shell(om)
    body = select(client, sysdef["id"]).json()
    assert body["savedAsDefault"] is False
    assert body["notSavedReason"] == "not_persisted"
    assert body["currentPersona"]["persona"]["id"] == sysdef["id"]
    assert sessions.sessions[SESSION_ID].persona_state == "selected"


@pytest.mark.parametrize("status", [403, 503])
def test_write_failure_still_switches(status: int) -> None:
    om, qe, _ = setup()
    om.fail_user_patch = status
    client, sessions = make_shell(om)
    resp = select(client, qe["id"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["savedAsDefault"] is False
    assert body["notSavedReason"] == "write_failed"
    assert body["currentPersona"] == {
        "state": "selected",
        "persona": {
            "id": qe["id"],
            "fqn": "QualityEngineer",
            "name": "质量工程师",
            "fixedName": "QualityEngineer",
            "disambiguate": False,
        },
    }
    assert sessions.sessions[SESSION_ID].persona_id == qe["id"]
    assert sessions.sessions[SESSION_ID].persona_state == "selected"
    assert len(user_patches(om)) == 1
    assert om.me["defaultPersona"] is None


@pytest.mark.parametrize("status", [403, 503])
def test_write_failure_keeps_default_and_disambiguates_held_personas(status: int) -> None:
    om, qe, sqe = setup()
    sqe["displayName"] = qe["displayName"]
    om.assign(qe, inherited=(sqe,))
    om.set_default(sqe)
    om.fail_user_patch = status
    client, sessions = make_shell(om)

    resp = select(client, qe["id"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["savedAsDefault"] is False
    assert body["notSavedReason"] == "write_failed"
    assert body["currentPersona"] == {
        "state": "selected",
        "persona": {
            "id": qe["id"],
            "fqn": "QualityEngineer",
            "name": "质量工程师",
            "fixedName": "QualityEngineer",
            "disambiguate": True,
        },
    }
    assert sessions.sessions[SESSION_ID].persona_id == qe["id"]
    assert len(user_patches(om)) == 1
    assert om.me["defaultPersona"] == om.ref(sqe, "persona")
    assert client.get("/bff/v1/shell/session").json()["currentPersona"] == body["currentPersona"]


def test_select_returns_navigation_of_new_persona() -> None:
    om, qe, _ = setup()
    om.documents["persona.QualityEngineer"] = {
        "id": "00000000-0000-0000-0000-00000000d0c1",
        "fullyQualifiedName": "persona.QualityEngineer",
        "data": {
            "askCollateSidebar": [
                {"id": "explore", "isHidden": False},
                {"id": "home", "isHidden": False},
            ]
        },
    }
    client, _ = make_shell(om)
    nav = select(client, qe["id"]).json()["navigation"]
    assert nav["source"] == "persona"
    assert [i["id"] for i in nav["items"]][:2] == ["explore", "home"]


def test_defer_does_not_write() -> None:
    om, _, _ = setup()
    client, sessions = make_shell(om)
    resp = client.put("/bff/v1/shell/persona", json={"action": "defer"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["currentPersona"] == {"state": "unselected", "needsChoice": False}
    assert resp.json()["navigation"]["source"] == "default"
    row = sessions.sessions[SESSION_ID]
    assert (row.persona_id, row.persona_state) == (None, "deferred")
    assert user_patches(om) == []


def test_session_keeps_selection_and_deferral() -> None:
    om, qe, _ = setup()
    om.fail_user_patch = 503  # 默认值保存失败的选择也保留（FR-036）
    client, _ = make_shell(om)
    select(client, qe["id"])
    cur = client.get("/bff/v1/shell/session").json()["currentPersona"]
    assert cur["persona"]["id"] == qe["id"]
    client.put("/bff/v1/shell/persona", json={"action": "defer"})
    cur = client.get("/bff/v1/shell/session").json()["currentPersona"]
    assert cur == {"state": "unselected", "needsChoice": False}


def audit_events(caplog: pytest.LogCaptureFixture) -> list[dict[str, Any]]:
    return [json.loads(r.getMessage()) for r in caplog.records if r.name == AUDIT_LOGGER]


def shell_events(caplog: pytest.LogCaptureFixture, op: str) -> list[dict[str, Any]]:
    out = []
    for r in caplog.records:
        if r.name == "contexture_bff.shell":
            event = json.loads(r.getMessage())
            if event["operation"] == op:
                out.append(event)
    return out


@pytest.mark.parametrize("fail", [None, 503])
def test_write_is_audited(caplog: pytest.LogCaptureFixture, fail: int | None) -> None:
    om, qe, _ = setup()
    om.fail_user_patch = fail
    client, _ = make_shell(om)
    with caplog.at_level(logging.INFO):
        select(client, qe["id"])
    [audit] = audit_events(caplog)
    assert audit["tenant_id"] == "local"
    assert audit["action"] == "write"
    assert audit["resource"]["ref"] == f"PATCH openmetadata:/users/{om.me['id']}"
    [event] = shell_events(caplog, "shell.persona.select")
    assert event["target"] == qe["id"]
    assert event["outcome"] == ("saved" if fail is None else "write_failed")
    assert event["user_id"] and event["trace_id"]


@pytest.mark.parametrize("status", [403, 503])
def test_read_back_failure_after_patch_still_switches(status: int) -> None:
    """PR #7 评审：PATCH 已成功、读回时判断系统默认失败，仍算切换成功，savedAsDefault=false。"""
    om, qe, _ = setup()
    client, sessions = make_shell(om)
    om.fail_persona_read = status
    resp = select(client, qe["id"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["savedAsDefault"] is False
    assert body["notSavedReason"] == "not_persisted"
    assert body["currentPersona"]["persona"]["id"] == qe["id"]
    assert sessions.sessions[SESSION_ID].persona_id == qe["id"]

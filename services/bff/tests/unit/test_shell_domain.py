"""042 US2：当前领域（FR-037、FR-038、FR-062；research R5）。"""

import json
import logging
from typing import Any

import pytest
from om_fake import FakeOM
from shell_helpers import SESSION_ID, make_shell

from contexture_bff.audit import AUDIT_LOGGER


def setup() -> FakeOM:
    om = FakeOM()
    om.add_domain("质量", "质量域")
    om.add_domain("质量.来料检验")
    om.add_domain("生产")
    return om


def put(client: Any, fqn: str | None) -> Any:
    return client.put("/bff/v1/shell/domain", json={"domainFqn": fqn})


def user_patches(om: FakeOM) -> list[list[dict[str, Any]]]:
    return [
        json.loads(r.content)
        for r in om.requests
        if r.method == "PATCH" and "/users/" in r.url.path
    ]


def test_apply_writes_default_domain_and_session() -> None:
    om = setup()
    client, sessions = make_shell(om)
    resp = put(client, "质量.来料检验")
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"currentDomain": {"fqn": "质量.来料检验", "name": "来料检验"}}
    [ops] = user_patches(om)
    assert ops[0]["path"] == "/defaultDomain"
    assert ops[0]["op"] in ("add", "replace")
    assert ops[0]["value"]["type"] == "domain"
    assert sessions.sessions[SESSION_ID].domain_fqn == "质量.来料检验"


def test_clear_removes_default_domain() -> None:
    om = setup()
    client, sessions = make_shell(om)
    put(client, "生产")
    resp = put(client, None)
    assert resp.json() == {"currentDomain": None}
    assert user_patches(om)[-1] == [{"op": "remove", "path": "/defaultDomain"}]
    assert sessions.sessions[SESSION_ID].domain_fqn is None


def test_unknown_domain_is_404_and_session_unchanged() -> None:
    om = setup()
    client, sessions = make_shell(om)
    put(client, "生产")
    resp = put(client, "不存在")
    assert resp.status_code == 404
    assert resp.json()["code"] == "shell.domain_not_found"
    assert sessions.sessions[SESSION_ID].domain_fqn == "生产"


@pytest.mark.parametrize("status", [403, 503])
def test_write_failure_keeps_session(status: int) -> None:
    om = setup()
    client, sessions = make_shell(om)
    put(client, "生产")
    om.fail_user_patch = status
    resp = put(client, "质量")
    assert resp.status_code in (403, 502)
    assert sessions.sessions[SESSION_ID].domain_fqn == "生产"


def test_domains_pages_through_hierarchy_without_domain_filter() -> None:
    om = FakeOM()
    for i in range(105):
        om.add_domain(f"D{i:03d}")
    om.add_domain("D000.子域")
    client, sessions = make_shell(om)
    sessions.sessions[SESSION_ID] = sessions.sessions[SESSION_ID].__class__(
        **{**sessions.sessions[SESSION_ID].__dict__, "domain_fqn": "D001"}
    )
    resp = client.get("/bff/v1/shell/domains")
    assert resp.status_code == 200, resp.text
    domains = resp.json()["domains"]
    assert len(domains) == 105
    assert domains[0] == {
        "fqn": "D000",
        "name": "D000",
        "children": [{"fqn": "D000.子域", "name": "子域", "children": []}],
    }
    calls = [r for r in om.requests if r.url.path.endswith("/domains/hierarchy")]
    assert len(calls) >= 2
    assert all("domain" not in r.url.params for r in calls)


def test_domain_write_is_audited(caplog: pytest.LogCaptureFixture) -> None:
    om = setup()
    client, _ = make_shell(om)
    with caplog.at_level(logging.INFO):
        put(client, "生产")
    audits = [json.loads(r.getMessage()) for r in caplog.records if r.name == AUDIT_LOGGER]
    assert [a["resource"]["ref"] for a in audits] == [f"PATCH openmetadata:/users/{om.me['id']}"]
    events = [
        json.loads(r.getMessage()) for r in caplog.records if r.name == "contexture_bff.shell"
    ]
    [event] = [e for e in events if e["operation"] == "shell.domain.apply"]
    assert (event["target"], event["outcome"]) == ("生产", "saved")

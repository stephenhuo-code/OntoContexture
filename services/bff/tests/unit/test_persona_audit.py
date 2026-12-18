"""Exercise the public 045 audit boundary without duplicating the audit sink."""

import json
import logging
from typing import Any

import pytest
from persona_fixtures import PersonaOM, provide_test_audit
from shell_helpers import make_shell

from contexture_bff import audit
from contexture_bff.api import deps
from contexture_core.auth import RequestContext


def test_audit_decisions(monkeypatch: pytest.MonkeyPatch) -> None:
    provide_test_audit(monkeypatch)
    events: list[dict[str, Any]] = []

    def capture(ctx: RequestContext, **kwargs: Any) -> None:
        events.append({"subject": ctx.user_id, "trace": ctx.trace_id, **kwargs})

    monkeypatch.setattr(audit, "audit_operation", capture, raising=False)
    if hasattr(deps, "SettingsRoute"):
        monkeypatch.setattr(deps, "audit_operation", capture)
    om = PersonaOM(1)
    om.view_all = True
    client, _ = make_shell(om)
    url = "/bff/v1/personas"
    assert client.get(url, params={"q": "private-query"}).status_code == 200
    assert client.post(url, json={"name": "private-body"}).status_code == 503
    assert client.post(url, json={"forbidden": "private-body"}).status_code == 422
    om.admin = False
    assert client.get(url).status_code == 403
    if hasattr(deps, "SettingsRoute"):
        assert [e["outcome"] for e in events] == ["success", "failed", "failed", "denied"]
    else:
        assert [e["outcome"] for e in events] == ["success", "unavailable", "invalid", "denied"]
    for event in events:
        assert event["subject"] == "user-1-id"
        assert event["trace"] and event["target"] and event["basis"]
        assert event["caller"] and event["token_source"] == "session"
        assert event["action"] in ("read", "write")
        assert "private-" not in str(event) and "access-token" not in str(event)


@pytest.mark.parametrize(("view_all", "status"), [(True, 403), (None, 503)])
def test_persona_route_audit(
    caplog: pytest.LogCaptureFixture, view_all: bool | None, status: int
) -> None:
    om = PersonaOM(1)
    om.view_all = view_all
    client, _ = make_shell(om)
    url = "/bff/v1/personas"
    with caplog.at_level(logging.INFO, logger=audit.AUDIT_LOGGER):
        assert client.get(url, params={"q": "private-query"}).status_code == 200
        assert client.post(url, json={"name": "private-body"}).status_code == 503
        om.admin = False
        assert client.get(url).status_code == status
        assert client.post(url, json={"name": "private-body"}).status_code == status
    assert om.calls.count(("GET", f"/permissions/user/{om.me['id']}")) == 2
    assert all(method == "GET" for method, _ in om.calls)
    events = [json.loads(r.message) for r in caplog.records if r.name == audit.AUDIT_LOGGER]
    checks = [e for e in events if e["resource"]["ref"] == "user.self"]
    operations = [e for e in events if e["resource"]["ref"] == url]
    gate = "completed" if view_all else "failed"
    result = "denied" if view_all else "failed"
    assert [e["result_summary"]["outcome"] for e in checks] == [
        "completed",
        "completed",
        gate,
        gate,
    ]
    assert [e["policy_refs"] for e in checks] == [["user.isAdmin"]] * 2 + [["user.ViewAll"]] * 2
    assert [e["result_summary"] for e in operations] == [
        {"caller": caller, "token_source": "session", "operation": action, "outcome": outcome}
        for caller, action, outcome in [
            ("managed", "read", "success"),
            ("create", "write", "failed"),
            ("managed", "read", result),
            ("create", "write", result),
        ]
    ]
    for check, event in zip(checks, operations, strict=True):
        assert check["trace_id"] == event["trace_id"] and event["trace_id"]
        assert event["user_id"] == "user-1-id"
        assert event["policy_refs"] == ["user.isAdmin"]
        assert "private-" not in str(event) and "access-token" not in str(event)
        if event["result_summary"]["outcome"] == "denied":
            assert event["action"] == "authz_deny" and event["decision"] == "deny"

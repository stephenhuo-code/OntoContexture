"""Exercise the public 045 audit boundary without duplicating the audit sink."""
from typing import Any

import pytest
from persona_fixtures import PersonaOM
from shell_helpers import make_shell

from contexture_bff import audit
from contexture_core.auth import RequestContext


def test_audit_decisions(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[dict[str, Any]] = []

    def capture(ctx: RequestContext, **kwargs: Any) -> None:
        events.append({"subject": ctx.user_id, "trace": ctx.trace_id, **kwargs})

    monkeypatch.setattr(audit, "audit_operation", capture, raising=False)
    om = PersonaOM(1)
    client, _ = make_shell(om)
    url = "/bff/v1/personas"
    assert client.get(url, params={"q": "private-query"}).status_code == 200
    assert client.post(url, json={"name": "private-body"}).status_code == 503
    assert client.post(url, json={"forbidden": "private-body"}).status_code == 422
    om.admin = False
    assert client.get(url).status_code == 403
    assert [e["outcome"] for e in events] == ["success", "unavailable", "invalid", "denied"]
    for event in events:
        assert event["subject"] == "user-1-id"
        assert event["trace"] and event["target"] and event["basis"]
        assert event["caller"] and event["token_source"] == "session"
        assert event["action"] in ("read", "write")
        assert "private-" not in str(event) and "access-token" not in str(event)

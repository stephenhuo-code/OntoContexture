import json
import logging

import jsonschema
import pytest
from bff_fakes import user_context
from contract_helpers import CONTRACTS

from contexture_bff import audit


@pytest.mark.parametrize("status", ["completed", "partial", "denied", "failed", "conflict"])
def test_shared_audit(caplog: pytest.LogCaptureFixture, status: str) -> None:
    ctx = user_context()
    with caplog.at_level(logging.INFO, logger=audit.AUDIT_LOGGER):
        audit.audit_operation(
            ctx,
            caller="settings",
            token_source="session",
            basis="user.ViewAll",
            target="user.self.description",
            action="read",
            outcome=status,
        )
    event = json.loads(caplog.records[-1].message)
    jsonschema.validate(event, json.loads((CONTRACTS / "schemas/audit-event.json").read_text()))
    assert event["result_summary"]["outcome"] == status
    assert event["result_summary"]["caller"] == "settings"
    assert event["result_summary"]["token_source"] == "session"
    assert event["policy_refs"] == ["user.ViewAll"]
    assert event["user_id"] == ctx.user_id and event["resource"]["ref"] == "user.self.description"
    assert event["action"] == ("authz_deny" if status == "denied" else "read")
    assert ctx.token not in caplog.text


def test_denied_before_auth_and_no_raw_target(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger=audit.AUDIT_LOGGER):
        audit.audit_operation(
            None,
            caller="settings",
            token_source="unknown",
            basis="session.required",
            target="private@example.org",
            action="write",
            outcome="denied",
        )
    event = json.loads(caplog.records[-1].message)
    assert event["user_id"] is None and event["decision"] == "deny"
    assert "private@" not in caplog.text


@pytest.mark.parametrize(
    ("outcome", "count", "expected"),
    [
        ("completed", 0, 0),
        ("completed", 13, 13),
        ("partial", 3, 3),
        ("completed", None, None),
        ("unverified", 0, None),
        ("failed", 1, None),
        ("denied", 0, None),
        ("completed", -1, None),
        ("completed", True, None),
    ],
)
def test_confirmed_rows(
    caplog: pytest.LogCaptureFixture, outcome: str, count: int | None, expected: int | None
) -> None:
    with caplog.at_level(logging.INFO, logger=audit.AUDIT_LOGGER):
        audit.audit_operation(
            user_context(),
            caller="members",
            token_source="session",
            basis="user.ViewAll",
            target="members.list",
            action="read",
            outcome=outcome,
            row_count=count,
        )
    event = json.loads(caplog.records[-1].message)
    jsonschema.validate(event, json.loads((CONTRACTS / "schemas/audit-event.json").read_text()))
    summary = event["result_summary"]
    if expected is None:
        assert "row_count" not in summary
    else:
        assert summary["row_count"] == expected

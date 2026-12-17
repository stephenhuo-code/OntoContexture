"""写操作审计（FR-010）：结构化日志含 trace_id、tenant_id、user_id，action=write、resource=api +
方法与实际路径。"""

import json
import logging
from pathlib import Path

import jsonschema
import pytest
from bff_fakes import user_context

from contexture_bff.audit import AUDIT_LOGGER, audit_login, audit_write, build_login_audit_event


def test_audit_write_logs_structured_event(caplog: pytest.LogCaptureFixture) -> None:
    ctx = user_context(roles=("admin",))
    with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER):
        audit_write(ctx, method="POST", path="/bff/v1/sources/mock-mes/pipelines/metadata/trigger")
    records = [r for r in caplog.records if r.name == AUDIT_LOGGER]
    assert len(records) == 1
    event = json.loads(records[0].getMessage())
    assert event["action"] == "write"
    assert event["resource"] == {
        "kind": "api",
        "ref": "POST /bff/v1/sources/mock-mes/pipelines/metadata/trigger",
    }
    assert event["tenant_id"] == "local"
    assert event["user_id"] == "user-1-id"
    assert event["agent_id"] == "contexture-bff"
    assert event["token_id"] == "jti-1"
    assert len(event["trace_id"]) == 32
    assert event["source_service"] == "bff"
    assert "access-token" not in records[0].getMessage()


# ---------- 044：登录类审计（contracts/changes.md） ----------


SCHEMA = json.loads(
    (Path(__file__).resolve().parents[4] / "contracts" / "schemas" / "audit-event.json").read_text()
)
CLAIMS = {"sub": "user-1-id", "jti": "jti-9", "azp": "contexture-bff", "preferred_username": "u1"}


@pytest.mark.parametrize(
    ("kind", "ref", "reason", "decision", "policy_refs"),
    [
        ("api", "organization:demo-factory", "not_member", "deny", ["organization:demo-factory"]),
        ("team", "/工厂/质检/QC-A", "team_missing", None, None),
        ("team", "/工厂/质检", "team_not_group", None, None),
        ("team", "/工厂/a::b", "invalid_group_name", None, None),
        ("api", "groups", "groups_claim_missing", None, None),
    ],
)
def test_build_login_audit_event(
    kind: str, ref: str, reason: str, decision: str | None, policy_refs: list[str] | None
) -> None:
    event = build_login_audit_event(
        CLAIMS,
        tenant_id="local",
        trace_id="0" * 32,
        resource_kind=kind,
        ref=ref,
        reason=reason,
        decision=decision,
        policy_refs=policy_refs,
    )
    jsonschema.validate(event, SCHEMA)
    assert event["action"] == "login"
    assert event["source_service"] == "bff"
    assert event["resource"] == {"kind": kind, "ref": ref}
    assert event["reason"] == reason
    assert (event["user_id"], event["token_id"], event["agent_id"]) == (
        "user-1-id",
        "jti-9",
        "contexture-bff",
    )
    assert event.get("decision") == decision
    assert event.get("policy_refs") == policy_refs


def test_login_event_without_jti_uses_placeholder() -> None:
    event = build_login_audit_event(
        {"sub": "u"},
        tenant_id="local",
        trace_id="0" * 32,
        resource_kind="api",
        ref="groups",
        reason="groups_claim_missing",
    )
    jsonschema.validate(event, SCHEMA)
    assert event["token_id"] == "unknown"
    assert event["agent_id"] is None


def test_audit_login_logs(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER):
        audit_login(
            CLAIMS,
            tenant_id="local",
            trace_id="0" * 32,
            resource_kind="team",
            ref="/工厂/质检/QC-A",
            reason="team_missing",
        )
    records = [r for r in caplog.records if r.name == AUDIT_LOGGER]
    assert len(records) == 1
    assert json.loads(records[0].getMessage())["reason"] == "team_missing"

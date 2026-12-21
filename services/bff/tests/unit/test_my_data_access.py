import json
import logging
from collections.abc import Callable
from dataclasses import replace
from typing import Any, cast

import pytest
from bff_fakes import user_context
from fastapi import FastAPI
from my_data_samples import BASE, client

from contexture_bff.api.deps import current_context
from contexture_core.auth import RequestContext


def test_cookie_role_and_authority_are_independent() -> None:
    assert client(cookie=False).get(BASE + "/stats").status_code == 401
    assert client(roles=()).get(BASE + "/stats").status_code == 403
    for roles in (("admin",), ("ai-engineer",)):
        r = client(roles=roles).get(BASE + "/stats")
        assert r.status_code == 503
        assert r.headers["cache-control"] == "private, no-store"
        assert r.json()["code"] == "mydata.unconfigured"


def _identity(value: RequestContext) -> Callable[[], RequestContext]:
    return lambda: value


def test_mismatched_scope_and_cross_origin() -> None:
    for ctx in (
        replace(user_context(), tenant_id="other"),
        replace(user_context(), user_id="other"),
    ):
        c = client()
        cast(FastAPI, c.app).dependency_overrides[current_context] = _identity(ctx)
        assert c.get(BASE + "/stats").status_code == 403
    assert (
        client()
        .post(
            BASE + "/search",
            json={"page": 1, "tab": "owned"},
            headers={"Origin": "https://other.invalid"},
        )
        .status_code
        == 403
    )


def test_audit_only_counts_confirmed_rows_and_fields(caplog: pytest.LogCaptureFixture) -> None:
    from my_data_samples import TABLE, TrustedRead

    from contexture_bff.audit import AUDIT_LOGGER

    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    gate = TrustedRead()
    c = client()
    cast(FastAPI, c.app).state.services.my_data = gate

    def record() -> dict[str, Any]:
        event = [json.loads(x.message) for x in caplog.records if x.name == AUDIT_LOGGER][-1]
        assert event["user_id"] and event["tenant_id"] == "local"
        assert event["agent_id"] and event["trace_id"] and event["occurred_at"]
        assert event["result_summary"]["token_source"] == "session"
        assert event["result_summary"]["caller"]
        return event

    query = {"tab": "owned", "type": "table", "page": 1, "keyword": "private-search"}
    page = c.post(BASE + "/search", json=query).json()
    assert record()["result_summary"]["row_count"] == 1
    ref = page["items"][0]["asset"]
    body = {"search": query, "asset": ref}
    gate.entity.pop("description")
    assert c.post(BASE + "/summary", json=body).status_code == 200
    summary = record()
    assert summary["result_summary"]["row_count"] == 1
    assert summary["result_summary"]["outcome"] == "partial"
    assert TABLE in summary["resource"]["ref"]
    assert "description" not in summary["resource"]["ref"]
    path = BASE + f"/tables/{TABLE}/follow"
    gate.scope = replace(gate.scope, followed_tables=None)
    assert c.get(path).json()["following"] is None
    assert "row_count" not in record()["result_summary"]
    assert (
        c.post(BASE + "/search", json=query | {"tab": "following"}).json()["pageState"]
        == "interrupted"
    )
    assert "row_count" not in record()["result_summary"]
    gate.scope = replace(gate.scope, followed_tables=frozenset())
    assert c.get(path).json()["following"] is False
    assert record()["result_summary"]["row_count"] == 1
    gate.denied = True
    for method in ("GET", "PUT", "DELETE"):
        assert c.request(method, path).status_code == 403
        denied = record()
        assert denied["decision"] == "deny" and denied["policy_refs"] == ["user.personal"]
        assert "row_count" not in denied["result_summary"]
    assert "private-search" not in caplog.text and ref["fqn"] not in caplog.text


def test_empty_page_is_not_unknown(caplog: pytest.LogCaptureFixture) -> None:
    from my_data_samples import TrustedRead, response

    from contexture_bff.audit import AUDIT_LOGGER

    class Empty(TrustedRead):
        async def read(
            self, ctx: RequestContext, path: str, params: dict[str, Any]
        ) -> dict[str, Any]:
            return response()

    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    c = client()
    cast(FastAPI, c.app).state.services.my_data = Empty()
    assert c.post(BASE + "/search", json={"tab": "owned", "page": 1}).json()["items"] == []
    event = [json.loads(x.message) for x in caplog.records if x.name == AUDIT_LOGGER][-1]
    assert event["result_summary"]["row_count"] == 0


def test_all_six_denials_keep_signed_actor_and_operation_only(
    caplog: pytest.LogCaptureFixture,
) -> None:
    from my_data_samples import TABLE, TrustedRead

    from contexture_bff.audit import AUDIT_LOGGER

    gate = TrustedRead()
    gate.denied = True
    c = client()
    cast(FastAPI, c.app).state.services.my_data = gate
    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    path = f"/tables/{TABLE}/follow"
    query = {"tab": "owned", "page": 1, "keyword": "secret-query"}
    asset = {"id": TABLE, "entityType": "table", "fqn": "secret-table-name"}
    operations: list[tuple[str, str, str, dict[str, Any] | None]] = [
        ("POST", "/search", "searchMyData", query),
        ("GET", "/stats", "getMyDataStats", None),
        ("POST", "/summary", "getMyDataSummary", {"search": query, "asset": asset}),
        ("GET", path, "getMyDataFollow", None),
        ("PUT", path, "followMyDataTable", None),
        ("DELETE", path, "unfollowMyDataTable", None),
    ]
    for method, url, caller, body in operations:
        caplog.clear()
        headers = {"X-My-Data-Recheck": "secret-proof"} if caller == "getMyDataFollow" else {}
        result = c.request(method, BASE + url, json=body, headers=headers)
        assert result.status_code == 403 and not gate.params
        records = [json.loads(e.message) for e in caplog.records if e.name == AUDIT_LOGGER]
        assert len(records) == 1
        event = records[0]
        assert event["trace_id"] == result.json()["trace_id"] and event["occurred_at"]
        assert event["user_id"] == "user-1-id" and event["tenant_id"] == "local"
        assert event["agent_id"] and event["policy_refs"] == ["user.personal"]
        assert event["action"] == "authz_deny" and event["decision"] == "deny"
        assert event["resource"]["ref"]
        assert event["result_summary"] == {
            "operation": "write" if method in ("PUT", "DELETE") else "read",
            "outcome": "denied",
            "caller": caller,
            "token_source": "session",
        }
        assert "secret-" not in caplog.text

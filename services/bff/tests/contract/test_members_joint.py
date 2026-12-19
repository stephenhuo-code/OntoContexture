"""公共审计和混合查询联合门禁。随 047 契约测试默认收集。"""

import json
import logging
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, Mock

import httpx
import jsonschema
import pytest
from bff_fakes import user_context
from opentelemetry import trace

from contexture_bff.adapters.om_client import OmClient, apply_domain_rule
from contexture_bff.api.members import create_runtime
from contexture_bff.app.member_access import audit_scope
from contexture_bff.audit import AUDIT_LOGGER
from contexture_core.errors import ContextureError


@pytest.mark.parametrize(
    "index", ["dataAsset", "knowledge_page_search_index", "dataAsset,knowledge_page_search_index"]
)
def test_joint_mixed_query_preserves_exactly_one_page_exception(index: str) -> None:
    original = {
        "must_not": [{"term": {"deleted": True}}],
        "must": [{"term": {"owners.id": "group"}}],
    }
    params, _ = apply_domain_rule(
        "GET",
        "/search/query",
        {"index": index, "query_filter": json.dumps({"query": {"bool": original}})},
        None,
        "D",
        "auto",
    )
    assert params
    result = json.loads(params["query_filter"])["query"]["bool"]
    assert result["must_not"] == original["must_not"]
    assert result["must"][:-1] == original["must"]
    field = "domains.fullyQualifiedName"
    assert result["must"][-1]["bool"]["should"] == [
        {"term": {field: "D"}},
        {"prefix": {field: "D."}},
        {
            "bool": {
                "must": [{"term": {"entityType": "page"}}],
                "must_not": {"exists": {"field": field}},
            }
        },
    ]


@pytest.mark.parametrize(
    "status,count,unknown",
    [(200, 0, False), (200, 2, False), (200, None, True), (403, None, False), (502, None, False)],
)
async def test_joint_actual_audit_and_outbound(
    spans: Any, caplog: pytest.LogCaptureFixture, status: int, count: int | None, unknown: bool
) -> None:
    def reply(req: httpx.Request) -> httpx.Response:
        if status == 502:
            raise httpx.ReadError("sensitive-query")
        return httpx.Response(200, json={"description": "sensitive-profile"})

    ctx = user_context()
    caplog.set_level(logging.INFO)
    async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as http:
        om = OmClient(
            om_url="https://om.invalid",
            exchanger=Mock(exchange=AsyncMock(return_value="test-delegation")),
            http=http,
        )
        runtime = create_runtime(om)
        with trace.get_tracer(__name__).start_as_current_span("members.read"):
            target = {"q": "sensitive-query"}
            event = audit_scope(
                ctx, "listMemberUsers", target, "personal+memberUsers", status, count
            )
            event["unverified"] = unknown
            if status != 403:
                try:
                    await om.request(ctx, "GET", "/users", params=target)
                except ContextureError as exc:
                    assert status == 502 and "sensitive-query" not in str(exc)
                else:
                    assert status != 502
            await runtime.audit(ctx, event)
            trace_id = ctx.trace_id
    records = [json.loads(r.getMessage()) for r in caplog.records if r.name == AUDIT_LOGGER]
    assert len(records) == 1
    actual = records[0]
    schema = Path(__file__).resolve().parents[4] / "contracts/schemas/audit-event.json"
    jsonschema.validate(actual, json.loads(schema.read_text()))
    assert actual["trace_id"] == trace_id and actual["token_id"] == ctx.token_id
    assert actual["action"] == ("authz_deny" if status == 403 else "read")
    summary = actual["result_summary"]
    if count is None:
        assert "row_count" not in summary
    else:
        assert summary["row_count"] == count
    finished = spans.get_finished_spans()
    assert len([s for s in finished if s.name == "openmetadata.request"]) == int(status != 403)
    evidence = caplog.text + str(
        [(s.attributes, [e.attributes for e in s.events]) for s in finished]
    )
    for secret in ("sensitive-query", "sensitive-profile", "test-delegation", ctx.token):
        assert secret not in evidence

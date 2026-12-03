"""T068：网关审计行 → OM mcpExecution（contracts/audit-to-om.md §2，E8 实测的 OM 2.0.3 schema）。"""

import json
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from contexture_bff.jobs.audit_sync import AuditSync, audit_key, parse_rows, to_execution

SERVER_ID = "srv-1"


def row(**over: Any) -> dict[str, Any]:
    base = {
        "time": "2026-12-03T07:00:00.123Z",
        "mcp.method.name": "tools/call",
        "mcp.target": "toolbox",
        "http.status": 200,
        "audit.mcp.tool": "mes_sql",
        "audit.mcp.arguments": {"sql": "SELECT 1"},
        "audit.mcp.rows": 3,
        "audit.user": "engineer1",
        "audit.sub": "sub-1",
        "audit.azp": "contexture-agent-default",
        "audit.tenant": "local",
        "trace.id": "a" * 32,
    }
    base.update(over)
    return base


def hit(r: dict[str, Any]) -> dict[str, Any]:
    return {"_source": {"body": json.dumps(r)}}


def test_parse_filters_toolbox_calls() -> None:
    hits = [
        hit(row()),
        hit(row(**{"mcp.target": "om"})),
        hit(row(**{"mcp.method.name": "tools/list"})),
        {"_source": {"body": "not json"}},
        {"_source": {}},
    ]
    assert parse_rows(hits) == [row()]


def test_mapping_matches_om_schema() -> None:
    e = to_execution(row(), server_id=SERVER_ID, environment="Testing")
    assert e["server"] == {"id": SERVER_ID, "type": "mcpServer"} and e["serverId"] == SERVER_ID
    assert e["timestamp"] == int(
        datetime(2026, 12, 3, 7, 0, 0, 123000, tzinfo=UTC).timestamp() * 1000
    )
    assert e["status"] == "Success" and e.get("errorMessage") is None
    assert e["executedBy"] == "engineer1（sub-1）/ contexture-agent-default"
    assert e["environment"] == "Testing"
    assert e["sessionId"] == "a" * 32
    call = e["toolCalls"][0]
    assert "tool" not in call  # OM 2.0.3：tool 是实体引用，工具不是实体
    assert call["parameters"] == {
        "toolName": "mes_sql",
        "arguments": json.dumps({"sql": "SELECT 1"}, ensure_ascii=False),
    }
    assert call["success"] is True
    assert e["dataAccessed"] == [{"accessType": "Read", "recordCount": 3}]
    assert e["metadata"] == {"audit_key": audit_key(row()), "trace_id": "a" * 32, "tenant": "local"}


def test_failed_and_long_sql() -> None:
    long_sql = "SELECT " + "x" * 5000
    e = to_execution(
        row(**{"http.status": 500, "error": "boom", "audit.mcp.arguments": {"sql": long_sql}}),
        server_id=SERVER_ID,
        environment="Testing",
    )
    assert e["status"] == "Failed" and e["errorMessage"] == "boom"
    assert e["toolCalls"][0]["success"] is False
    assert len(e["toolCalls"][0]["parameters"]["arguments"]) == 2000


def test_audit_key_is_stable_and_distinct() -> None:
    assert audit_key(row()) == audit_key(row())
    assert audit_key(row()) != audit_key(row(time="2026-12-03T07:00:01Z"))


class Backends:
    def __init__(self) -> None:
        self.logs: list[dict[str, Any]] = [row(), row(time="2026-12-03T07:00:05Z")]
        self.executions: list[dict[str, Any]] = []
        self.registered: list[str] = []
        self.searches: list[dict[str, Any]] = []
        self.log_status = 200

    def om(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "PUT" and path.endswith("/services/mcpServices"):
            self.registered.append("service")
            return httpx.Response(200, json={"id": "svc"})
        if request.method == "PUT" and path.endswith("/mcpServers"):
            body = json.loads(request.content)
            self.registered.append(f"server:{len(body['tools'])}")
            return httpx.Response(200, json={"id": SERVER_ID})
        if request.method == "GET" and path.endswith("/mcpExecutions"):
            return httpx.Response(200, json={"data": self.executions})
        if request.method == "POST" and path.endswith("/mcpExecutions"):
            self.executions.append(json.loads(request.content))
            return httpx.Response(201, json={})
        raise AssertionError(path)

    def search(self, request: httpx.Request) -> httpx.Response:
        if self.log_status != 200:
            return httpx.Response(self.log_status)
        self.searches.append(json.loads(request.content))
        return httpx.Response(200, json={"hits": {"hits": [hit(r) for r in self.logs]}})

    def toolbox(self, request: httpx.Request) -> httpx.Response:
        tools = [
            {"name": "doris_ctx_sql", "description": "d", "inputSchema": {}},
            {"name": "list_objects"},
        ]
        return httpx.Response(200, json={"result": {"tools": tools}})


@pytest.fixture
def backends() -> Backends:
    return Backends()


def make(b: Backends) -> AuditSync:
    return AuditSync(
        om=httpx.Client(base_url="http://om/api/v1", transport=httpx.MockTransport(b.om)),
        logs=httpx.Client(
            base_url="http://opensearch:9200", transport=httpx.MockTransport(b.search)
        ),
        toolbox=httpx.Client(
            base_url="http://mcp-toolbox:5000", transport=httpx.MockTransport(b.toolbox)
        ),
        environment="Testing",
    )


def test_register_and_sync_idempotent(backends: Backends) -> None:
    sync = make(backends)
    now = datetime(2026, 12, 3, 7, 5, tzinfo=UTC)
    assert sync.run_once(now) == 2
    assert backends.registered == ["service", "server:2"]
    assert sync.run_once(now) == 0  # 重复运行不产生重复记录
    assert len(backends.executions) == 2
    window = backends.searches[-1]["query"]["bool"]["filter"][0]["range"]["@timestamp"]
    assert window["lte"] == "2026-12-03T07:04:30+00:00"  # 现在 - 30 秒


def test_tool_risk_levels(backends: Backends) -> None:
    seen: list[dict[str, Any]] = []
    original = backends.om

    def om(request: httpx.Request) -> httpx.Response:
        if request.method == "PUT" and request.url.path.endswith("/mcpServers"):
            seen.append(json.loads(request.content))
        return original(request)

    backends.om = om  # type: ignore[method-assign]
    make(backends).register()
    tools = {t["name"]: t["riskLevel"] for t in seen[0]["tools"]}
    assert tools == {"doris_ctx_sql": "High", "list_objects": "Medium"}
    assert seen[0]["service"] == "contexture-ai-gateway" and seen[0]["name"] == "mcp-toolbox"


def test_log_backend_down_raises(backends: Backends) -> None:
    backends.log_status = 503
    with pytest.raises(httpx.HTTPStatusError):
        make(backends).run_once(datetime(2026, 12, 3, 7, 5, tzinfo=UTC))

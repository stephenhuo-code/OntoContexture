"""T079（US4，-m cluster）：Agent 取数可审计（SC-006、FR-024）。

网关访问日志中可按人、Agent、trace 查到，并由审计同步作业写入 OM。

前置：模拟数据已部署（make mock-data），审计同步 CronJob 已运行（每分钟）。
"""

import json
import sys
import time
from pathlib import Path
from typing import Any

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tests"))
from support.cluster import agent_exchange, claims, exchange, logs, port_forward, user_token  # noqa: E402

pytestmark = pytest.mark.cluster
HEADERS = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}


def payload(resp: httpx.Response) -> dict[str, Any]:
    if resp.headers.get("content-type", "").startswith("text/event-stream"):
        return json.loads(
            [line[5:] for line in resp.text.splitlines() if line.startswith("data:")][-1]
        )
    return resp.json()


def call_doris(gateway: str, token: str, sql: str) -> None:
    headers = {**HEADERS, "Authorization": f"Bearer {token}"}
    init = httpx.post(
        f"{gateway}/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "audit", "version": "0"},
            },
        },
        timeout=30,
    )
    if sid := init.headers.get("mcp-session-id"):
        headers["Mcp-Session-Id"] = sid
    body = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": "doris_ctx_sql", "arguments": {"sql": sql}},
    }
    result = payload(httpx.post(f"{gateway}/mcp", headers=headers, json=body, timeout=60))
    assert not result.get("error"), result


def test_agent_query_is_audited_in_gateway_log_and_om() -> None:
    token = agent_exchange(user_token("engineer1", "engineer1"))
    marker = f"SELECT {int(time.time())} AS audit_probe"
    with port_forward("svc/ai-gateway", 8080) as gateway:
        call_doris(gateway, token, marker)
    time.sleep(2)
    entries = [
        json.loads(line) for line in logs("deploy/ai-gateway", since="2m") if line.startswith("{")
    ]
    rows = [
        e
        for e in entries
        if marker in json.dumps(e.get("audit.mcp.arguments", ""), ensure_ascii=False)
    ]
    assert rows, "网关访问日志中没有这次调用"
    row = rows[-1]
    assert row["audit.sub"] == claims(token)["sub"]
    assert row["audit.azp"] == "contexture-agent-default"
    assert row["audit.user"] == "engineer1"
    trace = row.get("trace.id")
    assert trace

    om_token = exchange(user_token("admin1", "admin1"), "contexture-openmetadata")
    headers = {"Authorization": f"Bearer {om_token}"}
    with port_forward("svc/openmetadata", 8585) as om:
        server = httpx.get(
            f"{om}/api/v1/mcpServers/name/contexture-ai-gateway.mcp-toolbox", headers=headers
        )
        deadline = time.monotonic() + 180
        found: list[dict[str, Any]] = []
        while time.monotonic() < deadline and server.status_code == 200:
            now = int(time.time() * 1000)
            data = (
                httpx.get(
                    f"{om}/api/v1/mcpExecutions",
                    headers=headers,
                    params={
                        "serverId": server.json()["id"],
                        "startTs": now - 900_000,
                        "endTs": now,
                        "limit": 1000,
                    },
                )
                .json()
                .get("data", [])
            )
            found = [e for e in data if (e.get("metadata") or {}).get("trace_id") == trace]
            if found:
                break
            time.sleep(10)
            server = httpx.get(
                f"{om}/api/v1/mcpServers/name/contexture-ai-gateway.mcp-toolbox", headers=headers
            )
        assert server.status_code == 200, "审计同步作业没有登记 mcp-toolbox"
        assert len(found) == 1, f"OM 中按 trace 查到 {len(found)} 条（应为 1 条）"
        execution = found[0]
        assert execution["executedBy"].startswith("engineer1（")
        assert execution["toolCalls"][0]["parameters"]["toolName"] == "doris_ctx_sql"
        assert marker in execution["toolCalls"][0]["parameters"]["arguments"]

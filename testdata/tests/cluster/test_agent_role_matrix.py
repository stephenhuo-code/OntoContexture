"""007 T066（cluster，测试环境，宪法 VIII）：网关「角色 × 工具」矩阵。

负责人 2026-12-02 确认，contracts/agent-data-tools.md §4。默认 Agent 以各用户的委托令牌
（azp = contexture-agent-default）列出 /mcp 工具：ai-engineer 可用 Doris（本体实例库与数仓）与 MES；
admin 另加 QMS；business-user 不开放 Agent 取数工具。
"""

import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from support.cluster import agent_exchange, port_forward, user_token

pytestmark = pytest.mark.cluster
HEADERS = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "matrix", "version": "0"},
    },
}
AGENT_TOOLS = {"doris_ctx_sql", "doris_dw_sql", "mes_sql", "qms_sql"}
EXPECTED = {
    "engineer1": {"doris_ctx_sql", "doris_dw_sql", "mes_sql"},
    "admin1": {"doris_ctx_sql", "doris_dw_sql", "mes_sql", "qms_sql"},
    "user1": set(),
}


@pytest.fixture(scope="module")
def gateway() -> Iterator[str]:
    with port_forward("svc/ai-gateway", 8080) as url:
        yield url


def payload(resp: httpx.Response) -> dict[str, Any]:
    if resp.headers.get("content-type", "").startswith("text/event-stream"):
        return json.loads(
            [line[5:] for line in resp.text.splitlines() if line.startswith("data:")][-1]
        )
    return resp.json()


def listed(gateway: str, token: str) -> set[str]:
    headers = {**HEADERS, "Authorization": f"Bearer {token}"}
    init = httpx.post(f"{gateway}/mcp", json=INIT, headers=headers, timeout=30)
    assert init.status_code == 200, init.text
    if sid := init.headers.get("mcp-session-id"):
        headers["Mcp-Session-Id"] = sid
    httpx.post(
        f"{gateway}/mcp",
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        headers=headers,
        timeout=30,
    )
    body = payload(
        httpx.post(
            f"{gateway}/mcp",
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            headers=headers,
            timeout=30,
        )
    )
    return {t["name"] for t in body["result"]["tools"]} & AGENT_TOOLS


@pytest.mark.parametrize(("user", "expected"), EXPECTED.items())
def test_role_tool_matrix(gateway: str, user: str, expected: set[str]) -> None:
    assert listed(gateway, agent_exchange(user_token(user, user))) == expected


def test_denied_tool_call_is_rejected(gateway: str) -> None:
    token = agent_exchange(user_token("engineer1", "engineer1"))
    headers = {**HEADERS, "Authorization": f"Bearer {token}"}
    init = httpx.post(f"{gateway}/mcp", json=INIT, headers=headers, timeout=30)
    if sid := init.headers.get("mcp-session-id"):
        headers["Mcp-Session-Id"] = sid
    call = {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {"name": "qms_sql", "arguments": {"sql": "SELECT 1"}},
    }
    body = payload(httpx.post(f"{gateway}/mcp", json=call, headers=headers, timeout=30))
    assert body.get("error") or body.get("result", {}).get("isError"), body

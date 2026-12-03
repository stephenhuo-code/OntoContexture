"""AI 网关策略测试（T062，ADR-0013）：令牌受众校验、按角色授权工具、审计记录。

针对本地集群运行（make up、make seed 之后）：uv run pytest -m cluster deploy/components/ai-gateway
"""

import json
import time
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from support.cluster import (
    agent_exchange,
    agent_llm_key,
    claims,
    exchange,
    logs,
    port_forward,
    user_token,
)
from support.keycloak import audiences

pytestmark = pytest.mark.cluster

INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "policy-test", "version": "0"},
    },
}
HEADERS = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}


@pytest.fixture(scope="module")
def gateway() -> Iterator[str]:
    with port_forward("svc/ai-gateway", 8080) as url:
        yield url


@pytest.fixture(scope="module")
def gateway_token() -> str:
    return exchange(user_token("user1", "user1"))


def rpc(
    gateway: str, token: str | None, body: dict[str, Any], session: str | None = None
) -> httpx.Response:
    headers = dict(HEADERS)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if session:
        headers["Mcp-Session-Id"] = session
    return httpx.post(f"{gateway}/mcp", json=body, headers=headers, timeout=30)


def payload(resp: httpx.Response) -> dict[str, Any]:
    """Streamable HTTP 可能以 SSE 返回：取最后一个 data 行。"""
    if resp.headers.get("content-type", "").startswith("text/event-stream"):
        data = [line[5:].strip() for line in resp.text.splitlines() if line.startswith("data:")]
        return json.loads(data[-1])
    return resp.json()


def call_tool(gateway: str, token: str, name: str, args: dict[str, Any]) -> dict[str, Any]:
    init = rpc(gateway, token, INIT)
    assert init.status_code == 200, init.text
    session = init.headers.get("mcp-session-id")
    rpc(gateway, token, {"jsonrpc": "2.0", "method": "notifications/initialized"}, session)
    body = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": name, "arguments": args},
    }
    return payload(rpc(gateway, token, body, session))


def test_no_token_is_rejected(gateway: str) -> None:
    assert rpc(gateway, None, INIT).status_code == 401


def test_login_token_without_exchange_is_rejected(gateway: str) -> None:
    """登录令牌受众含多个客户端；未经交换的令牌也可通过受众校验，但 azp 为 bff 本身。
    这里验证受众完全不符的令牌被拒绝：交换到 contexture-bff 受众的令牌。"""
    wrong = exchange(user_token("user1", "user1"), audience="contexture-bff")
    assert "contexture-ai-gateway" not in audiences(claims(wrong))
    assert rpc(gateway, wrong, INIT).status_code in (401, 403)


def test_exchanged_token_can_list_objects(gateway: str, gateway_token: str) -> None:
    assert audiences(claims(gateway_token)) == ["contexture-ai-gateway"]
    result = call_tool(
        gateway, gateway_token, "list_objects", {"type_key": "equipment", "limit": 3}
    )
    assert "error" not in result, result
    # MCP Toolbox 每行返回一个文本块（JSON 对象）
    rows = [json.loads(c["text"]) for c in result["result"]["content"]]
    assert len(rows) == 3
    assert rows[0]["code"] == "CNC-01"


def test_audit_records_who_called_what(gateway: str, gateway_token: str) -> None:
    call_tool(gateway, gateway_token, "list_objects", {"type_key": "equipment", "limit": 2})
    time.sleep(1)
    token_claims = claims(gateway_token)
    entries = [json.loads(line) for line in logs("deploy/ai-gateway") if line.startswith("{")]
    calls = [e for e in entries if e.get("audit.mcp.tool") == "list_objects"]
    assert calls, "网关日志中没有 list_objects 的审计记录"
    last = calls[-1]
    assert last["audit.sub"] == token_claims["sub"]
    assert last["audit.azp"] == "contexture-bff"
    assert last["audit.user"] == "user1"
    assert last["audit.tenant"] == "local"
    assert last["audit.mcp.arguments"] == {"type_key": "equipment", "limit": 2}
    assert last["audit.mcp.rows"] == 2
    assert last.get("trace.id") or last.get("trace_id"), last


# ---------- 007（T041，E4 / E5）：OM 内置 MCP、Agent 身份校验、模型入口虚拟 key ----------
OM_READ_TOOLS = {
    "search_metadata",
    "semantic_search",
    "get_entity_details",
    "get_entity_lineage",
    "get_user_context",
}


def om_rpc(
    gateway: str, token: str | None, body: dict[str, Any], session: str | None = None
) -> httpx.Response:
    headers = dict(HEADERS)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if session:
        headers["Mcp-Session-Id"] = session
    return httpx.post(f"{gateway}/om-mcp", json=body, headers=headers, timeout=60)


def om_session(gateway: str, token: str) -> str | None:
    init = om_rpc(gateway, token, INIT)
    assert init.status_code == 200, init.text
    session = init.headers.get("mcp-session-id")
    om_rpc(gateway, token, {"jsonrpc": "2.0", "method": "notifications/initialized"}, session)
    return session


@pytest.fixture(scope="module")
def agent_token() -> str:
    """engineer1 的委托令牌：Agent 以自身客户端交换（sub = 人，azp = contexture-agent-default）。"""
    return agent_exchange(user_token("engineer1", "engineer1"))


def test_agent_sees_only_om_read_tools(gateway: str, agent_token: str) -> None:
    session = om_session(gateway, agent_token)
    listed = payload(
        om_rpc(gateway, agent_token, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, session)
    )
    names = {t["name"] for t in listed["result"]["tools"]}
    assert names == OM_READ_TOOLS, names


def test_om_tool_runs_as_the_user(gateway: str, agent_token: str) -> None:
    session = om_session(gateway, agent_token)
    body = {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {"name": "get_user_context", "arguments": {}},
    }
    result = payload(om_rpc(gateway, agent_token, body, session))
    assert "error" not in result, result
    assert "engineer1" in json.dumps(result, ensure_ascii=False)


def test_om_write_tool_denied(gateway: str, agent_token: str) -> None:
    session = om_session(gateway, agent_token)
    body = {
        "jsonrpc": "2.0",
        "id": 4,
        "method": "tools/call",
        "params": {
            "name": "patch_entity",
            "arguments": {"entityType": "table", "entityFqn": "x", "patch": "[]"},
        },
    }
    result = payload(om_rpc(gateway, agent_token, body, session))
    assert "error" in result or result.get("result", {}).get("isError"), result


def test_non_agent_azp_denied_om_tools(gateway: str, gateway_token: str) -> None:
    """BFF 交换的令牌（azp = contexture-bff）不能使用 Agent 工具。"""
    session = om_session(gateway, gateway_token)
    listed = payload(
        om_rpc(gateway, gateway_token, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, session)
    )
    assert listed["result"]["tools"] == []


def test_om_route_requires_token(gateway: str) -> None:
    assert om_rpc(gateway, None, INIT).status_code == 401


def test_llm_route_requires_virtual_key(gateway: str, agent_token: str) -> None:
    body = {"model": "any", "messages": [{"role": "user", "content": "ping"}], "max_tokens": 1}
    assert httpx.post(f"{gateway}/v1/chat/completions", json=body, timeout=60).status_code == 401
    wrong = httpx.post(
        f"{gateway}/v1/chat/completions",
        json=body,
        headers={"Authorization": "Bearer nope"},
        timeout=60,
    )
    assert wrong.status_code == 401
    # Keycloak 令牌不是虚拟 key
    jwt_call = httpx.post(
        f"{gateway}/v1/chat/completions",
        json=body,
        headers={"Authorization": f"Bearer {agent_token}"},
        timeout=60,
    )
    assert jwt_call.status_code == 401
    ok = httpx.post(
        f"{gateway}/v1/chat/completions",
        json=body,
        headers={"Authorization": f"Bearer {agent_llm_key()}"},
        timeout=120,
    )
    assert ok.status_code == 200, ok.text[:300]

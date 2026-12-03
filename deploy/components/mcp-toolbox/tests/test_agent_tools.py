"""007 T065（cluster）：平台工具 doris_ctx_sql 在 Toolbox 上可用，且只读（宪法 Phase 1）。"""

import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from support.cluster import port_forward

pytestmark = pytest.mark.cluster
HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
    "Host": "mcp-toolbox",
}


@pytest.fixture(scope="module")
def toolbox() -> Iterator[str]:
    with port_forward("svc/mcp-toolbox", 5000) as url:
        yield url


def rpc(toolbox: str, method: str, params: dict[str, Any]) -> dict[str, Any]:
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    resp = httpx.post(f"{toolbox}/mcp", json=body, headers=HEADERS, timeout=60, trust_env=False)
    assert resp.status_code == 200, resp.text
    if resp.headers.get("content-type", "").startswith("text/event-stream"):
        return json.loads(
            [line[5:] for line in resp.text.splitlines() if line.startswith("data:")][-1]
        )
    return resp.json()


def test_platform_tool_listed(toolbox: str) -> None:
    names = {t["name"] for t in rpc(toolbox, "tools/list", {})["result"]["tools"]}
    assert "doris_ctx_sql" in names


def test_doris_ctx_sql_reads(toolbox: str) -> None:
    result = rpc(
        toolbox, "tools/call", {"name": "doris_ctx_sql", "arguments": {"sql": "SELECT 1 AS one"}}
    )
    assert not result["result"].get("isError"), result
    assert json.loads(result["result"]["content"][0]["text"]) == {"one": 1}


def test_doris_ctx_sql_rejects_writes(toolbox: str) -> None:
    for sql in ("CREATE TABLE ctx_probe (a INT)", "DROP DATABASE information_schema"):
        result = rpc(toolbox, "tools/call", {"name": "doris_ctx_sql", "arguments": {"sql": sql}})
        assert result.get("error") or result["result"].get("isError"), (sql, result)

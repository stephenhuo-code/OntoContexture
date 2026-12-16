"""OM MCP 可用性检查（031 FR-011，research R12）。

按 MCP 协议依次执行 initialize → tools/list → 调用 search_metadata，结论分三种：
成功、404（MCP 应用未启用）、401/403（令牌不被接受）。
先用测试用户经令牌交换得到的 OM 受众令牌；被拒时改用环境变量 OM_MCP_PAT 给出的个人访问令牌重试一次。
两种都失败时退出码 1（FR-011 判为未满足，交负责人决定，不改 OM）。令牌不打印。

用法：python -m tools.om_mcp_check --om-url http://openmetadata:8585 [--user admin1]
"""

import argparse
import json
import os
import sys
from dataclasses import dataclass
from typing import Any

import httpx

OM_AUDIENCE = "contexture-openmetadata"
ACCEPT = "application/json, text/event-stream"


@dataclass
class Result:
    outcome: str  # ok | disabled | unauthorized | error
    detail: str


class _Http(Exception):
    def __init__(self, status: int) -> None:
        self.status = status


def _parse(resp: httpx.Response) -> dict[str, Any]:
    text = resp.text
    if resp.headers.get("content-type", "").startswith("text/event-stream"):
        text = "".join(
            line.removeprefix("data:").strip()
            for line in text.splitlines()
            if line.startswith("data:")
        )
    return dict(json.loads(text))


def _rpc(http: httpx.Client, token: str, msg_id: int | None, method: str, params: Any) -> Any:
    msg: dict[str, Any] = {"jsonrpc": "2.0", "method": method, "params": params}
    if msg_id is not None:
        msg["id"] = msg_id
    resp = http.post(
        "/mcp",
        json=msg,
        headers={"Authorization": f"Bearer {token}", "Accept": ACCEPT},
    )
    if resp.status_code >= 400:
        raise _Http(resp.status_code)
    if msg_id is None:
        return None
    body = _parse(resp)
    if "error" in body:
        raise RuntimeError(f"{method}：{body['error'].get('message')}")
    return body.get("result")


def check(http: httpx.Client, token: str) -> Result:
    try:
        init = _rpc(
            http,
            token,
            1,
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "contexture-om-mcp-check", "version": "1"},
            },
        )
        _rpc(http, token, None, "notifications/initialized", {})
        tools = _rpc(http, token, 2, "tools/list", {}) or {}
        names = sorted(t.get("name") for t in tools.get("tools") or [])
        if "search_metadata" not in names:
            return Result("error", f"tools/list 中没有 search_metadata（共 {len(names)} 个工具）")
        call = _rpc(
            http,
            token,
            3,
            "tools/call",
            {"name": "search_metadata", "arguments": {"query": "*", "limit": 1}},
        )
        if (call or {}).get("isError"):
            text = "".join(c.get("text", "") for c in call.get("content") or [])
            return Result("error", f"search_metadata 返回错误：{text[:200]}")
        server = ((init or {}).get("serverInfo") or {}).get("name")
        return Result(
            "ok", f"MCP 可用（服务 {server}，{len(names)} 个工具，search_metadata 调用成功）"
        )
    except _Http as e:
        if e.status == 404:
            return Result("disabled", "HTTP 404：OM 的 MCP 应用未启用（/mcp 不可用）")
        if e.status in (401, 403):
            return Result("unauthorized", f"HTTP {e.status}：令牌不被 OM MCP 接受")
        return Result("error", f"HTTP {e.status}")
    except (RuntimeError, ValueError, httpx.HTTPError) as e:
        return Result("error", str(e))


def exchanged_token(user: str) -> str:
    """测试用户登录后交换为 OM 受众令牌（同 e2e 测试的做法；测试用户口令与用户名相同）。"""
    from tests.support.cluster import exchange, user_token

    return exchange(user_token(user, user), OM_AUDIENCE)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="OM MCP 可用性检查（031）")
    parser.add_argument("--om-url", default=os.environ.get("CTX_OM_URL", "http://localhost:8585"))
    parser.add_argument("--user", default="admin1", help="测试用户（令牌交换）")
    args = parser.parse_args(argv)
    with httpx.Client(base_url=args.om_url, timeout=60) as http:
        first = check(http, exchanged_token(args.user))
        print(f"交换令牌（{args.user}）：{first.outcome}，{first.detail}")
        if first.outcome == "ok":
            return 0
        pat = os.environ.get("OM_MCP_PAT")
        if not pat:
            print("未提供 OM_MCP_PAT，无法用个人访问令牌重试；结论：MCP 检查未通过")
            return 1
        second = check(http, pat)
        print(f"个人访问令牌：{second.outcome}，{second.detail}")
    print("结论：" + ("通过（经个人访问令牌）" if second.outcome == "ok" else "MCP 检查未通过"))
    return 0 if second.outcome == "ok" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

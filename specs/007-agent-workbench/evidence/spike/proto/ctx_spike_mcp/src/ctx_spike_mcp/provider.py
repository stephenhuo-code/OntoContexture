"""007 实验原型（E4）：为发往 AI 网关的 MCP 连接注入委托令牌。

1. 取 runner 的服务端令牌（Omnigent 为会话所有者签发，sub = 用户）；
2. 以它向 BFF（实验桩）换取该用户的主体令牌；BFF 经 Omnigent /v1/me 核验身份；
3. 以 Agent 客户端做标准令牌交换，得到受众为 contexture-ai-gateway 的令牌（sub = 人，azp = Agent）。
令牌不写盘、不写日志。
"""
from __future__ import annotations

import logging
import os
from collections.abc import Mapping
from typing import Any

import httpx

log = logging.getLogger("ctx-spike-mcp")


class SessionExpired(RuntimeError):
    """织境登录已过期：主体令牌接口返回 401。"""


def _runner_token() -> str:
    from omnigent.runner._entry import _make_auth_token_factory  # 私有接口：实验确认可行性，生产需上游公开

    factory = _make_auth_token_factory()
    token = factory() if factory else None
    if not token:
        raise RuntimeError("runner 没有服务端身份令牌")
    return token


def headers(config: Any) -> Mapping[str, str] | None:
    try:
        return _headers(config)
    except Exception as exc:
        log.warning("ctx-spike-mcp provider failed: %s: %s", type(exc).__name__, str(exc)[:200])
        raise


def _headers(config: Any) -> Mapping[str, str] | None:
    url = getattr(config, "url", None) or ""
    gateway = os.environ.get("CTX_GATEWAY_MCP_URL", "")
    if not gateway or not url.startswith(gateway):
        return None
    r = httpx.post(os.environ["CTX_SUBJECT_TOKEN_URL"], headers={"Authorization": f"Bearer {_runner_token()}"}, timeout=10)
    if r.status_code == 401:
        raise SessionExpired("auth.session_expired")
    r.raise_for_status()
    x = httpx.post(os.environ["CTX_TOKEN_URL"], timeout=10, data={
        "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
        "client_id": os.environ["CTX_AGENT_CLIENT_ID"], "client_secret": os.environ["CTX_AGENT_CLIENT_SECRET"],
        "subject_token": r.json()["subject_token"],
        "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
        "audience": "contexture-ai-gateway",
        "requested_token_type": "urn:ietf:params:oauth:token-type:access_token"})
    x.raise_for_status()
    log.info("delegated token issued for gateway MCP")
    return {"Authorization": f"Bearer {x.json()['access_token']}"}

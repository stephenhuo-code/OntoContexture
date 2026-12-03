"""Omnigent 服务端的能力拦截中间件（ASGI，contracts/omnigent-proxy.md §3）。

按共享策略 contracts/agent/omnigent-proxy-policy.yaml 放行；其余 HTTP 返回 403
``agent.capability_not_enabled``，WebSocket 以 4403 关闭。runner 与托管主机的回调按策略中的
回调清单放行，凭证由 Omnigent 自身校验。与 BFF 代理两层独立生效。
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Awaitable, Callable, Iterable
from typing import Any

from contexture_core.agent_policy import WS, AgentPolicy
from contexture_omnigent.auth import unverified_issuer

Scope = dict[str, Any]
Message = dict[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

log = logging.getLogger(__name__)


def _header(scope: Scope, name: bytes) -> bytes | None:
    return next((v for k, v in scope.get("headers", []) if k.lower() == name), None)


def _bearer(scope: Scope) -> str | None:
    raw = _header(scope, b"authorization")
    if raw is None or raw[:7].lower() != b"bearer ":
        return None
    return raw[7:].decode("latin-1").strip() or None


async def _read_body(receive: Receive) -> bytes:
    chunks: list[bytes] = []
    while True:
        message = await receive()
        chunks.append(message.get("body", b""))
        if not message.get("more_body"):
            return b"".join(chunks)


class Guard:
    def __init__(self, app: ASGIApp, policy: AgentPolicy, *, agent_ids: Iterable[str]) -> None:
        self.app = app
        self.policy = policy
        self.agent_ids = frozenset(agent_ids)

    @classmethod
    def from_env(cls, app: ASGIApp, *, resolve_agent_id: Callable[[str], str]) -> Guard:
        policy = AgentPolicy.load(os.environ.get("CTX_AGENT_POLICY") or None)
        return cls(app, policy, agent_ids=[resolve_agent_id(n) for n in policy.agent_names()])

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        method = WS if scope["type"] == "websocket" else str(scope.get("method", "GET")).upper()
        path = self._path(scope)
        if self._is_callback(scope, method, path):
            await self.app(scope, receive, send)
            return
        route = self.policy.match_user(method, path)
        if route is None:
            await self._deny(scope, send, method, path, "path_not_allowed")
            return
        if route.body_rule is None:
            await self.app(scope, receive, send)
            return
        body = await _read_body(receive)
        reason = self.policy.check_body(route.body_rule, body, agent_ids=self.agent_ids)
        if reason:
            await self._deny(scope, send, method, path, reason)
            return
        await self.app(scope, _replay(body, receive), send)

    @staticmethod
    def _path(scope: Scope) -> str:
        path = str(scope.get("path", ""))
        root = str(scope.get("root_path", "")).rstrip("/")
        if root and path.startswith(root + "/"):
            return path[len(root) :]
        return path

    def _is_callback(self, scope: Scope, method: str, path: str) -> bool:
        if self.policy.match_callback("runner_binding", method, path):
            return True
        if _header(scope, self.policy.host_token_header.encode()) is not None:
            return self.policy.match_callback("host_token", method, path)
        token = _bearer(scope)
        if token is not None and unverified_issuer(token) == self.policy.runner_token_issuer:
            allowed = self.policy.match_callback("runner_token", method, path)
            if not allowed:
                log.warning("runner 请求的路径不在回调清单中：%s %s", method, path)
            return allowed
        return False

    async def _deny(self, scope: Scope, send: Send, method: str, path: str, reason: str) -> None:
        log.info("guard deny %s %s: %s", method, path, reason)
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 4403})
            return
        payload = {
            "code": self.policy.deny_code,
            "message": "该能力本期未开放",
            "trace_id": "",
            "details": {"reason": reason},
        }
        await send(
            {
                "type": "http.response.start",
                "status": 403,
                "headers": [(b"content-type", b"application/json")],
            }
        )
        await send(
            {"type": "http.response.body", "body": json.dumps(payload, ensure_ascii=False).encode()}
        )


def _replay(body: bytes, receive: Receive) -> Receive:
    sent = False

    async def replay() -> Message:
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return await receive()

    return replay

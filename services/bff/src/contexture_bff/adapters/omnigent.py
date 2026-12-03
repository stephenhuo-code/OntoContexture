"""Omnigent 原始 REST 客户端（007 research R2–R4；E2 在 v0.24.0 实测）。

BFF 以用户委托令牌（受众 ``contexture-omnigent``）调用 Omnigent；会话只用默认 Agent 与托管沙箱。
错误映射：404 → agent.session_not_found；403 → agent.capability_not_enabled；
401 → auth.session_expired；其余失败与网络错误 → 502 agent.unavailable。
数据全部来自 Omnigent，不返回示例数据。
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

import httpx

from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

WORKBENCH_PATH = "/agents/workbench/c/{session_id}"


class Exchanger(Protocol):
    async def exchange(self, subject_token: str, audience: str) -> str: ...


@dataclass(frozen=True)
class AssistantSession:
    session_id: str
    title: str
    updated_at: datetime
    status: str
    workbench_path: str


@dataclass(frozen=True)
class SessionPage:
    items: list[AssistantSession]
    next_cursor: str | None


def _error(status: int) -> ContextureError:
    if status == 404:
        return ContextureError("agent.session_not_found", "会话不存在或无权访问", status_code=404)
    if status == 403:
        return ContextureError("agent.capability_not_enabled", "该能力本期未开放", status_code=403)
    if status == 401:
        return ContextureError("auth.session_expired", "登录已过期，请重新登录", status_code=401)
    return ContextureError(
        "agent.unavailable",
        "Agent 服务暂时不可用",
        status_code=502,
        details={"upstream": "omnigent"},
    )


def upstream_unavailable() -> ContextureError:
    return _error(502)


def _timestamp(value: Any) -> datetime:
    if isinstance(value, int | float) and value > 0:
        return datetime.fromtimestamp(value, tz=UTC)
    return datetime.now(tz=UTC)


def _session(raw: dict[str, Any], title: str | None = None) -> AssistantSession:
    sid = str(raw["id"])
    return AssistantSession(
        session_id=sid,
        title=raw.get("title") or title or "",
        updated_at=_timestamp(raw.get("updated_at") or raw.get("created_at")),
        status=str(raw.get("status", "")),
        workbench_path=WORKBENCH_PATH.format(session_id=sid),
    )


class OmnigentClient:
    def __init__(
        self,
        *,
        base_url: str,
        exchanger: Exchanger,
        audience: str,
        agent_name: str,
        http: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.exchanger = exchanger
        self.audience = audience
        self.agent_name = agent_name
        self.http = http or httpx.AsyncClient(
            base_url=self.base_url, timeout=httpx.Timeout(30, read=None)
        )
        self._agent_id: str | None = None
        self._agent_lock = asyncio.Lock()

    async def headers(self, ctx: RequestContext) -> dict[str, str]:
        token = await self.exchanger.exchange(ctx.token, self.audience)
        return {"Authorization": f"Bearer {token}"}

    async def _request(
        self, ctx: RequestContext, method: str, path: str, **kwargs: Any
    ) -> httpx.Response:
        headers = await self.headers(ctx)
        try:
            resp = await self.http.request(
                method, f"{self.base_url}{path}", headers=headers, **kwargs
            )
        except httpx.HTTPError as exc:
            raise upstream_unavailable() from exc
        if resp.status_code >= 400:
            raise _error(resp.status_code)
        return resp

    async def whoami(self, bearer: str) -> str | None:
        """以调用方自带的令牌（如 runner 令牌）调用 ``GET /v1/me``；令牌无效返回 None。"""
        try:
            resp = await self.http.get(
                f"{self.base_url}/v1/me", headers={"Authorization": f"Bearer {bearer}"}
            )
        except httpx.HTTPError as exc:
            raise upstream_unavailable() from exc
        if resp.status_code in (401, 403, 404):
            return None
        if resp.status_code != 200:
            raise upstream_unavailable()
        user_id = resp.json().get("user_id")
        return str(user_id) if isinstance(user_id, str) and user_id else None

    async def agent_id(self, ctx: RequestContext) -> str:
        async with self._agent_lock:
            if self._agent_id is None:
                resp = await self._request(ctx, "GET", "/v1/agents", params={"limit": 1000})
                found = [a for a in resp.json().get("data", []) if a.get("name") == self.agent_name]
                if not found:
                    raise ContextureError(
                        "agent.unavailable",
                        "默认 Agent 未登记",
                        status_code=502,
                        details={"agent": self.agent_name},
                    )
                self._agent_id = str(found[0]["id"])
            return self._agent_id

    async def list_sessions(
        self, ctx: RequestContext, *, limit: int, cursor: str | None
    ) -> SessionPage:
        params: dict[str, Any] = {
            "visibility": "mine",
            "sort_by": "updated_at",
            "order": "desc",
            "limit": limit,
        }
        if cursor:
            params["after"] = cursor
        body = (await self._request(ctx, "GET", "/v1/sessions", params=params)).json()
        items = [_session(raw) for raw in body.get("data", [])]
        return SessionPage(
            items=items, next_cursor=body.get("last_id") if body.get("has_more") else None
        )

    async def create_session(self, ctx: RequestContext, *, title: str | None) -> AssistantSession:
        payload: dict[str, Any] = {"agent_id": await self.agent_id(ctx)}
        if title:
            payload["title"] = title
        payload.update({"host_type": "managed", "sandbox_provider": "kubernetes"})
        resp = await self._request(ctx, "POST", "/v1/sessions", json=payload)
        return _session(resp.json(), title=title)

    async def items(
        self, ctx: RequestContext, session_id: str, *, after: str | None, limit: int
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"order": "asc", "limit": limit}
        if after:
            params["after"] = after
        resp = await self._request(ctx, "GET", f"/v1/sessions/{session_id}/items", params=params)
        data: list[Any] = resp.json().get("data", [])
        return [item for item in data if isinstance(item, dict)]

    async def send_message(self, ctx: RequestContext, session_id: str, text: str) -> str:
        event = {
            "type": "message",
            "data": {"role": "user", "content": [{"type": "input_text", "text": text}]},
        }
        resp = await self._request(ctx, "POST", f"/v1/sessions/{session_id}/events", json=event)
        return str(resp.json().get("pending_id", ""))

    async def interrupt(self, ctx: RequestContext, session_id: str) -> None:
        await self._request(
            ctx, "POST", f"/v1/sessions/{session_id}/events", json={"type": "interrupt", "data": {}}
        )

    async def open_stream(
        self, ctx: RequestContext, session_id: str, *, last_event_id: str | None
    ) -> AsyncIterator[bytes]:
        """先确认流已建立（以便在响应开始前返回 404 等错误），再返回字节迭代器。"""
        headers = await self.headers(ctx)
        headers["Accept"] = "text/event-stream"
        if last_event_id:
            headers["Last-Event-ID"] = last_event_id
        request = self.http.build_request(
            "GET", f"{self.base_url}/v1/sessions/{session_id}/stream", headers=headers
        )
        try:
            resp = await self.http.send(request, stream=True)
        except httpx.HTTPError as exc:
            raise upstream_unavailable() from exc
        if resp.status_code != 200:
            await resp.aclose()
            raise _error(resp.status_code)

        async def chunks() -> AsyncIterator[bytes]:
            try:
                async for chunk in resp.aiter_bytes():
                    yield chunk
            except httpx.HTTPError:
                return
            finally:
                await resp.aclose()

        return chunks()

    async def stream(
        self, ctx: RequestContext, session_id: str, *, last_event_id: str | None
    ) -> AsyncIterator[bytes]:
        async for chunk in await self.open_stream(ctx, session_id, last_event_id=last_event_id):
            yield chunk

    def connect_ws(self, path: str, query: str, headers: dict[str, str]) -> Any:
        """连接 Omnigent 的 WebSocket（工作台侧栏实时更新）；返回异步上下文管理器。"""
        from websockets.asyncio.client import connect

        scheme_url = "ws" + self.base_url[4:] if self.base_url.startswith("http") else self.base_url
        url = f"{scheme_url}{path}" + (f"?{query}" if query else "")
        return connect(url, additional_headers=headers, max_size=None, open_timeout=30)

    async def aclose(self) -> None:
        await self.http.aclose()

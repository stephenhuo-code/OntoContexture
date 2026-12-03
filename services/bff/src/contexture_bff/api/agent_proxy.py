"""嵌入工作台的 Omnigent 代理（007 T060）。

契约：contracts/omnigent-proxy.md §1–§2；策略：contracts/agent/omnigent-proxy-policy.yaml。

浏览器只访问 ``/bff/v1/agent/omnigent/{path}``：
- 只放行共享策略的用户白名单，其余 403 ``agent.capability_not_enabled``（WebSocket 以 4403 关闭）；
- 剥离浏览器带来的身份头，改为注入用户委托令牌（受众 ``contexture-omnigent``）；
- 新建会话的请求体只保留允许字段并强制默认 Agent 与托管沙箱；改会话只保留允许字段；事件类型受限；
- ``GET /v1/agents`` 只返回默认 Agent；HTTP 与 SSE 以流式透传。
Omnigent 服务端中间件按同一策略独立拦截（两层）。
"""

import asyncio
import contextlib
import json
import logging
from collections.abc import AsyncIterator
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, Request, WebSocket
from fastapi.responses import JSONResponse, Response, StreamingResponse
from starlette.background import BackgroundTask

from contexture_bff.adapters.omnigent import OmnigentClient, upstream_unavailable
from contexture_bff.api import deps
from contexture_bff.api.assistant import omnigent
from contexture_core.agent_policy import WS, AgentPolicy
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

PREFIX = "/bff/v1/agent/omnigent"
router = APIRouter(prefix=PREFIX, tags=["agent-proxy"])
log = logging.getLogger(__name__)
# 逐跳头与由 BFF 自行生成的头不转发
_HOP = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "host",
    "content-length",
}
_RESPONSE_DROP = _HOP | {"set-cookie", "content-encoding"}


def policy(request: Request) -> AgentPolicy:
    cached: AgentPolicy | None = getattr(request.app.state, "agent_policy", None)
    if cached is None:
        path = deps.settings(request).agent_policy_path or None
        cached = AgentPolicy.load(path)
        request.app.state.agent_policy = cached
    return cached


def denied(reason: str, method: str, path: str) -> ContextureError:
    log.info("agent proxy deny %s %s: %s", method, path, reason)
    return ContextureError(
        "agent.capability_not_enabled",
        "该能力本期未开放",
        status_code=403,
        details={"reason": reason},
    )


async def rewrite_body(
    rule: str, body: bytes, pol: AgentPolicy, client: OmnigentClient, ctx: RequestContext
) -> bytes:
    """按策略裁剪请求体；不允许的请求抛出 403 / 422。"""
    spec = pol.body_rules[rule]
    if rule == "events":
        reason = pol.check_body("events", body)
        if reason:
            raise denied(reason, "POST", "events")
        return body
    try:
        data = json.loads(body or b"{}")
    except ValueError as exc:
        raise ContextureError("request.invalid", "请求体不是合法 JSON", status_code=422) from exc
    if not isinstance(data, dict):
        raise ContextureError("request.invalid", "请求体必须是对象", status_code=422)
    kept: dict[str, Any] = {k: v for k, v in data.items() if k in spec["allowed_fields"]}
    if rule == "session_create":
        if kept.get("agent_id") != await client.agent_id(ctx):
            raise denied("agent_not_allowed", "POST", "/v1/sessions")
        kept["host_type"] = spec["host_type"]
        kept["sandbox_provider"] = "kubernetes"
    return json.dumps(kept, ensure_ascii=False).encode()


def _forward_headers(request: Request, pol: AgentPolicy) -> dict[str, str]:
    return {
        k: v for k, v in request.headers.items() if k.lower() not in _HOP and pol.keep_header(k)
    }


def _response_headers(resp: httpx.Response) -> dict[str, str]:
    return {k: v for k, v in resp.headers.items() if k.lower() not in _RESPONSE_DROP}


@router.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH"])
async def proxy_http(
    path: str,
    request: Request,
    ctx: Annotated[RequestContext, Depends(deps.require_web_context)],
    client: Annotated[OmnigentClient, Depends(omnigent)],
) -> Response:
    pol = policy(request)
    upstream_path = "/" + path
    method = request.method.upper()
    route = pol.match_user(method, upstream_path)
    if route is None:
        raise denied("path_not_allowed", method, upstream_path)
    body = await request.body()
    if route.body_rule:
        body = await rewrite_body(route.body_rule, body, pol, client, ctx)
    headers = _forward_headers(request, pol) | await client.headers(ctx)
    upstream = client.http.build_request(
        method,
        f"{client.base_url}{upstream_path}",
        params=httpx.QueryParams(request.url.query),
        headers=headers,
        content=body or None,
    )
    try:
        resp = await client.http.send(upstream, stream=True)
    except httpx.HTTPError as exc:
        raise upstream_unavailable() from exc
    if route.response_filter == "agents" and resp.status_code == 200:
        payload = json.loads(await resp.aread())
        await resp.aclose()
        return JSONResponse(pol.filter_agents(payload), status_code=200)
    return StreamingResponse(
        _relay(resp),
        status_code=resp.status_code,
        headers=_response_headers(resp),
        background=BackgroundTask(resp.aclose),
    )


async def _relay(resp: httpx.Response) -> AsyncIterator[bytes]:
    try:
        async for chunk in resp.aiter_bytes():
            yield chunk
    except httpx.HTTPError:
        return


async def _ws_context(websocket: WebSocket) -> RequestContext:
    """WebSocket 不能直接复用 HTTP 依赖的错误处理：在这里解析身份（尊重测试中的依赖覆盖）。"""
    override = websocket.app.dependency_overrides.get(deps.current_context)
    ctx: RequestContext = override() if override else await deps.current_context(websocket)  # type: ignore[arg-type]
    return await deps.require_web_context(ctx)


@router.websocket("/{path:path}")
async def proxy_ws(websocket: WebSocket, path: str) -> None:
    upstream_path = "/" + path
    pol = policy(websocket)  # type: ignore[arg-type]
    if pol.match_user(WS, upstream_path) is None:
        log.info("agent proxy deny WS %s: path_not_allowed", upstream_path)
        await websocket.close(code=4403)
        return
    if websocket.headers.get("origin") != deps.settings(websocket).public_url.rstrip("/"):  # type: ignore[arg-type]
        await websocket.close(code=4403)
        return
    try:
        ctx = await _ws_context(websocket)
    except ContextureError as exc:
        await websocket.close(code=4401 if exc.status_code == 401 else 4403)
        return
    client = deps.services(websocket).omnigent  # type: ignore[arg-type]
    if client is None:
        await websocket.close(code=1011)
        return
    headers = await client.headers(ctx)
    query = websocket.url.query
    await websocket.accept()
    try:
        async with client.connect_ws(upstream_path, query, headers) as upstream:
            await _pump(websocket, upstream)
    except Exception:
        log.info("agent proxy websocket closed: %s", upstream_path)
    finally:
        with contextlib.suppress(RuntimeError):
            await websocket.close()


async def _pump(websocket: WebSocket, upstream: Any) -> None:
    async def down() -> None:
        while True:
            message = await upstream.recv()
            if isinstance(message, bytes):
                await websocket.send_bytes(message)
            else:
                await websocket.send_text(message)

    async def up() -> None:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                return
            await upstream.send(
                message.get("text") if message.get("text") is not None else message.get("bytes")
            )

    tasks = [asyncio.create_task(down()), asyncio.create_task(up())]
    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    for task in done:
        task.exception()

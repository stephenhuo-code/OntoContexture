"""页面助手接口（007 T051；contracts/openapi/bff.yaml 0.4.0，research R2–R5）。

会话、条目与实时事件全部来自 Omnigent；BFF 只负责身份（委托令牌）、页面上下文前缀与错误映射。
"""

import re
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from contexture_bff.adapters.omnigent import AssistantSession, OmnigentClient
from contexture_bff.agent_context import PageContext, compose_message, parse_message
from contexture_bff.api.deps import require_web_context, services
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

router = APIRouter(prefix="/bff/v1/assistant", tags=["assistant"])
Ctx = Annotated[RequestContext, Depends(require_web_context)]
# Omnigent 会话 ID 只含字母数字、下划线与连字符；其他输入不转发，避免路径注入
SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
Strict = ConfigDict(extra="forbid")


class PageContextIn(BaseModel):
    model_config = Strict
    kind: Literal["asset"]
    entity_type: str
    fqn: str = Field(min_length=1, max_length=1024)
    display_name: str = Field(min_length=1, max_length=256)


class MessageInput(BaseModel):
    model_config = Strict
    text: str = Field(min_length=1, max_length=8000)
    context: PageContextIn | None = None


class CreateSession(BaseModel):
    model_config = Strict
    title: str | None = Field(default=None, max_length=200)
    first_message: MessageInput | None = None


class SessionOut(BaseModel):
    session_id: str
    title: str
    updated_at: datetime
    status: str
    workbench_path: str


class SessionListOut(BaseModel):
    items: list[SessionOut]
    next_cursor: str | None


class PageContextOut(BaseModel):
    kind: Literal["asset"] = "asset"
    entity_type: str
    fqn: str
    display_name: str


class SessionItemOut(BaseModel):
    id: str
    type: str
    raw: dict[str, Any]
    page_context: PageContextOut | None
    user_text: str | None


class ItemsOut(BaseModel):
    items: list[SessionItemOut]


class MessageAccepted(BaseModel):
    pending_id: str


def omnigent(request: Request) -> OmnigentClient:
    client = services(request).omnigent
    if client is None:
        raise ContextureError("agent.unavailable", "Agent 服务未配置", status_code=502)
    return client


Omni = Annotated[OmnigentClient, Depends(omnigent)]


def session_id_of(session_id: str) -> str:
    if not SESSION_ID.fullmatch(session_id):
        raise ContextureError("agent.session_not_found", "会话不存在或无权访问", status_code=404)
    return session_id


SessionId = Annotated[str, Depends(session_id_of)]


def _out(s: AssistantSession) -> SessionOut:
    return SessionOut(
        session_id=s.session_id,
        title=s.title,
        updated_at=s.updated_at,
        status=s.status,
        workbench_path=s.workbench_path,
    )


def _compose(message: MessageInput) -> str:
    ctx = None
    if message.context is not None:
        c = message.context
        ctx = PageContext(entity_type=c.entity_type, fqn=c.fqn, display_name=c.display_name)
    return compose_message(message.text, ctx)


def _user_text(raw: dict[str, Any]) -> str | None:
    if raw.get("type") != "message" or raw.get("role") != "user":
        return None
    content = raw.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            str(part.get("text", ""))
            for part in content
            if isinstance(part, dict) and part.get("type") in ("input_text", "text")
        )
    return None


def _item(raw: dict[str, Any]) -> SessionItemOut:
    text = _user_text(raw)
    ctx: PageContext | None = None
    user_text: str | None = None
    if text is not None:
        ctx, user_text = parse_message(text)
    return SessionItemOut(
        id=str(raw.get("id", "")),
        type=str(raw.get("type", "")),
        raw=raw,
        page_context=PageContextOut(
            entity_type=ctx.entity_type, fqn=ctx.fqn, display_name=ctx.display_name
        )
        if ctx
        else None,
        user_text=user_text,
    )


@router.get("/sessions")
async def list_sessions(
    ctx: Ctx,
    client: Omni,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    cursor: Annotated[str | None, Query(max_length=128)] = None,
) -> SessionListOut:
    page = await client.list_sessions(ctx, limit=limit, cursor=cursor)
    return SessionListOut(items=[_out(s) for s in page.items], next_cursor=page.next_cursor)


@router.post("/sessions", status_code=201)
async def create_session(
    request: Request, ctx: Ctx, client: Omni, body: CreateSession | None = None
) -> SessionOut:
    if body is None and (await request.body()).strip() == b"null":
        raise ContextureError("request.invalid", "请求体必须是对象", status_code=422)
    body = body or CreateSession()
    first = _compose(body.first_message) if body.first_message else None
    created = await client.create_session(ctx, title=body.title)
    if first is not None:
        await client.send_message(ctx, created.session_id, first)
    return _out(created)


@router.get("/sessions/{session_id}/items")
async def list_items(
    ctx: Ctx,
    client: Omni,
    session_id: SessionId,
    after: Annotated[str | None, Query(max_length=128)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> ItemsOut:
    raw = await client.items(ctx, session_id, after=after, limit=limit)
    return ItemsOut(items=[_item(r) for r in raw])


@router.post("/sessions/{session_id}/messages", status_code=202)
async def send_message(
    ctx: Ctx, client: Omni, session_id: SessionId, body: MessageInput
) -> MessageAccepted:
    pending = await client.send_message(ctx, session_id, _compose(body))
    return MessageAccepted(pending_id=pending)


@router.post("/sessions/{session_id}/interrupt", status_code=202)
async def interrupt(ctx: Ctx, client: Omni, session_id: SessionId) -> None:
    await client.interrupt(ctx, session_id)


@router.get("/sessions/{session_id}/stream")
async def stream(
    ctx: Ctx,
    client: Omni,
    session_id: SessionId,
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID", max_length=256)] = None,
) -> StreamingResponse:
    chunks = await client.open_stream(ctx, session_id, last_event_id=last_event_id)
    return StreamingResponse(
        chunks,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

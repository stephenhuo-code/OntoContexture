"""集群内主体令牌接口（007 T038，research R6 / E4）。

契约：contracts/openapi/bff.yaml issueAgentSubjectToken。

调用方是 runner 中的 MCP 请求头提供器，以 runner 令牌（Omnigent 为会话所有者签发）认证；
BFF 以该令牌调用 Omnigent ``GET /v1/me`` 核验得到会话所有者，
只返回该用户仍有效的织境会话的访问令牌。
不接受调用方指定用户；令牌不落盘、不写日志；每次签发写审计日志。只在集群内端口可达（main.py）。
"""

import json
import logging
import uuid
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request

from contexture_bff.api.deps import needs_refresh, refresh_record, services, settings
from contexture_bff.audit import AUDIT_LOGGER
from contexture_core.auth import bearer_token
from contexture_core.errors import ContextureError, InvalidToken, current_trace_id

PATH = "/bff/internal/v1/agent-subject-token"
router = APIRouter()
_audit = logging.getLogger(AUDIT_LOGGER)


def _expired() -> ContextureError:
    return ContextureError("auth.session_expired", "织境登录已过期，请重新登录", status_code=401)


def _audit_issue(request: Request, user_id: str) -> None:
    event: dict[str, Any] = {
        "event_id": str(uuid.uuid4()),
        "occurred_at": datetime.now(UTC).isoformat(),
        "tenant_id": settings(request).tenant_id,
        "user_id": user_id,
        "agent_id": settings(request).omnigent_agent_name,
        "token_id": "runner",
        "action": "read",
        "resource": {"kind": "api", "ref": f"POST {PATH}"},
        "trace_id": current_trace_id(),
        "source_service": "bff",
    }
    _audit.info(json.dumps(event, ensure_ascii=False))


@router.post(PATH)
async def issue_agent_subject_token(
    request: Request, runner: Annotated[str | None, Depends(bearer_token)]
) -> dict[str, Any]:
    if request.cookies:
        raise ContextureError("auth.forbidden_caller", "该接口不接受浏览器调用", status_code=403)
    if not runner:
        raise _expired()
    svc = services(request)
    if svc.omnigent is None:
        raise ContextureError("agent.unavailable", "Agent 服务未配置", status_code=502)
    user_id = await svc.omnigent.whoami(runner)
    if user_id is None:
        raise _expired()
    found = await svc.sessions.find_active_by_user(user_id)
    if found is None:
        raise _expired()
    key, record = found
    if needs_refresh(record):
        try:
            record = await refresh_record(svc, record)
        except InvalidToken as exc:
            raise _expired() from exc
        await svc.sessions.update_session_by_key(key, record)
    _audit_issue(request, user_id)
    expires_in = max(int((record.access_expires_at - datetime.now(UTC)).total_seconds()), 0)
    return {"subject_token": record.access_token, "expires_in": expires_in}

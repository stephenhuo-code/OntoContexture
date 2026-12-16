"""/bff/v1/shell/*（042）：会话初始化、Persona 与领域、侧栏定制与待办数；仅 admin / ai-engineer。"""

import json
import logging
import time
from typing import Any

from fastapi import APIRouter, Request

from contexture_bff.adapters.om_client import OmScope, current_om_scope
from contexture_bff.adapters.om_shell import ShellService, default_navigation, domain_ref, holdings
from contexture_bff.api.deps import services, session_row
from contexture_bff.api.sources import WebContext
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError, UpstreamUnavailable

router = APIRouter(prefix="/bff/v1/shell")
SHELL_LOGGER = "contexture_bff.shell"
_logger = logging.getLogger(SHELL_LOGGER)


def shell_service(request: Request) -> ShellService:
    svc = services(request).shell
    if svc is None:
        raise UpstreamUnavailable("外壳服务未配置", details={"upstream": "openmetadata"})
    return svc


def _log(ctx: RequestContext, operation: str, started: float, **fields: Any) -> None:
    event = {
        "operation": operation,
        "tenant_id": ctx.tenant_id,
        "user_id": ctx.user_id,
        "trace_id": ctx.trace_id,
        "duration_ms": int((time.monotonic() - started) * 1000),
        **fields,
    }
    _logger.info(json.dumps(event, ensure_ascii=False))


def _user(ctx: RequestContext) -> dict[str, Any]:
    user_id = ctx.user_id or ""
    return {
        "tenant_id": ctx.tenant_id,
        "user_id": user_id,
        "display_name": ctx.display_name or ctx.username or user_id,
        "roles": list(ctx.roles),
    }


@router.get("/session")
async def get_shell_session(request: Request, ctx: WebContext) -> dict[str, Any]:
    """会话初始化（FR-055，research R3）：读用户 → 判定当前 Persona → 写回会话行。"""
    started = time.monotonic()
    svc = shell_service(request)
    row = await session_row(request)
    try:
        user = await svc.load_user(ctx)
        resolution = await svc.resolve(
            ctx,
            user,
            persona_id=row[1].persona_id if row else None,
            persona_state=row[1].persona_state if row else None,
        )
    except ContextureError as exc:
        _log(ctx, "shell.session", started, outcome="error", error_code=exc.code)
        raise
    domain = user.get("defaultDomain")
    domain_fqn = domain["fullyQualifiedName"] if domain else None
    if row is not None:
        await services(request).sessions.update_shell_state(
            row[0],
            persona_id=resolution.persona_id,
            persona_state=resolution.persona_state,
            domain_fqn=domain_fqn,
        )
    current_om_scope.set(OmScope(persona_id=resolution.persona_id, domain_fqn=domain_fqn))
    navigation = default_navigation()
    _log(
        ctx,
        "shell.session",
        started,
        outcome="ok",
        persona_state=resolution.current["state"],
        has_domain=domain_fqn is not None,
        navigation_source=navigation["source"],
    )
    return {
        "user": _user(ctx),
        "isAdmin": "admin" in ctx.roles,
        "personas": holdings(user),
        "currentPersona": resolution.current,
        "currentDomain": domain_ref(domain) if domain else None,
        "navigation": navigation,
        "permissions": {},
    }

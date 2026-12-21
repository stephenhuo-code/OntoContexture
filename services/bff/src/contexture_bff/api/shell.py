"""/bff/v1/shell/*（042）：会话初始化、Persona 与领域、侧栏定制与待办数；仅 admin / ai-engineer。"""

import hashlib
import hmac
import json
import logging
import time
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, Path, Request, Response
from pydantic import BaseModel, Field

from contexture_bff.adapters.om_client import OmScope, current_om_scope
from contexture_bff.adapters.om_shell import ShellService, domain_ref, holdings
from contexture_bff.adapters.sessions import SessionRecord
from contexture_bff.api.deps import services, session_row
from contexture_bff.api.sources import WebContext
from contexture_bff.app import personas
from contexture_bff.audit import audit_operation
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


def _login_instance(session_id: str) -> str:
    """只作登录连续性比较，不能用于授权或签名。"""
    return hashlib.sha256(f"contexture:settings:resume:v1:{session_id}".encode()).hexdigest()


@router.get("/session")
async def get_shell_session(
    request: Request, response: Response, ctx: WebContext
) -> dict[str, Any]:
    """会话初始化（FR-055，research R3）：读用户 → 判定当前 Persona → 写回会话行。"""
    started = time.monotonic()
    svc = shell_service(request)
    row = await session_row(request)
    try:
        user, resolution = await personas.load_current_persona(
            svc,
            ctx,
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
    navigation = _public(await svc.read_navigation(ctx, resolution.current.get("persona")))
    _log(
        ctx,
        "shell.session",
        started,
        outcome="ok",
        persona_state=resolution.current["state"],
        has_domain=domain_fqn is not None,
        navigation_source=navigation["source"],
    )
    response.headers["Cache-Control"] = "no-store"
    return {
        **({"loginInstance": _login_instance(row[0])} if row else {}),
        "user": _user(ctx),
        "isAdmin": "admin" in ctx.roles,
        "personas": holdings(user),
        "currentPersona": resolution.current,
        "currentDomain": domain_ref(domain) if domain else None,
        "navigation": navigation,
        "permissions": {},
    }


def _public(navigation: dict[str, Any]) -> dict[str, Any]:
    """raw 只在管理员读取导航时返回。"""
    return {k: v for k, v in navigation.items() if k != "raw"}


async def _save_shell(
    request: Request,
    row: tuple[str, SessionRecord] | None,
    *,
    persona_id: str | None,
    persona_state: str | None,
    domain_fqn: str | None,
) -> None:
    if row is not None:
        await services(request).sessions.update_shell_state(
            row[0], persona_id=persona_id, persona_state=persona_state, domain_fqn=domain_fqn
        )
    current_om_scope.set(OmScope(persona_id=persona_id, domain_fqn=domain_fqn))


UUID_PATTERN = r"^[0-9a-fA-F-]{36}$"
# 路径参数 personaId：契约 format: uuid，与 SelectPersona.personaId 同一校验
PersonaIdPath = Annotated[str, Path(pattern=UUID_PATTERN)]


class SelectPersona(BaseModel):
    action: Literal["select"]
    personaId: Annotated[str, Field(pattern=UUID_PATTERN)]  # noqa: N815 契约字段名


class DeferPersona(BaseModel):
    action: Literal["defer"]


PersonaChoiceBody = Annotated[SelectPersona | DeferPersona, Body(discriminator="action")]


@router.put("/persona")
async def put_persona(
    request: Request, ctx: WebContext, choice: PersonaChoiceBody
) -> dict[str, Any]:
    """选择当前 Persona 或“稍后”（data-model 3.2，FR-032–FR-036）。"""
    started = time.monotonic()
    svc = shell_service(request)
    row = await session_row(request)
    domain_fqn = row[1].domain_fqn if row else None
    if isinstance(choice, DeferPersona):
        user = await svc.load_user(ctx)
        resolution = await svc.resolve(ctx, user, persona_id=None, persona_state="deferred")
        await _save_shell(
            request,
            row,
            persona_id=resolution.persona_id,
            persona_state=resolution.persona_state,
            domain_fqn=domain_fqn,
        )
        navigation = await svc.read_navigation(ctx, resolution.current.get("persona"))
        _log(ctx, "shell.persona.defer", started, outcome="ok")
        return {
            "currentPersona": resolution.current,
            "savedAsDefault": False,
            "navigation": _public(navigation),
        }
    try:
        _, result = await svc.switch_persona(ctx, choice.personaId)
    except ContextureError as exc:
        if exc.code == "shell.persona_not_held" and row and row[1].persona_id:
            latest = (exc.details or {}).get("personas", [])
            if not any(p["id"] == row[1].persona_id for p in latest):
                # 先清会话，后续初始化失败也不能携带已失效的作用域。
                await _save_shell(
                    request, row, persona_id=None, persona_state=None, domain_fqn=domain_fqn
                )
        _log(
            ctx,
            "shell.persona.select",
            started,
            target=choice.personaId,
            outcome="error",
            error_code=exc.code,
        )
        raise
    resolution = result.resolution
    await _save_shell(
        request,
        row,
        persona_id=resolution.persona_id,
        persona_state=resolution.persona_state,
        domain_fqn=domain_fqn,
    )
    navigation = await svc.read_navigation(ctx, resolution.current["persona"])
    _log(
        ctx,
        "shell.persona.select",
        started,
        target=choice.personaId,
        outcome="saved" if result.saved else result.reason,
        navigation_source=navigation["source"],
    )
    body: dict[str, Any] = {
        "currentPersona": resolution.current,
        "savedAsDefault": result.saved,
        "navigation": _public(navigation),
    }
    if result.reason:
        body["notSavedReason"] = result.reason
    return body


@router.get("/domains")
async def get_domains(request: Request, ctx: WebContext) -> dict[str, Any]:
    """领域选择器（FR-037）：本人身份读取，不按领域过滤。"""
    return {"domains": await shell_service(request).list_domains(ctx)}


class DomainChoice(BaseModel):
    expectedLoginInstance: Annotated[str, Field(pattern="^[0-9a-f]{64}$")] | None = None  # noqa: N815
    domainFqn: Annotated[str | None, Field(min_length=1, max_length=512)]  # noqa: N815 契约字段名


@router.put("/domain")
async def put_domain(request: Request, ctx: WebContext, choice: DomainChoice) -> dict[str, Any]:
    """应用当前领域（FR-038）：写读回成功后更新会话；失败不改变当前领域。"""
    started = time.monotonic()
    svc = shell_service(request)
    row = await session_row(request)
    if choice.expectedLoginInstance is not None:
        if row is None:
            raise ContextureError("auth.invalid_token", "请重新登录", status_code=401)
        if row[1].user_id != ctx.user_id or not hmac.compare_digest(
            choice.expectedLoginInstance, _login_instance(row[0])
        ):
            raise ContextureError("settings.session_changed", "当前会话已改变", status_code=409)
    try:
        current = await svc.apply_domain(ctx, choice.domainFqn)
    except ContextureError as exc:
        _log(
            ctx,
            "shell.domain.apply",
            started,
            target=choice.domainFqn,
            outcome="error",
            error_code=exc.code,
        )
        raise
    await _save_shell(
        request,
        row,
        persona_id=row[1].persona_id if row else None,
        persona_state=row[1].persona_state if row else None,
        domain_fqn=current["fqn"] if current else None,
    )
    _log(ctx, "shell.domain.apply", started, target=choice.domainFqn, outcome="saved")
    return {"currentDomain": current}


def _audit_navigation(
    request: Request, ctx: RequestContext, persona_id: str, *, outcome: str
) -> None:
    audit_operation(
        ctx,
        caller="shell.navigation",
        token_source="session" if getattr(request.state, "session", None) else "unknown",
        basis="shell.admin.om"
        if "admin" in ctx.roles
        else ("shell.current_persona.om" if request.method == "GET" else "shell.admin"),
        target=f"persona/{persona_id}/navigation",
        action="read" if request.method == "GET" else "write",
        outcome=outcome,
    )


@router.get("/navigation/{persona_id}")
async def get_navigation(
    request: Request, ctx: WebContext, persona_id: PersonaIdPath
) -> dict[str, Any]:
    """读取某 Persona 的侧栏定制：非管理员只能读当前 Persona；管理员附 raw。"""
    try:
        svc = shell_service(request)
        admin = "admin" in ctx.roles
        if not admin:
            row = await session_row(request)
            if row is None or row[1].persona_id != persona_id:
                raise ContextureError(
                    "shell.persona_not_current", "只能读取当前 Persona 的导航", status_code=403
                )
        persona = await svc.persona(ctx, persona_id)
        navigation = await svc.read_navigation(ctx, persona)
    except ContextureError as exc:
        _audit_navigation(
            request,
            ctx,
            persona_id,
            outcome="denied" if exc.status_code in (401, 403) else "failed",
        )
        raise
    outcome = "completed"
    if navigation["source"] == "fallback_error":
        outcome = "denied" if navigation["error"]["code"] == "auth.om_forbidden" else "failed"
    _audit_navigation(request, ctx, persona_id, outcome=outcome)
    if admin:
        return {**navigation, "raw": navigation.get("raw", [])}
    return _public(navigation)


class NavItem(BaseModel):
    id: Annotated[str, Field(max_length=100)]
    pageId: str | None = None  # noqa: N815 契约字段名
    title: str | None = None
    isHidden: bool  # noqa: N815 契约字段名
    children: list["NavItem"] | None = None


class NavigationSave(BaseModel):
    items: Annotated[list[NavItem], Field(max_length=50)]


@router.put("/navigation/{persona_id}")
async def put_navigation(
    request: Request, ctx: WebContext, persona_id: PersonaIdPath, body: NavigationSave
) -> dict[str, Any]:
    """管理员保存某 Persona 的侧栏定制（FR-043–FR-045）。"""
    started = time.monotonic()
    try:
        _require_admin(ctx, "只有织境管理员可以编辑 Persona 导航")
        items = [i.model_dump(exclude_none=True) for i in body.items]
        outcome, navigation = await shell_service(request).save_navigation(ctx, persona_id, items)
    except ContextureError as exc:
        _audit_navigation(
            request,
            ctx,
            persona_id,
            outcome="denied" if exc.status_code in (401, 403) else "failed",
        )
        _log(
            ctx,
            "shell.navigation.save",
            started,
            target=persona_id,
            outcome="error",
            error_code=exc.code,
        )
        raise
    _log(ctx, "shell.navigation.save", started, target=persona_id, outcome=outcome.status)
    return {"outcome": outcome.model_dump(exclude_none=True), "navigation": _public(navigation)}


@router.get("/task-count")
async def get_task_count(request: Request, ctx: WebContext) -> dict[str, int]:
    """个人空间徽标（FR-050、FR-051）；领域按当前会话注入（FR-058 第 9 行）。"""
    return {"open": await shell_service(request).open_task_count(ctx)}


def _require_admin(ctx: Any, message: str) -> None:
    if "admin" not in ctx.roles:
        raise ContextureError("shell.admin_required", message, status_code=403)


@router.get("/personas")
async def get_personas(request: Request, ctx: WebContext) -> dict[str, Any]:
    """设置 → Persona 导航的可选 Persona：OM 中的全部 Persona（仅管理员）。"""
    _require_admin(ctx, "只有织境管理员可以编辑 Persona 导航")
    return {"personas": await shell_service(request).list_personas(ctx)}

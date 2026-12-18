"""依赖项：服务实例与请求上下文。令牌来源为会话（浏览器）或 Bearer（直接调用）。"""

from collections.abc import Callable, Coroutine
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Annotated, Any, cast

from fastapi import Depends, Request, Response
from fastapi.routing import APIRoute

from contexture_bff.adapters.om_client import OmScope, current_om_scope
from contexture_bff.adapters.sessions import SessionRecord
from contexture_bff.app.settings_access import SettingsAccessService
from contexture_bff.audit import audit_operation
from contexture_core.auth import RequestContext, bearer_token
from contexture_core.errors import ContextureError, InvalidToken

if TYPE_CHECKING:
    from contexture_bff.main import Services
    from contexture_bff.settings import BffSettings

REFRESH_MARGIN = timedelta(seconds=30)


def services(request: Request) -> "Services":
    return cast("Services", request.app.state.services)


def settings(request: Request) -> "BffSettings":
    return cast("BffSettings", request.app.state.settings)


async def session_or_bearer(request: Request) -> str | None:
    """有会话 Cookie 时取会话中的令牌（过期前自动刷新），否则取 Bearer 令牌。"""
    session_id = request.cookies.get(settings(request).session_cookie)
    if not session_id:
        return await bearer_token(request)
    store = services(request).sessions
    record = await store.get_session(session_id)
    if record is None:
        return None
    _remember(request, session_id, record)
    if record.access_expires_at - REFRESH_MARGIN <= datetime.now(UTC):
        try:
            tokens = await services(request).oidc.refresh(record.refresh_token)
        except InvalidToken:
            await store.delete_session(session_id)
            raise
        authenticator = services(request).authenticator
        if authenticator is not None:
            # 005 / 044：会话刷新时按最新角色与组同步 OM 团队（research R13；044 FR-001）
            from contexture_bff.api.auth import organization_denied, sync_om_user

            claims = await authenticator.verify(tokens.access_token)
            # 044 FR-011：被移出本部署组织后，下一次刷新即结束会话
            if organization_denied(claims, settings(request)):
                await store.delete_session(session_id)
                raise InvalidToken("账号不属于本部署的组织")
            await sync_om_user(services(request), claims, settings(request))
        record = replace(
            record,
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
            id_token=tokens.id_token or record.id_token,
            access_expires_at=datetime.now(UTC) + timedelta(seconds=tokens.expires_in),
        )
        await store.update_session(session_id, record)
        _remember(request, session_id, record)
    return record.access_token


def _remember(request: Request, session_id: str, record: SessionRecord) -> None:
    request.state.session_id = session_id
    request.state.session = record


async def session_row(request: Request) -> tuple[str, SessionRecord] | None:
    """当前请求的会话行（042）：复用 session_or_bearer 已取得的记录；只有 Bearer 时为 None。"""
    record = getattr(request.state, "session", None)
    if record is not None:
        return request.state.session_id, record
    session_id = request.cookies.get(settings(request).session_cookie)
    if not session_id:
        return None
    record = await services(request).sessions.get_session(session_id)
    if record is None:
        return None
    _remember(request, session_id, record)
    return session_id, record


async def shell_scope(request: Request) -> OmScope | None:
    """以会话行的当前 Persona 与当前领域设置本请求调用 OM 的作用域（om-client-rules 第 1 节）。

    异步依赖与路由在同一任务中执行，ContextVar 对本请求的路由与适配器可见；
    每个请求是独立任务，互不串扰。
    """
    row = await session_row(request)
    scope = OmScope(persona_id=row[1].persona_id, domain_fqn=row[1].domain_fqn) if row else None
    current_om_scope.set(scope)
    return scope


async def current_context(request: Request) -> RequestContext:
    authenticator = services(request).authenticator
    assert authenticator is not None, "create_app 应已创建 authenticator"  # noqa: S101
    return await authenticator(request)


async def require_web_context(
    ctx: Annotated[RequestContext, Depends(current_context)],
    _scope: Annotated[OmScope | None, Depends(shell_scope)],
) -> RequestContext:
    if not {"admin", "ai-engineer"}.intersection(ctx.roles):
        raise ContextureError("auth.web_access_denied", "当前账号无权访问织境", status_code=403)
    return ctx


def settings_access(request: Request) -> SettingsAccessService:
    svc = services(request)
    if svc.shell is None:
        raise ContextureError("settings.unconfigured", "个人空间尚未配置", status_code=503)
    return SettingsAccessService(svc.shell.om, member_visibility=svc.member_visibility)


async def require_settings_context(
    request: Request,
    ctx: Annotated[RequestContext, Depends(current_context)],
    scope: Annotated[OmScope | None, Depends(shell_scope)],
) -> RequestContext:
    request.state.settings_actor = ctx
    row = await session_row(request)
    if not row:
        raise ContextureError("auth.invalid_token", "需要有效登录会话", status_code=401)
    if (
        request.headers.get("authorization")
        or row[1].user_id != ctx.user_id
        or ctx.tenant_id != settings(request).tenant_id
    ):
        raise ContextureError("authz.denied", "会话身份不一致", status_code=403)
    if request.method not in ("GET", "HEAD") and (
        request.headers.get("sec-fetch-site") == "cross-site"
        or request.headers.get("origin")
        not in (None, str(settings(request).public_url).rstrip("/"))
    ):
        raise ContextureError("authz.denied", "仅支持同源请求", status_code=403)
    return await require_web_context(ctx, scope)


class SettingsRoute(APIRoute):
    """包括依赖求值失败在内的审计。不记录 URL 参数或用户提交的值。"""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handle = super().get_route_handler()

        async def audited(request: Request) -> Response:
            outcome = "failed"
            try:
                response = await handle(request)
                response.headers["Cache-Control"] = "no-store"
                outcome = getattr(request.state, "audit_outcome", "completed")
                return response
            except ContextureError as exc:
                if exc.status_code in (401, 403):
                    outcome = "denied"
                elif exc.status_code == 409:
                    outcome = "conflict"
                raise
            finally:
                source = "session" if getattr(request.state, "session", None) else "unknown"
                audit_operation(
                    getattr(request.state, "settings_actor", None),
                    caller=self.name,
                    token_source=source,
                    basis=getattr(request.state, "audit_basis", "web.session"),
                    target=getattr(request.state, "audit_target", self.path),
                    action="read" if request.method == "GET" else "write",
                    outcome=outcome,
                )

        return audited

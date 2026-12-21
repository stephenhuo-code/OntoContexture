"""047 会话只读路由。未注入受信权限、审计和完整读取能力时关闭。"""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from opentelemetry import metrics, trace
from pydantic import TypeAdapter, ValidationError

from contexture_bff.adapters import om_personas
from contexture_bff.adapters.om_assets import AssetReader
from contexture_bff.adapters.om_client import OmClient, current_om_scope
from contexture_bff.adapters.om_members import Directory, DirectoryGet, Row, entity_id
from contexture_bff.api.deps import require_settings_context, services, session_row
from contexture_bff.app.member_access import Visibility, audit_scope, resolve_member_access
from contexture_bff.app.member_assets import Incomplete, Summary, batch, verified_source
from contexture_bff.app.member_enrichment import request_deadline
from contexture_bff.app.member_models import (
    Assets,
    MemberDetail,
    MemberOrganization,
    MemberRow,
    Page,
    TeamAssetSummary,
    TeamDetail,
    TeamNode,
    Unverified,
)
from contexture_bff.app.member_paging import deadline, finite_time
from contexture_bff.app.members import Labels, MemberReader
from contexture_bff.app.settings_access import SettingsAccessService
from contexture_bff.audit import audit_operation
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError, InvalidToken, current_trace_id


@dataclass
class ReadBudget:
    end: float
    calls: int = 0

    def check(self) -> None:
        if asyncio.get_running_loop().time() >= self.end:
            raise TimeoutError


_active_budget: ContextVar[ReadBudget | None] = ContextVar("member_budget", default=None)


def before_call() -> None:
    budget = _active_budget.get()
    if budget is not None:
        budget.check()
        budget.calls += 1


class _MemberReads:
    """给跨区读取函数的只读视图，不改变共享客户端或其他请求的时限。"""

    def __init__(self, om: OmClient):
        self.om = om

    async def request(self, ctx: RequestContext, method: str, path: str, **kwargs: Any) -> Any:
        if method != "GET":
            raise error("authz.denied", 403)
        before_call()
        return await self.om.request(ctx, method, path, **kwargs)


class _AssetReads(_MemberReads):
    """在 006 的展示投影补默认字段前保留 047 必需的归属与领域证据。"""

    async def request(self, ctx: RequestContext, method: str, path: str, **kwargs: Any) -> Any:
        raw = await super().request(ctx, method, path, **kwargs)
        return None if raw is None else verified_source(raw)


@dataclass(frozen=True)
class MemberRuntime:
    personal: Callable[[RequestContext], Awaitable[Row]]
    access: Callable[[RequestContext, Row], Awaitable[dict[str, Visibility]]]
    read: Callable[[RequestContext, str, dict[str, Any], dict[str, Visibility]], Awaitable[object]]
    audit: Callable[[RequestContext, dict[str, Any]], Awaitable[None]]
    timeout: float | None
    admission_audit: Callable[..., None]


def build_runtime(
    *,
    personal: Callable[[RequestContext], Awaitable[Row]],
    get: DirectoryGet,
    audit_operation: Callable[..., None],
    timeout: float | None,
    labels: Labels | None = None,
    summary: Summary | None = None,
    mixed_verified: bool = False,
    unscoped_verified: bool = False,
) -> MemberRuntime:
    """由组合层显式绑定 045 本人资格、公共 GET、审计与已核准预算。"""

    async def read(ctx: RequestContext, path: str, params: Row) -> Any:
        limited = path == "/search/query" and not mixed_verified
        if limited:
            scope = current_om_scope.get()
            if not unscoped_verified or scope is None or scope.domain_fqn is not None:
                raise error("members.not_configured", 503)
            if "search_after" in params:
                raise Incomplete
        before_call()
        result = await get(ctx, path, params)
        if limited:
            # 当前只核实了全部领域、一次可取全的检索。不得用局部命中提供摘要。
            total, hits = batch(result)
            if total != len(hits) or total > params["size"]:
                raise Incomplete
        return result

    async def access(ctx: RequestContext, identity: Row) -> dict[str, Visibility]:
        async def permissions(actor: RequestContext, path: str) -> object:
            return await read(actor, path, {})

        return await resolve_member_access(
            ctx, permissions, om_admin=identity.get("isAdmin") is True
        )

    async def audit(ctx: RequestContext, event: Row) -> None:
        status = event["status"]
        outcome = "denied" if status in (401, 403) else "completed" if status == 200 else "failed"
        if event.get("unverified"):
            outcome = "unverified"
        count = event.get("count")
        confirmed = outcome == "completed" and type(count) is int and count >= 0
        audit_operation(
            ctx,
            caller="members",
            token_source=event["token_source"],
            basis=event["basis"].replace("+", "."),
            target="/".join([event["operation"], *event["targets"].values()]),
            action="read",
            outcome=outcome,
            **({"row_count": count} if confirmed else {}),
        )

    return MemberRuntime(
        personal,
        access,
        MemberReader(read, labels=labels, summary=summary),
        audit,
        timeout,
        audit_operation,
    )


def bind_runtime(
    om: OmClient,
    *,
    personal: Callable[[RequestContext], Awaitable[Row]],
    audit_operation: Callable[..., None],
    timeout: float | None,
    directory: Callable[[OmClient, RequestContext], Awaitable[list[Row]]] | None = None,
    collisions: Callable[[list[Row]], set[str]] | None = None,
    mixed_verified: bool = False,
    unscoped_verified: bool = False,
) -> MemberRuntime:
    """供主协调装配。沿用公共客户端的目录、单体和混合域规则，不覆盖委托。"""

    async def get(ctx: RequestContext, path: str, params: Row) -> Any:
        return await om.request(ctx, "GET", path, params=params)

    scoped = cast(OmClient, _AssetReads(om))

    async def labels(ctx: RequestContext) -> dict[str, Row]:
        if directory is None or collisions is None:
            raise error("members.not_configured", 503)
        rows = await directory(om, ctx)
        duplicates = collisions(rows)
        return {entity_id(row): {**row, "nameCollision": row["id"] in duplicates} for row in rows}

    return build_runtime(
        personal=personal,
        get=get,
        audit_operation=audit_operation,
        timeout=timeout,
        labels=labels if directory and collisions else None,
        summary=AssetReader(scoped).summary,
        mixed_verified=mixed_verified,
        unscoped_verified=unscoped_verified,
    )


MemberContext = Annotated[RequestContext, Depends(require_settings_context)]


def create_runtime(
    om: OmClient,
    *,
    timeout: float | None = None,
    mixed_verified: bool = False,
    unscoped_verified: bool = False,
) -> MemberRuntime:
    """组合层仅传公共 OM 客户端和已批准的预算、检索能力。"""

    async def authorized(client: OmClient, ctx: RequestContext) -> list[Row]:
        client = cast(OmClient, _MemberReads(client))

        async def get(actor: RequestContext, path: str, params: Row) -> Any:
            return await client.request(actor, "GET", path, params=params)

        access = Directory(ctx, get)
        rows = await om_personas.directory(client, ctx)
        return [
            row
            for row in rows
            if not row.get("deleted") and await access.visible("persona", entity_id(row))
        ]

    return bind_runtime(
        om,
        personal=SettingsAccessService(cast(OmClient, _MemberReads(om))).require_personal,
        audit_operation=audit_operation,
        timeout=timeout,
        directory=authorized,
        collisions=om_personas.collisions,
        mixed_verified=mixed_verified,
        unscoped_verified=unscoped_verified,
    )


async def session(request: Request) -> None:
    if await session_row(request) is None:
        raise InvalidToken()


def observe(request: Request, operation: str, status: int) -> None:
    elapsed = asyncio.get_running_loop().time() - request.state.member_start
    calls = getattr(request.state, "member_calls", 0)
    tags = {
        "operation": operation,
        "status": status,
        "unverified": getattr(request.state, "member_unverified", False),
    }
    meter = metrics.get_meter(__name__)
    meter.create_histogram("members.duration", unit="s").record(elapsed, tags)
    meter.create_histogram("members.upstream.calls").record(calls, tags)
    logging.getLogger(__name__).info(
        "members.read",
        extra={
            **tags,
            "trace_id": current_trace_id(),
            "duration": elapsed,
            "calls": calls,
            "rows": getattr(request.state, "member_rows", None),
        },
    )


class MemberRoute(APIRoute):
    """在 Depends、参数校验失败时使用同一审计出口，不保存请求内容。"""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def wrapped(request: Request) -> Response:
            # 入口自动插桩已捕获原始 URL，仅保留路由模板。
            trace.get_current_span().set_attributes(
                {
                    "http.url": self.path,
                    "http.target": self.path,
                    "url.full": self.path,
                    "url.path": self.path,
                    "url.query": "",
                }
            )
            with trace.get_tracer(__name__).start_as_current_span(
                "members.read", record_exception=False, set_status_on_exception=False
            ) as span:
                span.set_attribute("operation", self.operation_id or "members")
                status = 500
                try:
                    start = asyncio.get_running_loop().time()
                    request.state.member_start = start
                    runtime = services(request).members
                    timeout = finite_time(runtime.timeout) if runtime else None
                    upstream = finite_time(getattr(request.state, "member_deadline", None))
                    request.state.member_ingress = upstream
                    ends = [
                        v for v in (upstream, start + timeout if timeout else None) if v is not None
                    ]
                    async with asyncio.timeout_at(min(ends, default=None)) as admission:
                        request.state.member_admission = admission
                        response = await audited(request)
                        status = response.status_code
                        return response
                except TimeoutError as exc:
                    status = 504
                    raise error("members.timeout", 504) from exc
                except ContextureError as exc:
                    status = exc.status_code
                    if status == 503 or getattr(request.state, "member_started", False):
                        raise error(exc.code, status) from None
                    raise
                except RequestValidationError:
                    status = 422
                    raise
                finally:
                    span.set_attribute("status", status)
                    observe(request, self.operation_id or "members", status)

        async def audited(request: Request) -> Response:
            outcome = "failed"
            try:
                return await handler(request)
            except ContextureError as exc:
                if exc.status_code in (401, 403):
                    outcome = "denied"
                raise
            finally:
                runtime = services(request).members
                if not getattr(request.state, "member_started", False):
                    ctx = getattr(request.state, "settings_actor", None)
                    record = runtime.admission_audit if runtime else audit_operation
                    record(
                        ctx,
                        caller="members",
                        token_source="session" if ctx else "unknown",
                        basis="web.admission",
                        target=self.operation_id or "members",
                        action="read",
                        outcome=outcome,
                    )

        return wrapped


router = APIRouter(
    prefix="/bff/v1/members",
    dependencies=[Depends(session), Depends(require_settings_context)],
    route_class=MemberRoute,
)


def error(code: str, status: int) -> ContextureError:
    if status == 503 and code not in {
        "members.access_unknown",
        "members.not_configured",
        "members.unavailable",
    }:
        code = "members.access_unknown"
    return ContextureError(code, "成员与团队读取失败", status_code=status)


def validate_query(request: Request, params: dict[str, Any]) -> None:
    query = request.query_params
    allowed = set(params) - set(request.path_params)
    if any(k not in allowed or len(query.getlist(k)) != 1 for k in query):
        raise error("members.invalid", 422)
    for k in ("path", "parentPath"):
        if params.get(k) is None:
            continue
        try:
            ids = [UUID(x) for x in params[k].split(",")]
        except ValueError as exc:
            raise error("members.invalid", 422) from exc
        if len(ids) != len(set(ids)) or (k == "path" and ids[-1] != params["teamId"]):
            raise error("members.invalid", 422)
        params[k] = ids


def redact(body: dict[str, Any], access: dict[str, Visibility], operation: str) -> None:
    if access.get("memberUsers") != "visible":
        body.pop("users", None)
        if any(owner["type"] != "team" for owner in body.get("owners", [])):
            body.pop("owners")
        # 未获用户读取权时，读取层不得提供任何层级的成员计数。
        nodes = body["items"] if operation == "listMemberTeams" else [body.get("node", {})]
        if "userCount" in body or any("userCount" in node for node in nodes):
            raise error("upstream.unavailable", 502)
    if access.get("memberTeams") != "visible":
        if operation == "listMemberUsers":
            for item in body["items"]:
                item.pop("teams", None)
        if operation == "getMemberUser":
            body["teams"] = {
                "state": "denied" if access.get("memberTeams") == "denied" else "unavailable"
            }
            for inherited in body["personas"].get("value", {}).get("inherited", []):
                inherited["sources"] = []


@asynccontextmanager
async def read_window(request: Request, budget: float | None) -> AsyncIterator[ReadBudget]:
    """受信入口只可通过 ASGI state 传单调绝对期限，不采用浏览器请求头。"""
    request.state.member_admission.reschedule(None)
    start = request.state.member_start
    # 会话刷新只可缩短入口已确定的截止点。
    updated = finite_time(getattr(request.state, "member_deadline", None))
    upstream = min(
        (v for v in (request.state.member_ingress, updated) if v is not None), default=None
    )
    end = deadline(start, budget, upstream - start if upstream is not None else None)
    loop = asyncio.get_running_loop()
    if loop.time() >= end:
        raise TimeoutError

    async def disconnect(window: asyncio.Timeout) -> None:
        while True:
            message = await request.receive()
            if message["type"] == "http.disconnect":
                if not window.expired():
                    window.reschedule(loop.time())
                return

    span = trace.get_current_span()
    source = "ingress" if upstream is not None and end == upstream else "runtime"
    span.set_attributes({"budget.source": source, "budget.seconds": end - start})
    state = ReadBudget(end)
    async with asyncio.timeout_at(end) as window:
        watcher = asyncio.create_task(disconnect(window))
        token = _active_budget.set(state)
        deadline_token = request_deadline.set(end)
        try:
            yield state
        finally:
            request_deadline.reset(deadline_token)
            _active_budget.reset(token)
            request.state.member_calls = state.calls
            span.set_attribute("upstream.calls", state.calls)
            watcher.cancel()
            await asyncio.gather(watcher, return_exceptions=True)


async def execute(
    request: Request,
    response: Response,
    ctx: RequestContext,
    operation: str,
    model: Any,
    **params: Any,
) -> Any:
    rt = services(request).members
    if rt is None:
        raise error("members.not_configured", 503)
    request.state.member_started = True
    basis = "personal"
    status = 500
    count: int | None = None
    unverified = False
    try:
        async with read_window(request, rt.timeout) as budget:
            identity = await rt.personal(ctx)
            budget.check()
            access = await rt.access(ctx, identity)
            budget.check()
            need = (
                ["memberUsers"]
                if operation in ("listMemberUsers", "getMemberUser")
                else ["memberTeams"]
            )
            if operation == "listMemberTeamUsers":
                need.append("memberUsers")
            basis = "+".join(["personal", *need])
            for resource in need:
                if access.get(resource) == "denied":
                    raise error("auth.om_forbidden", 403)
                if access.get(resource) != "visible":
                    raise error("members.access_unknown", 503)
            validate_query(request, params)
            raw = await rt.read(ctx, operation, params, access)
            adapter: TypeAdapter[Any] = TypeAdapter(model)
            value = adapter.validate_python(raw)
            body = adapter.dump_python(value, mode="json", by_alias=True, exclude_unset=True)
            redact(body, access, operation)
            response.headers["Cache-Control"] = "no-store"
            unverified = body.get("state") == "unverified"
            if not unverified:
                count = len(body["items"]) if "items" in body else 1
            budget.check()
            status = 200
            return body
    except TimeoutError as exc:
        status = 504
        count = None
        unverified = False
        raise error("members.timeout", 504) from exc
    except ValidationError as exc:
        status = 502
        raise error("upstream.unavailable", 502) from exc
    except ContextureError as exc:
        status = exc.status_code
        raise
    finally:
        span = trace.get_current_span()
        span.set_attributes({"status": status, "unverified": unverified})
        if count is not None:
            span.set_attribute("rows", count)
        request.state.member_rows = count
        request.state.member_unverified = unverified
        event = audit_scope(ctx, operation, params, basis, status, count)
        event["unverified"] = unverified
        await rt.audit(ctx, event)


Limit = Annotated[int, Query(ge=1, le=100)]
After = Annotated[str | None, Query(min_length=1, max_length=512, pattern="^[A-Za-z0-9_-]+$")]
TeamId = Annotated[UUID, Path(alias="teamId")]


@router.get(
    "/organization",
    operation_id="getMemberOrganization",
    response_model=MemberOrganization,
    response_model_exclude_unset=True,
)
async def organization(request: Request, response: Response, ctx: MemberContext) -> Any:
    return await execute(request, response, ctx, "getMemberOrganization", MemberOrganization)


@router.get(
    "/users",
    operation_id="listMemberUsers",
    response_model=Page[MemberRow],
    response_model_exclude_unset=True,
)
async def users(
    request: Request,
    response: Response,
    ctx: MemberContext,
    q: str | None = None,
    admins_only: Annotated[bool, Query(alias="adminsOnly")] = False,
    limit: Limit = 20,
    after: After = None,
) -> Any:
    return await execute(
        request,
        response,
        ctx,
        "listMemberUsers",
        Page[MemberRow],
        q=q,
        limit=limit,
        **({"adminsOnly": admins_only} if "adminsOnly" in request.query_params else {}),
        after=after,
    )


@router.get(
    "/users/{userId}",
    operation_id="getMemberUser",
    response_model=MemberDetail,
    response_model_exclude_unset=True,
)
async def user(
    request: Request,
    response: Response,
    ctx: MemberContext,
    user_id: Annotated[UUID, Path(alias="userId")],
) -> Any:
    return await execute(request, response, ctx, "getMemberUser", MemberDetail, userId=user_id)


@router.get(
    "/teams",
    operation_id="listMemberTeams",
    response_model=Page[TeamNode],
    response_model_exclude_unset=True,
)
async def teams(
    request: Request,
    response: Response,
    ctx: MemberContext,
    parent: Annotated[str | None, Query(alias="parentPath")] = None,
    limit: Limit = 20,
    after: After = None,
) -> Any:
    return await execute(
        request,
        response,
        ctx,
        "listMemberTeams",
        Page[TeamNode],
        parentPath=parent,
        limit=limit,
        after=after,
    )


@router.get(
    "/teams/{teamId}",
    operation_id="getMemberTeam",
    response_model=TeamDetail,
    response_model_exclude_unset=True,
)
async def team(
    request: Request,
    response: Response,
    ctx: MemberContext,
    team_id: TeamId,
    path: str | None = None,
) -> Any:
    return await execute(
        request, response, ctx, "getMemberTeam", TeamDetail, teamId=team_id, path=path
    )


@router.get(
    "/teams/{teamId}/users",
    operation_id="listMemberTeamUsers",
    response_model=Page[MemberRow],
    response_model_exclude_unset=True,
)
async def team_users(
    request: Request,
    response: Response,
    ctx: MemberContext,
    team_id: TeamId,
    path: str,
    limit: Limit = 20,
    after: After = None,
) -> Any:
    return await execute(
        request,
        response,
        ctx,
        "listMemberTeamUsers",
        Page[MemberRow],
        teamId=team_id,
        path=path,
        limit=limit,
        after=after,
    )


@router.get(
    "/teams/{teamId}/assets",
    operation_id="listMemberTeamAssets",
    response_model=Assets | Unverified,
    response_model_exclude_unset=True,
)
async def assets(
    request: Request,
    response: Response,
    ctx: MemberContext,
    team_id: TeamId,
    path: str,
    limit: Limit = 20,
    after: After = None,
) -> Any:
    return await execute(
        request,
        response,
        ctx,
        "listMemberTeamAssets",
        Assets | Unverified,
        teamId=team_id,
        path=path,
        limit=limit,
        after=after,
    )


@router.get(
    "/teams/{teamId}/assets/{assetId}",
    operation_id="getMemberTeamAsset",
    response_model=TeamAssetSummary,
    response_model_exclude_unset=True,
)
async def asset(
    request: Request,
    response: Response,
    ctx: MemberContext,
    team_id: TeamId,
    asset_id: Annotated[UUID, Path(alias="assetId")],
    path: str,
) -> Any:
    return await execute(
        request,
        response,
        ctx,
        "getMemberTeamAsset",
        TeamAssetSummary,
        teamId=team_id,
        assetId=asset_id,
        path=path,
    )

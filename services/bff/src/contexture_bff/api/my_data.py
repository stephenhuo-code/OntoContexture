"""048 浏览器边界。仅接受本人的 Web 会话与固定结构的检索条件。"""

from collections.abc import Callable, Coroutine
from dataclasses import replace
from time import perf_counter
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Path, Request, Response
from fastapi.routing import APIRoute
from pydantic import model_validator

from contexture_bff.adapters.om_client import OmScope, WriteOutcome, current_om_scope
from contexture_bff.api.deps import require_settings_context, services, session_row, settings
from contexture_bff.app.my_data import (
    ClosedModel,
    MyData,
    Search,
    Selection,
    Stats,
    observe,
    unconfigured,
)
from contexture_bff.audit import audit_operation
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError, InvalidToken

WebContext = Annotated[RequestContext, Depends(require_settings_context)]


class Relation(ClosedModel):
    following: bool | None
    index_status: Literal["synced", "lagging", "unknown"]

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if self.following is None and self.index_status != "unknown":
            raise ValueError("本人关系未知，无法确认索引同步状态")
        return self


class Receipt(ClosedModel):
    outcome: WriteOutcome
    relation: Relation


class MyDataRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handle = super().get_route_handler()

        async def audited(request: Request) -> Response:
            started = perf_counter()
            state = request.state
            outcome = "failed"
            try:
                result = await handle(request)
                # session_row 命中请求内缓存。返回前再向会话存储核实身份与范围。
                current = await services(request).sessions.get_session(state.session_id)
                if current is None:
                    raise InvalidToken()
                if (
                    current != state.my_data_session
                    or current_om_scope.get() != state.my_data_shell
                ):
                    raise ContextureError(
                        "mydata.denied", "会话已变化，请重新进入", status_code=403
                    )
                outcome = getattr(state, "audit_outcome", "completed")
                return result
            except ContextureError as exc:
                if (
                    exc.status_code in (401, 403, 404)
                    or getattr(state, "audit_basis", None) == "mydata.G4"
                ):
                    outcome = "denied"
                elif exc.status_code == 409:
                    outcome = "conflict"
                raise
            finally:
                observe(self.operation_id or self.name, outcome, started)
                audit_operation(
                    getattr(state, "settings_actor", None),
                    caller=self.operation_id or self.name,
                    token_source="session" if getattr(state, "session", None) else "unknown",
                    basis=getattr(state, "audit_basis", "web.session"),
                    target=getattr(state, "audit_target", self.path),
                    action="write" if request.method in ("PUT", "DELETE") else "read",
                    outcome=outcome,
                    row_count=getattr(state, "my_data_rows", None),
                )

        return audited


async def require_session(request: Request, ctx: WebContext) -> None:
    # 045 已验证受信主体、租户和会话。048 的 POST 与变更还必须明确给出同源 Origin。
    if not ctx.user_id:
        raise ContextureError("mydata.denied", "无权访问", status_code=403)
    request.state.my_data_session = replace(request.state.session)
    session = request.state.my_data_session
    request.state.my_data_shell = OmScope(
        persona_id=session.persona_id, domain_fqn=session.domain_fqn
    )
    cfg = settings(request)
    origin = request.headers.get("origin")
    if (
        (origin is not None and origin != cfg.public_url.rstrip("/"))
        or (request.method != "GET" and not origin)
        or request.headers.get("sec-fetch-site") == "cross-site"
    ):
        raise ContextureError("mydata.denied", "请求来源不匹配", status_code=403)
    if (
        request.query_params
        or (request.method != "POST" and await request.body())
        or (
            "x-my-data-recheck" in request.headers
            and not (request.method == "GET" and request.url.path.endswith("/follow"))
        )
    ):
        raise ContextureError("mydata.invalid", "不支持的请求参数", status_code=422)


async def authorized(request: Request, ctx: WebContext) -> MyData:
    started = perf_counter()
    outcome = "failed"
    try:
        reader = await _resolve(request, ctx)
        outcome = "completed"
        return reader
    except ContextureError as exc:
        if exc.status_code in (401, 403):
            outcome = "denied"
        raise
    finally:
        observe("authorize", outcome, started)


async def _resolve(request: Request, ctx: RequestContext) -> MyData:
    access = services(request).my_data
    if access is None:
        raise unconfigured()
    request.state.audit_basis = "user.personal"
    try:
        scope = await access.authorize(ctx)
    except TimeoutError as exc:
        raise ContextureError("mydata.timeout", "资产授权超时", status_code=504) from exc
    if current_om_scope.get() != request.state.my_data_shell:
        raise ContextureError("mydata.denied", "会话已变化，请重新进入", status_code=403)
    row = await session_row(request)
    if row is None or scope.domain != row[1].domain_fqn:
        raise unconfigured()
    return MyData(access, ctx, scope)


router = APIRouter(
    route_class=MyDataRoute, prefix="/bff/v1/my-data", dependencies=[Depends(require_session)]
)


@router.post("/search", operation_id="searchMyData")
async def search(body: Search, request: Request, ctx: WebContext) -> dict[str, Any]:
    request.state.audit_target = (
        f"{body.tab}.{body.type or 'all'}.page.{body.page}.asset.name.displayName.follow"
    )
    reader = await authorized(request, ctx)
    data = await reader.search(body)
    # 未支持或中断不能算作已证实的空集。只计实际交付的页，不计内部前缀。
    if data["pageState"] != "interrupted" and (data["items"] or not data["issues"]):
        request.state.my_data_rows = len(data["items"])
    if data["pageState"] == "interrupted" or data["issues"]:
        request.state.audit_outcome = "partial"
    return data


@router.get("/stats", operation_id="getMyDataStats", response_model=Stats)
async def stats(request: Request, ctx: WebContext) -> dict[str, Any]:
    request.state.audit_target = "owned.stats.total.table.database"
    reader = await authorized(request, ctx)
    counts = await reader.stats()
    known = [key for key in ("total", "table", "database") if counts[key] is not None]
    request.state.audit_target = "owned.stats." + (".".join(known) or "unknown")
    if None in counts.values():
        request.state.audit_outcome = "partial"
    return counts


@router.post("/summary", operation_id="getMyDataSummary")
async def summary(body: Selection, request: Request, ctx: WebContext) -> dict[str, Any]:
    ref = body.asset
    target = ref.parent_table_id or ref.id
    fields = "owners.domains.description.follow" + (".columns" if ref.parent_table_id else "")
    request.state.audit_target = f"{body.search.tab}.{ref.entity_type}.{target}.{fields}"
    reader = await authorized(request, ctx)
    data = await reader.summary(body)
    request.state.my_data_rows = 1
    visible = [field for field in fields.split(".") if field not in data["unavailable"]]
    request.state.audit_target = ".".join(
        [body.search.tab, ref.entity_type, target, "asset", *visible]
    )
    if data["unavailable"]:
        request.state.audit_outcome = "partial"
    return data


@router.get(
    "/tables/{tableId}/follow",
    operation_id="getMyDataFollow",
    response_model=Relation,
    response_model_exclude_unset=True,
)
async def follow_state(
    request: Request,
    ctx: WebContext,
    table_id: Annotated[UUID, Path(alias="tableId")],
    # 未具备签发和校验能力。此头不作授权依据，只按当前关系核实。
    _recheck: Annotated[str | None, Header(alias="X-My-Data-Recheck", min_length=1)] = None,
) -> dict[str, Any]:
    request.state.audit_target = f"table.{table_id}.following.indexStatus"
    reader = await authorized(request, ctx)
    relation = await reader.relation(str(table_id))
    if relation["following"] is not None:
        request.state.my_data_rows = 1
    if relation["indexStatus"] == "unknown":
        request.state.audit_outcome = "partial"
    return relation


@router.put(
    "/tables/{tableId}/follow",
    operation_id="followMyDataTable",
    response_model=Receipt,
    response_model_exclude_unset=True,
)
@router.delete(
    "/tables/{tableId}/follow",
    operation_id="unfollowMyDataTable",
    response_model=Receipt,
    response_model_exclude_unset=True,
)
async def change_follow(
    request: Request, ctx: WebContext, table_id: Annotated[UUID, Path(alias="tableId")]
) -> dict[str, Any]:
    request.state.audit_target = f"table.{table_id}.follow"
    await authorized(request, ctx)
    request.state.audit_basis = "mydata.G4"
    # G4 尚未证实。不调用 OM 写接口。
    raise unconfigured()

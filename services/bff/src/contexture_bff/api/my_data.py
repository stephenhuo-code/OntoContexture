"""048 浏览器边界。仅接受本人的 Web 会话与固定结构的检索条件。"""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Request

from contexture_bff.api.deps import services, session_row, settings
from contexture_bff.api.sources import WebContext
from contexture_bff.app.my_data import MyData, Search, Selection, Stats, unconfigured
from contexture_core.errors import ContextureError, InvalidToken


async def require_session(request: Request, ctx: WebContext) -> None:
    row = await session_row(request)
    if row is None:
        raise InvalidToken()
    cfg = settings(request)
    if ctx.tenant_id != cfg.tenant_id or not ctx.user_id or ctx.user_id != row[1].user_id:
        raise ContextureError("mydata.denied", "无权访问", status_code=403)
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
    access = services(request).my_data
    if access is None:
        raise unconfigured()
    scope = await access.authorize(ctx)
    row = await session_row(request)
    if row is None or scope.domain != row[1].domain_fqn:
        raise unconfigured()
    return MyData(access, ctx, scope)


router = APIRouter(prefix="/bff/v1/my-data", dependencies=[Depends(require_session)])


@router.post("/search", operation_id="searchMyData")
async def search(body: Search, request: Request, ctx: WebContext) -> dict[str, Any]:
    reader = await authorized(request, ctx)
    return await reader.search(body)


@router.get("/stats", operation_id="getMyDataStats", response_model=Stats)
async def stats(request: Request, ctx: WebContext) -> dict[str, Any]:
    reader = await authorized(request, ctx)
    return await reader.stats()


@router.post("/summary", operation_id="getMyDataSummary")
async def summary(body: Selection, request: Request, ctx: WebContext) -> dict[str, Any]:
    reader = await authorized(request, ctx)
    return await reader.summary(body)


@router.get("/tables/{tableId}/follow", operation_id="getMyDataFollow")
async def follow_state(
    request: Request, ctx: WebContext, table_id: Annotated[UUID, Path(alias="tableId")]
) -> dict[str, Any]:
    reader = await authorized(request, ctx)
    return await reader.relation(str(table_id))


@router.put("/tables/{tableId}/follow", operation_id="followMyDataTable")
@router.delete("/tables/{tableId}/follow", operation_id="unfollowMyDataTable")
async def change_follow(table_id: Annotated[UUID, Path(alias="tableId")]) -> dict[str, Any]:
    # G4 尚未证实。不调用 OM 写接口。
    raise unconfigured()

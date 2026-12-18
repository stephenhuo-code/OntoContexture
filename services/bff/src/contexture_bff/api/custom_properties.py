"""049 浏览器会话边界。未装配 045 资格与审计能力前禁用。"""

from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from contexture_bff.api.deps import services, session_row, settings
from contexture_bff.api.sources import WebContext
from contexture_bff.app.custom_properties import (
    Category,
    CustomProperties,
    MyPropertyEdit,
    PropertyCreate,
    PropertyEdit,
    Target,
)
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError, InvalidToken, error_body


class PropertyRoute(APIRoute):
    """失败也不缓存，不透传 OM 消息、字段值或请求体校验细节。"""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                response = await handler(request)
            except RequestValidationError:
                response = JSONResponse(
                    error_body("properties.invalid_input", "属性参数不合法"), 422
                )
            except ContextureError as exc:
                message = (
                    exc.message
                    if exc.code.startswith(("properties.", "om.conditional_write"))
                    else {
                        401: "请重新登录",
                        403: "无权访问自定义属性",
                        404: "属性已不存在",
                    }.get(exc.status_code, "自定义属性暂不可用")
                )
                response = JSONResponse(error_body(exc.code, message), exc.status_code)
                if exc.status_code == 401:
                    response.headers["WWW-Authenticate"] = "Bearer"
            response.headers["Cache-Control"] = "private, no-store"
            return response

        return handle


router = APIRouter(prefix="/bff/v1/custom-properties", route_class=PropertyRoute)


async def guard(request: Request, ctx: WebContext) -> RequestContext:
    session = await session_row(request)
    if not session or session[1].user_id != ctx.user_id:
        raise InvalidToken()
    origin = request.headers.get("origin")
    if (
        origin is not None and origin != settings(request).public_url.rstrip("/")
    ) or request.headers.get("sec-fetch-site") == "cross-site":
        raise ContextureError("auth.web_access_denied", "不允许跨站访问", status_code=403)
    if request.query_params or "if-match" in request.headers:
        raise ContextureError("properties.invalid_input", "不支持的请求参数", status_code=422)
    return ctx


Subject = Annotated[RequestContext, Depends(guard)]


def service(request: Request) -> CustomProperties:
    props = services(request).custom_properties
    if props is None:
        raise ContextureError("upstream.unavailable", "自定义属性尚未配置", status_code=503)
    return props


@router.get("/definitions/{category}", operation_id="listCustomPropertyDefinitions")
async def catalog(request: Request, ctx: Subject, category: Category) -> dict[str, Any]:
    return await service(request).catalog(ctx, category)


@router.post("/definitions/{category}", operation_id="createCustomPropertyDefinition")
async def create(
    request: Request, ctx: Subject, category: Category, body: PropertyCreate
) -> dict[str, Any]:
    return await service(request).catalog(ctx, category, body)


@router.patch("/definitions/{category}", operation_id="editCustomPropertyDefinition")
async def edit(
    request: Request, ctx: Subject, category: Category, body: PropertyEdit
) -> dict[str, Any]:
    return await service(request).catalog(ctx, category, body)


@router.get("/me/values", operation_id="getMyCustomPropertyValues")
async def values(request: Request, ctx: Subject) -> dict[str, Any]:
    return await service(request).values(ctx)


@router.patch("/me/values", operation_id="updateMyCustomPropertyValue")
async def value(request: Request, ctx: Subject, body: MyPropertyEdit) -> dict[str, Any]:
    return await service(request).values(ctx, body)


@router.get("/creation/{target}", operation_id="listCreationCustomProperties")
async def creation(request: Request, ctx: Subject, target: Target) -> dict[str, Any]:
    return await service(request).creation(ctx, target)

"""049 浏览器会话边界。复用 045 个人空间身份和审计。"""

import json
import logging
from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from contexture_bff import audit
from contexture_bff.adapters.om_custom_properties import ReadStats, stats
from contexture_bff.api import deps
from contexture_bff.api.deps import services, settings
from contexture_bff.app.custom_properties import (
    Category,
    CustomProperties,
    MyPropertyEdit,
    PropertyCreate,
    PropertyEdit,
    Target,
    unconfirmed,
)
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError, error_body


class PropertyRoute(APIRoute):
    """失败也不缓存，不透传 OM 消息、字段值或请求体校验细节。"""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def respond(request: Request) -> Response:
            try:
                response = await handler(request)
            except RequestValidationError:
                response = JSONResponse(
                    error_body("properties.invalid_input", "属性参数不合法"), 422
                )
            except ContextureError as exc:
                if (
                    request.method in ("PATCH", "POST")
                    and exc.code == "om.precondition_failed"
                    and exc.status_code in (409, 412)
                ):
                    exc = ContextureError(
                        "properties.conflict", "属性已变化，请重新读取", status_code=409
                    )
                if (
                    exc.status_code == 409
                    and exc.code
                    in (
                        "properties.conflict",
                        "properties.name_conflict",
                    )
                    and (current := stats.get())
                ):
                    current.outcome = "conflict"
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

        async def handle(request: Request) -> Response:
            current = ReadStats()
            token = stats.set(current)
            outcome = "failed"
            try:
                response = await respond(request)
                if response.status_code in (401, 403):
                    outcome = "denied"
                elif response.status_code == 409 and current.outcome == "conflict":
                    outcome = "conflict"
                elif response.status_code == 200:
                    outcome = (
                        "completed" if request.method == "GET" else current.outcome or "failed"
                    )
                return response
            finally:
                stats.reset(token)
                actor = getattr(request.state, "settings_actor", None)
                if actor:
                    logging.getLogger("contexture_bff.custom_properties").info(
                        json.dumps(
                            {
                                "trace_id": actor.trace_id,
                                "operation": self.operation_id,
                                "outcome": outcome,
                                "calls": current.calls,
                                "pages": current.pages,
                                "upstream_ms": round(current.upstream_ms, 3),
                                "readback_ms": current.readback_ms,
                            }
                        )
                    )
                record = getattr(audit, "audit_operation", None)
                if record:
                    record(
                        getattr(request.state, "settings_actor", None),
                        caller=self.operation_id,
                        token_source="session"
                        if getattr(request.state, "session", None)
                        else "unknown",
                        basis=current.basis or getattr(request.state, "audit_basis", "web.session"),
                        target=current.target or getattr(request.state, "audit_target", self.path),
                        action="read" if request.method == "GET" else "write",
                        outcome=outcome,
                    )

        return handle


router = APIRouter(prefix="/bff/v1/custom-properties", route_class=PropertyRoute)


async def guard(
    request: Request, ctx: Annotated[RequestContext, Depends(deps.require_settings_context)]
) -> RequestContext:
    origin = request.headers.get("origin")
    if (
        origin is not None and origin != settings(request).public_url.rstrip("/")
    ) or request.headers.get("sec-fetch-site") == "cross-site":
        raise ContextureError("auth.web_access_denied", "不允许跨站访问", status_code=403)
    if (
        request.query_params
        or "if-match" in request.headers
        or (
            request.method in ("POST", "PATCH")
            and any(key in request.headers for key in ("if-none-match", "if-unmodified-since"))
        )
    ):
        raise ContextureError("properties.invalid_input", "不支持的请求参数", status_code=422)
    return ctx


Subject = Annotated[RequestContext, Depends(guard)]


def service(request: Request) -> CustomProperties:
    svc = services(request)
    if not callable(getattr(audit, "audit_operation", None)):
        raise ContextureError("upstream.unavailable", "自定义属性尚未配置", status_code=503)
    if svc.custom_properties is not None:
        return svc.custom_properties
    if svc.shell is None:
        raise ContextureError("upstream.unavailable", "自定义属性尚未配置", status_code=503)
    return CustomProperties.from_access(svc.shell.om, deps.settings_access(request))


def verified_result(result: dict[str, Any]) -> dict[str, Any]:
    """只允许当前请求内经过独立结果判定的响应离开 BFF。"""
    current = stats.get()
    if current is None or current.confirmed is None or current.confirmed != result:
        unconfirmed()
    return current.confirmed


@router.get("/definitions/{category}", operation_id="listCustomPropertyDefinitions")
async def catalog(request: Request, ctx: Subject, category: Category) -> dict[str, Any]:
    request.state.audit_basis = f"{category}.ViewCustomFields"
    request.state.audit_target = f"type/{category}/customProperties"
    return await service(request).catalog(ctx, category)


@router.post("/definitions/{category}", operation_id="createCustomPropertyDefinition")
async def create(
    request: Request, ctx: Subject, category: Category, body: PropertyCreate
) -> dict[str, Any]:
    request.state.audit_basis = "type.Create"
    request.state.audit_target = f"type/{category}/customProperties"
    return verified_result(await service(request).catalog(ctx, category, body))


@router.patch("/definitions/{category}", operation_id="editCustomPropertyDefinition")
async def edit(
    request: Request, ctx: Subject, category: Category, body: PropertyEdit
) -> dict[str, Any]:
    request.state.audit_basis = "type.EditAll"
    request.state.audit_target = f"type/{category}/customProperties"
    return verified_result(await service(request).catalog(ctx, category, body))


@router.get("/me/values", operation_id="getMyCustomPropertyValues")
async def values(request: Request, ctx: Subject) -> dict[str, Any]:
    request.state.audit_basis = "user.ViewCustomFields"
    request.state.audit_target = "user/self/extension"
    return await service(request).values(ctx)


@router.patch("/me/values", operation_id="updateMyCustomPropertyValue")
async def value(request: Request, ctx: Subject, body: MyPropertyEdit) -> dict[str, Any]:
    request.state.audit_basis = "user.EditCustomFields"
    request.state.audit_target = "user/self/extension"
    return verified_result(await service(request).values(ctx, body))


@router.get("/creation/{target}", operation_id="listCreationCustomProperties")
async def creation(request: Request, ctx: Subject, target: Target) -> dict[str, Any]:
    request.state.audit_basis = "type.ViewBasic"
    request.state.audit_target = f"type/{target}/customProperties"
    return await service(request).creation(ctx, target)

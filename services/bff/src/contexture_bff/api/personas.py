"""046 session-only management. Configuration writes stay closed at G1–G3."""

from collections.abc import AsyncIterator
from contextlib import suppress
from typing import Annotated, Any, Literal, NoReturn, Protocol, Self, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)
from pydantic.alias_generators import to_camel
from starlette.convertors import StringConvertor, register_url_convertor

from contexture_bff import audit
from contexture_bff.adapters.om_client import OmClient
from contexture_bff.adapters.om_personas import collisions, directory
from contexture_bff.api import deps
from contexture_bff.api.deps import session_row
from contexture_bff.api.shell import shell_service
from contexture_bff.app.personas import default_row, detail, management_page, reference
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError, InvalidToken


class PersonaSegment(StringConvertor):
    """Reserve system-default for every method. FastAPI still validates UUIDs."""

    regex = r"(?!system-default(?:/|$))[^/]+"


register_url_convertor("persona_segment", PersonaSegment())

# 045 owns the route wrapper. Without the shared gate and audit sink, fail closed.
route_type = getattr(deps, "SettingsRoute", APIRoute)
router = APIRouter(prefix="/bff/v1/personas", route_class=route_type)
WebContext = Annotated[
    RequestContext, Depends(getattr(deps, "require_settings_context", deps.require_web_context))
]


class PersonalAccess(Protocol):
    async def require_personal(self, ctx: RequestContext) -> dict[str, Any]: ...


async def authorized(
    request: Request, response: Response, ctx: WebContext
) -> AsyncIterator[OmClient]:
    row = await session_row(request)
    if not row or not ctx.user_id or row[1].user_id != ctx.user_id:
        raise InvalidToken("请重新登录")
    if route_type is APIRoute and (
        request.headers.get("authorization")
        or ctx.tenant_id != deps.settings(request).tenant_id
        or (
            request.method != "GET"
            and (
                request.headers.get("sec-fetch-site") == "cross-site"
                or request.headers.get("origin")
                not in (None, str(deps.settings(request).public_url).rstrip("/"))
            )
        )
    ):
        raise ContextureError("authz.denied", "需要同源会话", status_code=403)
    access = getattr(deps, "settings_access", None)
    emit = getattr(audit, "audit_operation", None)
    if not callable(emit) or not callable(access):
        raise ContextureError("persona.audit_unavailable", "审计能力尚未就绪", status_code=503)
    response.headers["Cache-Control"] = "no-store"
    target = request.scope["route"].path_format
    if "personaId" in request.path_params:
        with suppress(ValueError):
            target = target.replace("{personaId}", str(UUID(request.path_params["personaId"])))
    request.state.audit_target = target
    outcome = "failed"
    try:
        om = shell_service(request).om
        request.state.audit_basis = "user.isAdmin"
        user = await cast(PersonalAccess, access(request)).require_personal(ctx)
        if not isinstance(user.get("isAdmin"), bool):
            raise ContextureError("persona.access_unknown", "无法核实管理权限", status_code=503)
        if user["isAdmin"] is not True:
            raise ContextureError("auth.om_forbidden", "需要 OM 管理员权限", status_code=403)
        # SettingsRoute reads this before dependency teardown, only on normal return.
        # Exceptions are classified by the shared wrapper.
        request.state.audit_outcome = "success"
        yield om
        outcome = "success"
    except RequestValidationError:
        outcome = "invalid"
        raise
    except ContextureError as exc:
        outcome = {
            401: "denied",
            403: "denied",
            404: "not_found",
            409: "conflict",
            503: "unavailable",
        }.get(exc.status_code, "failed")
        raise
    finally:
        request.state.audit_outcome = outcome
        if route_type is APIRoute:
            emit(
                ctx,
                caller="personas",
                token_source="session",  # noqa: S106 - enum classification only
                basis="web_session+om_admin",
                target=target,
                action="read" if request.method == "GET" else "write",
                outcome=outcome,
            )


Admin = Annotated[OmClient, Depends(authorized, scope="function")]


@router.get("", operation_id="listManagedPersonas")
async def managed(
    om: Admin,
    ctx: WebContext,
    q: str = "",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    after: Annotated[str | None, Query(min_length=1)] = None,
) -> dict[str, Any]:
    return management_page(ctx, await directory(om, ctx, members=True), q, limit, after)


@router.get("/system-default", operation_id="getPersonaSystemDefault")
async def system_default(om: Admin, ctx: WebContext) -> dict[str, Any]:
    rows = await directory(om, ctx)
    current = default_row(rows)
    return {
        "current": reference(current, collisions(rows)) if current else None,
        "canChange": False,
    }


@router.get("/{personaId:persona_segment}", operation_id="getManagedPersona")
async def managed_detail(
    persona_id: Annotated[UUID, Path(alias="personaId")], om: Admin, ctx: WebContext
) -> dict[str, Any]:
    return await detail(om, ctx, str(persona_id))


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel)


class UserKey(Payload):
    type: Literal["user"]
    id: UUID


Display = Annotated[str, StringConstraints(strip_whitespace=True, max_length=128)]


class Create(Payload):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
    display_name: Display = ""
    description: str = ""
    direct_members: list[UserKey] = Field(default_factory=list)

    @field_validator("name", mode="before")
    @classmethod
    def valid_name(cls, value: object) -> object:
        if isinstance(value, str) and (
            "::" in value or any(ord(c) < 32 or c in '>"' for c in value)
        ):
            raise ValueError("名称含有不允许的字符")
        return value

    @model_validator(mode="after")
    def unique_members(self) -> Self:
        if len({u.id for u in self.direct_members}) != len(self.direct_members):
            raise ValueError("直接成员重复")
        return self


class Based(Payload):
    baseline: str = Field(min_length=1)


class Edit(Based):
    display_name: Display | None = None
    description: str | None = None

    @model_validator(mode="after")
    def changed(self) -> Self:
        if not self.model_fields_set.intersection({"description", "display_name"}):
            raise ValueError("请指定要修改的字段")
        return self


class Members(Based):
    add: list[UserKey]
    remove: list[UserKey]

    @model_validator(mode="after")
    def disjoint(self) -> Self:
        changes = self.add + self.remove
        if not changes or len({u.id for u in changes}) != len(changes):
            raise ValueError("请指定不重复且互斥的成员变更")
        return self


class ChangeDefault(Based):
    expected_id: UUID | None
    target_id: UUID | None

    @model_validator(mode="after")
    def different(self) -> Self:
        if self.expected_id == self.target_id:
            raise ValueError("默认项没有变化")
        return self


def unavailable() -> NoReturn:
    raise ContextureError(
        "om.conditional_write_unavailable", "当前无法保证安全写入，操作未执行", status_code=503
    )


@router.post("", operation_id="createManagedPersona")
async def create(om: Admin, body: Create) -> None:
    unavailable()


@router.put("/system-default", operation_id="changePersonaSystemDefault")
async def change_default(om: Admin, body: ChangeDefault) -> None:
    unavailable()


@router.patch("/{personaId:persona_segment}", operation_id="editManagedPersona")
async def edit(persona_id: Annotated[UUID, Path(alias="personaId")], om: Admin, body: Edit) -> None:
    unavailable()


@router.patch(
    "/{personaId:persona_segment}/direct-members", operation_id="changePersonaDirectMembers"
)
async def members(
    persona_id: Annotated[UUID, Path(alias="personaId")], om: Admin, body: Members
) -> None:
    unavailable()

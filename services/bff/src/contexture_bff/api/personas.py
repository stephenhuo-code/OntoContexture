"""046 session-only management. Configuration writes stay closed pending G2 and G3."""

from collections.abc import Iterator
from contextlib import contextmanager, suppress
from typing import Annotated, Any, Literal, NoReturn, Self
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request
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

from contexture_bff.adapters.om_client import OmClient
from contexture_bff.adapters.om_personas import directory
from contexture_bff.api import deps
from contexture_bff.api.shell import shell_service
from contexture_bff.app.personas import detail, management_page, system_state
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError


class PersonaSegment(StringConvertor):
    """Reserve system-default for every method. FastAPI still validates UUIDs."""

    regex = r"(?!system-default(?:/|$))[^/]+"


register_url_convertor("persona_segment", PersonaSegment())

router = APIRouter(prefix="/bff/v1/personas", route_class=deps.SettingsRoute)
WebContext = Annotated[RequestContext, Depends(deps.require_settings_context)]


async def authorized(request: Request, ctx: WebContext) -> OmClient:
    # SettingsRoute records one route decision, including failures before this dependency.
    target = request.scope["route"].path_format
    if "personaId" in request.path_params:
        with suppress(ValueError):
            target = target.replace("{personaId}", str(UUID(request.path_params["personaId"])))
    request.state.audit_target = target
    request.state.audit_basis = "user.isAdmin"
    user = await deps.settings_access(request).require_personal(ctx)
    if not isinstance(user.get("isAdmin"), bool):
        raise ContextureError("persona.access_unknown", "无法核实管理权限", status_code=503)
    if user["isAdmin"] is not True:
        raise ContextureError("auth.om_forbidden", "需要 OM 管理员权限", status_code=403)
    request.state.audit_outcome = "success"
    return shell_service(request).om


Admin = Annotated[OmClient, Depends(authorized)]


@contextmanager
def management_read() -> Iterator[None]:
    """OM errors can contain raw user references. Keep the decision and trace only."""
    try:
        yield
    except ContextureError as exc:
        if exc.code != "auth.om_forbidden" and not exc.code.startswith("upstream."):
            raise
        message = {403: "无权查看 Persona", 404: "找不到该 Persona"}.get(
            exc.status_code, "Persona 读取失败，请重试"
        )
        raise ContextureError(exc.code, message, status_code=exc.status_code) from None


@router.get("", operation_id="listManagedPersonas")
async def managed(
    om: Admin,
    ctx: WebContext,
    q: str = "",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    after: Annotated[str | None, Query(min_length=1)] = None,
) -> dict[str, Any]:
    with management_read():
        return management_page(ctx, await directory(om, ctx, members=True), q, limit, after)


@router.get("/system-default", operation_id="getPersonaSystemDefault")
async def system_default(om: Admin, ctx: WebContext) -> dict[str, Any]:
    with management_read():
        return await system_state(om, ctx)


@router.get("/{personaId:persona_segment}", operation_id="getManagedPersona")
async def managed_detail(
    persona_id: Annotated[UUID, Path(alias="personaId")], om: Admin, ctx: WebContext
) -> dict[str, Any]:
    with management_read():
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

    @field_validator("baseline")
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("缺少比较基线")
        return value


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

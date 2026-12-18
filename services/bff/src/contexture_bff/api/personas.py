"""046 session-only management. Configuration writes stay closed at G1–G3."""

from collections.abc import AsyncIterator
from contextlib import suppress
from typing import Annotated, Any, Literal, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from contexture_bff import audit
from contexture_bff.adapters.om_client import OmClient
from contexture_bff.adapters.om_personas import collisions, directory
from contexture_bff.api.deps import session_row
from contexture_bff.api.shell import shell_service
from contexture_bff.api.sources import WebContext
from contexture_bff.app.personas import default_row, detail, management_page, reference
from contexture_core.errors import ContextureError, InvalidToken

router = APIRouter(prefix="/bff/v1/personas")


async def authorized(
    request: Request, response: Response, ctx: WebContext
) -> AsyncIterator[OmClient]:
    row = await session_row(request)
    if not row or not ctx.user_id or row[1].user_id != ctx.user_id:
        raise InvalidToken("请重新登录")
    emit = getattr(audit, "audit_operation", None)
    if not callable(emit):
        raise ContextureError("persona.audit_unavailable", "审计能力尚未就绪", status_code=503)
    response.headers["Cache-Control"] = "no-store"
    outcome = "failed"
    try:
        om = shell_service(request).om
        user = await om.request(
            ctx, "GET", "/users/loggedInUser", persona=False, domain_rule="none"
        )
        if not isinstance(user, dict) or not isinstance(user.get("isAdmin"), bool):
            raise ContextureError("persona.access_unknown", "无法核实管理权限", status_code=503)
        if user["isAdmin"] is not True:
            raise ContextureError("auth.om_forbidden", "需要 OM 管理员权限", status_code=403)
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
        target = request.scope["route"].path
        if "personaId" in request.path_params:
            with suppress(ValueError):
                target = target.replace("{personaId}", str(UUID(request.path_params["personaId"])))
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


@router.get("/{personaId}", operation_id="getManagedPersona")
async def managed_detail(
    persona_id: Annotated[UUID, Path(alias="personaId")], om: Admin, ctx: WebContext
) -> dict[str, Any]:
    return await detail(om, ctx, str(persona_id))


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel)


class UserKey(Payload):
    type: Literal["user"]
    id: UUID


class Create(Payload):
    name: str = Field(min_length=1, max_length=128)
    display_name: str = Field(default="", max_length=128)
    description: str = ""
    direct_members: list[UserKey] = Field(default_factory=list)


class Based(Payload):
    baseline: str = Field(min_length=1)


class Edit(Based):
    display_name: str | None = Field(default=None, max_length=128)
    description: str | None = None


class Members(Based):
    add: list[UserKey]
    remove: list[UserKey]


class ChangeDefault(Based):
    expected_id: UUID | None
    target_id: UUID | None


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


@router.patch("/{personaId}", operation_id="editManagedPersona")
async def edit(persona_id: Annotated[UUID, Path(alias="personaId")], om: Admin, body: Edit) -> None:
    unavailable()


@router.patch("/{personaId}/direct-members", operation_id="changePersonaDirectMembers")
async def members(
    persona_id: Annotated[UUID, Path(alias="personaId")], om: Admin, body: Members
) -> None:
    unavailable()

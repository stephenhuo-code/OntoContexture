"""045 个人空间仅面向有会话的浏览器。"""

import re
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, StrictStr

from contexture_bff.adapters.om_settings import SettingsReader, permission_digest, read_self, refs
from contexture_bff.adapters.om_shell import holdings
from contexture_bff.api.deps import SettingsRoute, require_settings_context, settings_access
from contexture_bff.api.shell import shell_service
from contexture_bff.app.settings_access import Visibility
from contexture_bff.app.settings_profile import BIO_WRITE_VERIFIED, save_bio
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

router = APIRouter(prefix="/bff/v1/settings", route_class=SettingsRoute)
Actor = Annotated[RequestContext, Depends(require_settings_context)]


@router.get("/access", operation_id="getSettingsAccess")
async def get_access(request: Request, response: Response, ctx: Actor) -> dict[str, Visibility]:
    response.headers["Cache-Control"] = "no-store"
    result = await settings_access(request).resolve_access(ctx)
    if "unknown" in result.values():
        request.state.audit_outcome = "partial"
    return result


def _failure(exc: Exception) -> dict[str, str]:
    if isinstance(exc, ContextureError):
        if exc.status_code == 403:
            return {"status": "denied"}
        if exc.code == "settings.unconfigured":
            return {"status": "unconfigured"}
    return {"status": "failed"}


def _contact(user: dict[str, Any]) -> str | None:
    email = user.get("email")
    if (
        user.get("isEmailVerified") is not True
        or not isinstance(email, str)
        or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
    ):
        return None
    if email.split("@")[1].rstrip(".").casefold() == "contexture.local":
        return None
    return email


async def _default(request: Request, ctx: RequestContext, user: dict[str, Any]) -> dict[str, Any]:
    shell = shell_service(request)
    checked = shell.checked_personas(ctx, user)
    unset = {"status": "ready", "persona": None}
    default = checked.get("defaultPersona")
    if not default:
        return unset
    held = holdings(checked)
    target = next((p for p in held if p["id"] == default["id"]), None)
    if not target or await shell.is_system_default(ctx, target["id"]):
        return unset
    if "disambiguate" not in target:
        raise ValueError("无法确认同名 Persona")
    return {
        "status": "ready",
        "persona": {
            "id": target["id"],
            "type": "persona",
            "name": target["name"],
            "fixedName": target["fixedName"],
            "disambiguate": target["disambiguate"],
        },
    }


async def _read_projection(
    om: SettingsReader, ctx: RequestContext, admitted_id: str, fields: str
) -> dict[str, Any]:
    """每块独立读取，主体不一致按该块读取失败处理。"""
    user = await read_self(om, ctx, fields)
    if user["id"] != admitted_id:
        raise ValueError("user")
    return user


@router.get("/profile", operation_id="getSettingsProfile")
async def profile(request: Request, ctx: Actor) -> dict[str, Any]:
    svc = settings_access(request)
    request.state.audit_basis = "user.personal"
    request.state.audit_target = "user.self.profile"
    me = await svc.require_personal(ctx)
    description = me.get("description")
    core: dict[str, Any] = {
        "status": "ready",
        "preferredName": me.get("displayName") or None,
        "contactEmail": _contact(me),
        "description": description,
        "canEditDescription": False,
    }
    if not isinstance(description, str | None) or not isinstance(core["preferredName"], str | None):
        core = {"status": "failed"}
    try:
        user = await _read_projection(svc.om, ctx, me["id"], "teams,domains")
        affiliations: dict[str, Any] = {
            "status": "ready",
            "teams": refs(user, "teams", "team"),
            "domains": refs(user, "domains", "domain"),
        }
    except (ContextureError, ValueError) as exc:
        affiliations = _failure(exc)
    try:
        user = await _read_projection(
            svc.om, ctx, me["id"], "personas,inheritedPersonas,defaultPersona"
        )
        default = await _default(request, ctx, user)
    except (ContextureError, ValueError) as exc:
        default = _failure(exc)
    if any(part["status"] != "ready" for part in (core, affiliations, default)):
        request.state.audit_outcome = "partial"
    return {"core": core, "affiliations": affiliations, "personalDefault": default}


class BioEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    originalDescription: StrictStr | None  # noqa: N815
    description: StrictStr


@router.patch("/profile/bio", operation_id="updateSettingsBio")
async def update_bio(
    request: Request, response: Response, ctx: Actor, body: BioEdit
) -> dict[str, Any]:
    request.state.audit_basis = "user.personal"
    request.state.audit_target = "user.self.description"
    me = await settings_access(request).require_personal(ctx)
    request.state.audit_basis = "user.EditDescription"
    result = await save_bio(
        shell_service(request).om,
        ctx,
        me["id"],
        body.originalDescription,
        body.description,
        verified=BIO_WRITE_VERIFIED,
    )
    status = result["outcome"]["status"]
    request.state.audit_outcome = status
    if status != "completed":
        response.status_code = 202
    return result


@router.get("/permissions", operation_id="getSettingsPermissions")
async def permissions(request: Request, ctx: Actor) -> dict[str, Any]:
    svc = settings_access(request)
    request.state.audit_basis = "user.personal"
    request.state.audit_target = "user.self.permissions"
    me = await svc.require_personal(ctx)
    try:
        user = await _read_projection(svc.om, ctx, me["id"], "teams,roles,inheritedRoles")
        membership: dict[str, Any] = {
            "status": "ready",
            "teams": refs(user, "teams", "team"),
            "directRoles": refs(user, "roles", "role"),
            "inheritedRoles": refs(user, "inheritedRoles", "role"),
        }
    except (ContextureError, ValueError) as exc:
        membership = _failure(exc)
    try:
        raw = await svc.om.request(ctx, "GET", "/permissions/debug/me", persona=False)
        digest = permission_digest(raw, me["id"])
    except (ContextureError, ValueError) as exc:
        digest = _failure(exc)
    if membership["status"] != "ready" or digest["status"] != "ready":
        request.state.audit_outcome = "partial"
    return {"membership": membership, "digest": digest}

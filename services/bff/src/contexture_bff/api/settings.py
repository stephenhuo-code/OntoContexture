"""045 个人空间仅面向有会话的浏览器。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from contexture_bff.api.deps import SettingsRoute, require_settings_context, settings_access
from contexture_bff.app.settings_access import Visibility
from contexture_core.auth import RequestContext

router = APIRouter(prefix="/bff/v1/settings", route_class=SettingsRoute)
Actor = Annotated[RequestContext, Depends(require_settings_context)]


@router.get("/access", operation_id="getSettingsAccess")
async def get_access(request: Request, response: Response, ctx: Actor) -> dict[str, Visibility]:
    response.headers["Cache-Control"] = "no-store"
    result = await settings_access(request).resolve_access(ctx)
    if "unknown" in result.values():
        request.state.audit_outcome = "partial"
    return result

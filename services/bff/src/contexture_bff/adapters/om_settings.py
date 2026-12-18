"""个人空间只读授权依据，统一使用本人委托和固定资源路径。"""

from typing import Any, Protocol
from uuid import UUID

from contexture_bff.adapters.om_client import DomainRule
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError


class SettingsReader(Protocol):
    async def request(
        self,
        ctx: RequestContext,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        persona: bool = True,
        domain_rule: DomainRule = "auto",
    ) -> Any: ...


async def read_self(om: SettingsReader, ctx: RequestContext, fields: str = "") -> dict[str, Any]:
    body = await om.request(
        ctx,
        "GET",
        "/users/loggedInUser",
        params={"fields": fields} if fields else None,
        persona=False,
        domain_rule="none",
    )
    if not isinstance(body, dict) or not isinstance(body.get("id"), str):
        raise ContextureError("settings.identity_unknown", "无法核实本人资料", status_code=503)
    try:
        uuid = UUID(body["id"])
    except ValueError as exc:
        raise ContextureError(
            "settings.identity_unknown", "无法核实本人身份", status_code=503
        ) from exc
    if (
        not ctx.username
        or body.get("name") != ctx.username
        or body.get("deleted") is True
        or body.get("isBot") is True
    ):
        raise ContextureError("authz.denied", "无法核实本人身份", status_code=403)
    return {**body, "id": str(uuid)}


async def permitted(
    om: SettingsReader,
    ctx: RequestContext,
    resource: str,
    operations: set[str],
    entity_id: str | None = None,
) -> bool | None:
    path = f"/permissions/{resource}"
    if entity_id is not None:
        path += f"/{UUID(entity_id)}"
    try:
        result = await om.request(ctx, "GET", path, persona=False)
    except ContextureError as exc:
        return False if exc.status_code == 403 else None
    if not isinstance(result, dict) or result.get("resource") != resource:
        return None
    rows = result.get("permissions")
    if not isinstance(rows, list):
        return None
    values = []
    for op in operations:
        matches = [
            r.get("access") for r in rows if isinstance(r, dict) and r.get("operation") == op
        ]
        values.append(matches[0] if len(matches) == 1 else None)
    if "allow" in values:
        return True
    return False if all(v in ("deny", "notAllow") for v in values) else None

"""成员分权。依赖调用方注入已委托给当前身份的公共 OM 读取函数。"""

from collections.abc import Awaitable, Callable, Mapping
from typing import Any, Literal

from contexture_bff.app.access_checks import check_pair
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

Visibility = Literal["visible", "denied", "unknown"]
GetPermission = Callable[[RequestContext, str], Awaitable[object]]


def permission(data: Any, resource: str, *, full: bool = False) -> Visibility:
    if (
        not isinstance(data, dict)
        or data.get("resource") != resource
        or not isinstance(data.get("permissions"), list)
    ):
        return "unknown"
    allowed = {"ViewAll"} if full else {"ViewBasic", "ViewAll"}
    seen: set[str] = set()
    grant = False
    for row in data["permissions"]:
        if not isinstance(row, dict):
            return "unknown"
        op = row.get("operation")
        if (
            not isinstance(op, str)
            or op in seen
            or row.get("access")
            not in ("allow", "deny", "conditionalDeny", "conditionalAllow", "notAllow")
        ):
            return "unknown"
        seen.add(op)
        if op in allowed and row["access"] == "allow":
            grant = True
    if not seen.intersection({"ViewAll", "ViewBasic"}):
        return "unknown"
    return "visible" if grant else "denied"


async def resolve_member_access(
    ctx: RequestContext, get: GetPermission, *, om_admin: bool = False
) -> dict[str, Visibility]:
    """045 以本人 OM 的已验证 isAdmin 及读取函数绑定，入口、请求共用。"""
    if om_admin is True:
        return {"memberUsers": "visible", "memberTeams": "visible"}

    async def check(resource: str) -> Visibility:
        try:
            return permission(await get(ctx, f"/permissions/{resource}"), resource)
        except ContextureError as exc:
            return "denied" if exc.status_code == 403 else "unknown"
        except TimeoutError:
            return "unknown"

    users, teams = await check_pair(check("user"), check("team"))
    return {"memberUsers": users, "memberTeams": teams}


def audit_scope(
    ctx: RequestContext,
    operation: str,
    targets: Mapping[str, Any],
    basis: str,
    status: int,
    count: int | None,
) -> dict[str, Any]:
    """供公共审计适配器关联的最小字段，不携带原始查询与身份凭据。"""
    return dict(
        tenant_id=ctx.tenant_id,
        user_id=ctx.user_id,
        agent_id=ctx.agent_id,
        token_id=ctx.token_id,
        token_source="session",  # noqa: S106 - token provenance only
        trace_id=ctx.trace_id,
        action="authz_deny" if status in (401, 403) else "read",
        operation=operation,
        basis=basis,
        status=status,
        count=count,
        targets={k: str(targets[k]) for k in ("userId", "teamId", "assetId") if k in targets},
    )


def member_visibility(
    get: GetPermission,
) -> Callable[[RequestContext, bool], Awaitable[tuple[bool | None, bool | None]]]:
    """仅接收当前请求本人准入后验证的 OM 管理员标记。"""

    async def lookup(ctx: RequestContext, om_admin: bool) -> tuple[bool | None, bool | None]:
        access = await resolve_member_access(ctx, get, om_admin=om_admin)
        flags: dict[Visibility, bool | None] = {"visible": True, "denied": False, "unknown": None}
        return flags[access["memberUsers"]], flags[access["memberTeams"]]

    return lookup

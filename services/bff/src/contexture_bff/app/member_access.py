"""成员分权。依赖调用方注入已委托给当前身份的公共 OM 读取函数。"""

from collections.abc import Awaitable, Callable, Mapping
from typing import Any, Literal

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
    result: dict[str, Visibility] = {}
    for key, resource in (("memberUsers", "user"), ("memberTeams", "team")):
        if om_admin is True:
            result[key] = "visible"
            continue
        try:
            result[key] = permission(await get(ctx, f"/permissions/{resource}"), resource)
        except ContextureError as exc:
            result[key] = "denied" if exc.status_code == 403 else "unknown"
        except TimeoutError:
            result[key] = "unknown"
    return result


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
    read_self: Callable[[RequestContext], Awaitable[Mapping[str, Any]]], get: GetPermission
) -> Callable[[RequestContext], Awaitable[tuple[bool | None, bool | None]]]:
    """045 SettingsAccessService.member_visibility，使用已校验的本人读取。"""

    async def lookup(ctx: RequestContext) -> tuple[bool | None, bool | None]:
        user = await read_self(ctx)
        access = await resolve_member_access(ctx, get, om_admin=user.get("isAdmin") is True)
        flags: dict[Visibility, bool | None] = {"visible": True, "denied": False, "unknown": None}
        return flags[access["memberUsers"]], flags[access["memberTeams"]]

    return lookup

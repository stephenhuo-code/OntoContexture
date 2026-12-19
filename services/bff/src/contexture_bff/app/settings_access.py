"""045 入口可见性与独立的本人门禁。不得用入口结果替代对象操作授权。"""

from collections.abc import Awaitable, Callable
from typing import Any, Literal

from contexture_bff.adapters.om_settings import SettingsReader, permitted, read_self
from contexture_bff.app.access_checks import check_pair
from contexture_bff.audit import audit_operation
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

MemberVisibility = Callable[[RequestContext, bool], Awaitable[tuple[bool | None, bool | None]]]
Visibility = Literal["visible", "denied", "unknown"]


def _visibility(value: bool | None) -> Visibility:
    return "visible" if value is True else "denied" if value is False else "unknown"


class SettingsAccessService:
    def __init__(
        self, om: SettingsReader, *, member_visibility: MemberVisibility | None = None
    ) -> None:
        self.om = om
        self.member_visibility = member_visibility

    async def require_personal(self, ctx: RequestContext) -> dict[str, Any]:
        basis = "web.admission"
        outcome = "failed"
        try:
            if not ctx.user_id or not {"admin", "ai-engineer"}.intersection(ctx.roles):
                raise ContextureError("authz.denied", "没有个人空间权限", status_code=403)
            basis = "user.self"
            user = await read_self(self.om, ctx)
            if user.get("isAdmin") is True:
                basis = "user.isAdmin"
            else:
                basis = "user.ViewAll"
                access = await permitted(self.om, ctx, "user", {"ViewAll"}, user["id"])
                if access is None:
                    raise ContextureError(
                        "settings.access_unknown", "暂时无法核实权限", status_code=503
                    )
                if not access:
                    raise ContextureError("authz.denied", "没有个人空间权限", status_code=403)
            outcome = "completed"
            return user
        except ContextureError as exc:
            if exc.status_code == 403:
                outcome = "denied"
                raise ContextureError("authz.denied", "没有个人空间权限", status_code=403) from exc
            raise ContextureError(
                "settings.access_unknown", "暂时无法核实权限", status_code=503
            ) from exc
        finally:
            audit_operation(
                ctx,
                caller="settings",
                token_source="session",  # noqa: S106 - 令牌来源类别
                basis=basis,
                target="user.self",
                action="read",
                outcome=outcome,
            )

    async def resolve_access(self, ctx: RequestContext) -> dict[str, Visibility]:
        navigation = _visibility("admin" in ctx.roles)
        try:
            user = await self.require_personal(ctx)
        except ContextureError as exc:
            status = _visibility(False if exc.status_code == 403 else None)
            result: dict[str, Visibility] = dict.fromkeys(
                (
                    "personal",
                    "personas",
                    "members",
                    "memberUsers",
                    "memberTeams",
                    "properties",
                    "assets",
                ),
                status,
            )
            result["navigation"] = navigation
            return result

        async def member_checks() -> tuple[bool | None, bool | None]:
            if self.member_visibility is None:
                return None, None
            try:
                return await self.member_visibility(ctx, user.get("isAdmin") is True)
            except (ContextureError, TimeoutError):
                return None, None

        async def type_check() -> bool | None:
            try:
                return await permitted(self.om, ctx, "type", {"ViewBasic", "ViewAll"})
            except TimeoutError:
                return None

        (users, teams), props = await check_pair(member_checks(), type_check())
        members = (
            True
            if users is True or teams is True
            else False
            if users is False and teams is False
            else None
        )
        return {
            "personal": "visible",
            "navigation": navigation,
            "personas": _visibility(user.get("isAdmin")),
            "members": _visibility(members),
            "memberUsers": _visibility(users),
            "memberTeams": _visibility(teams),
            "properties": _visibility(props),
            "assets": "visible",
        }

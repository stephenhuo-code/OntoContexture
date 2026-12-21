from typing import Any

import pytest
from bff_fakes import user_context

from contexture_bff.app.settings_access import SettingsAccessService
from contexture_core.errors import ContextureError


class Stub:
    def __init__(self, allowed: bool, admin: bool = False) -> None:
        self.allowed = allowed
        self.admin = admin
        self.name = "user1"

    async def request(self, ctx: Any, method: str, path: str, **kwargs: Any) -> Any:
        if path == "/users/loggedInUser":
            return {
                "id": "ac1ecffc-982b-42b4-bdb1-86de1cd887d8",
                "name": self.name,
                "isAdmin": self.admin,
            }
        return {
            "resource": path.split("/")[2],
            "permissions": [
                {"operation": "ViewAll", "access": "allow" if self.allowed else "deny"}
            ],
        }


async def test_web_admin_isolated() -> None:
    ctx = user_context(roles=("admin",))
    svc = SettingsAccessService(Stub(False))
    result = await svc.resolve_access(ctx)
    assert result["navigation"] == "visible"
    assert set(v for k, v in result.items() if k != "navigation") == {"denied"}
    with pytest.raises(ContextureError) as exc:
        await svc.require_personal(ctx)
    assert exc.value.status_code == 403


async def test_om_admin_and_unknown() -> None:
    ctx = user_context()
    om = Stub(False, True)
    svc = SettingsAccessService(om)
    access = await svc.resolve_access(ctx)
    assert access["personas"] == "visible" and access["navigation"] == "denied"
    assert access["members"] == "unknown"
    om.name = "other"
    with pytest.raises(ContextureError):
        await svc.require_personal(ctx)


async def test_members_are_independent() -> None:
    async def lookup(ctx: Any, om_admin: bool) -> tuple[bool, None]:
        assert not om_admin
        return True, None

    svc = SettingsAccessService(Stub(True), member_visibility=lookup)
    result = await svc.resolve_access(user_context())
    assert result["members"] == result["memberUsers"] == "visible"
    assert result["memberTeams"] == "unknown" and result["personas"] == "denied"

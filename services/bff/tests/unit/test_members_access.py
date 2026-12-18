from unittest.mock import AsyncMock

import pytest
from bff_fakes import user_context

from contexture_core.errors import UpstreamUnavailable


@pytest.mark.parametrize("admin", [False, True])
async def test_separate_permissions(admin: bool) -> None:
    from contexture_bff.app.member_access import resolve_member_access

    ctx = user_context(roles=("admin",))
    get = AsyncMock(
        side_effect=[
            {"resource": "user", "permissions": [{"operation": "ViewBasic", "access": "allow"}]},
            {
                "resource": "team",
                "permissions": [{"operation": "ViewAll", "access": "conditionalAllow"}],
            },
        ]
    )
    result = await resolve_member_access(ctx, get, om_admin=admin)
    assert result == {"memberUsers": "visible", "memberTeams": "visible" if admin else "denied"}
    assert get.await_count == (0 if admin else 2)


async def test_unknown_does_not_grant() -> None:
    from contexture_bff.app.member_access import resolve_member_access

    get = AsyncMock(side_effect=[UpstreamUnavailable(), {"resource": "user", "permissions": []}])
    assert set((await resolve_member_access(user_context(), get)).values()) == {"unknown"}

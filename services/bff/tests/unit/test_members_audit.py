from bff_fakes import user_context


def test_safe_target() -> None:
    from contexture_bff.app.member_access import audit_scope

    ctx = user_context()
    value = audit_scope(
        ctx,
        "listMemberUsers",
        {"q": "private", "after": "secret", "path": "hidden"},
        "personal+user",
        403,
        0,
    )
    assert value["action"] == "authz_deny" and value["user_id"] == ctx.user_id
    assert value["agent_id"] == ctx.agent_id and value["token_id"] == ctx.token_id
    assert value["basis"] == "personal+user" and value["status"] == 403
    assert not any(s in str(value) for s in ("private", "secret", "hidden", ctx.token))


async def test_scope_forwards_only_verified_count_to_public_audit() -> None:
    from typing import Any
    from unittest.mock import AsyncMock

    from contexture_bff.api.members import build_runtime
    from contexture_bff.app.member_access import audit_scope

    ctx = user_context()
    recorded: list[dict[str, Any]] = []

    def record(actor: Any, *, row_count: int | None = None, **event: Any) -> None:
        assert actor is ctx
        recorded.append(dict(event, row_count=row_count))

    runtime = build_runtime(
        personal=AsyncMock(), get=AsyncMock(), audit_operation=record, timeout=None
    )
    for status, unknown, count, expected in (
        (200, False, 2, 2),
        (200, False, 0, 0),
        (200, True, 0, None),
        (403, False, 0, None),
        (504, False, 0, None),
    ):
        event = audit_scope(
            ctx, "listMemberTeamAssets", {"q": "private"}, "personal+memberTeams", status, count
        )
        event["unverified"] = unknown
        await runtime.audit(ctx, event)
        assert recorded[-1]["row_count"] == expected
        assert "private" not in str(recorded[-1])
        assert recorded[-1]["action"] == "read"

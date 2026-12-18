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

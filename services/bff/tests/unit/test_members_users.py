from typing import Any
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from bff_fakes import user_context

from contexture_bff.app.members import Access
from contexture_core.errors import ContextureError

U = str(UUID(int=1))
V = str(UUID(int=2))
G = str(UUID(int=3))
P = str(UUID(int=4))
ACCESS: Access = {"memberUsers": "visible", "memberTeams": "visible"}
ALICE = {
    "id": U,
    "name": "ALICE",
    "displayName": "甲",
    "teams": [],
    "isBot": False,
    "deleted": False,
}
BOB = dict(ALICE, id=V, name="bob")
GROUP = {"id": G, "type": "team", "name": "组"}
PERSONA = {"id": P, "type": "persona", "name": "fixed", "displayName": "同名"}


def grant(resource: str, full: bool = True) -> dict[str, Any]:
    return {
        "resource": resource,
        "permissions": [{"operation": "ViewAll" if full else "ViewBasic", "access": "allow"}],
    }


@pytest.mark.parametrize(
    ("q", "name"), [("甲", "ALICE"), (" BoB ", "bob"), (" * ", None), ("  ", "ALICE")]
)
async def test_all_visible_pages(q: str, name: str | None) -> None:
    from contexture_bff.app.members import MemberReader

    async def get(ctx: Any, path: str, params: dict[str, Any]) -> Any:
        if path.startswith("/permissions/user/"):
            return grant("user")
        assert path == "/users" and params["isBot"] == "false" and "domain" not in params
        return {
            None: {
                "data": [dict(ALICE, isBot=True), dict(BOB, deleted=True)],
                "paging": {"after": "mid"},
            },
            "mid": {"data": [], "paging": {"after": "last"}},
            "last": {"data": [ALICE, ALICE, BOB], "paging": {}},
        }[params.get("after")]

    read = MemberReader(get)
    ctx = user_context()
    inp: dict[str, Any] = {"q": q, "limit": 1}
    result = await read(ctx, "listMemberUsers", inp, ACCESS)
    assert [r["user"]["name"] for r in result["items"]] == ([name] if name else [])
    if q.strip() in ("甲", ""):
        second = await read(ctx, "listMemberUsers", dict(inp, after=result["next"]), ACCESS)
        assert [r["user"]["id"] for r in second["items"]] == [V]
        assert "next" not in second


async def test_stalled_and_unknown_are_not_empty() -> None:
    from contexture_bff.app.members import MemberReader

    for body in ({"data": [], "paging": {"after": "same"}}, {"data": []}, {"paging": {}}):
        with pytest.raises(ContextureError):
            await MemberReader(AsyncMock(return_value=body))(
                user_context(), "listMemberUsers", {}, ACCESS
            )


@pytest.mark.parametrize("full", [True, False])
async def test_detail_blocks(full: bool) -> None:
    from contexture_bff.app.members import MemberReader

    async def get(ctx: Any, path: str, params: dict[str, Any]) -> Any:
        if path.startswith("/permissions/"):
            return grant(path.split("/")[2], full)
        if path == "/teams/" + G:
            return {**GROUP, "teamType": "Group", "defaultPersona": PERSONA}
        assert path == "/users/" + U
        fields = params.get("fields")
        if fields == "roles":
            raise ContextureError("upstream.unavailable", "failure", status_code=502)
        if fields == "personas":
            assert full
        return {
            **ALICE,
            "teams": [GROUP],
            "email": "private",
            "personas": [PERSONA],
            "inheritedPersonas": [PERSONA],
        }

    labels = AsyncMock(return_value={P: {**PERSONA, "nameCollision": True}})
    data = await MemberReader(get, labels=labels)(
        user_context(), "getMemberUser", {"userId": UUID(U)}, ACCESS
    )
    assert "private" not in str(data)
    assert data["roles"] == {"state": "unavailable"}
    assert data["teams"]["value"] == [GROUP]
    if full:
        value = data["personas"]["value"]
        assert value["direct"] == [dict(PERSONA, disambiguate=True)]
        assert value["inherited"] == [{"persona": value["direct"][0], "sources": [GROUP]}]
    else:
        assert data["personas"] == {"state": "denied"}
        labels.assert_not_awaited()


async def test_reject_unverified_bot_flag() -> None:
    from contexture_bff.app.members import MemberReader

    get = AsyncMock(return_value={"data": [{"id": U, "name": "unverified"}], "paging": {}})
    with pytest.raises(ContextureError):
        await MemberReader(get)(user_context(), "listMemberUsers", {}, ACCESS)


async def test_no_old_record_after_deleted_relationship() -> None:
    from contexture_bff.app.members import MemberReader

    async def get(ctx: Any, path: str, params: dict[str, Any]) -> Any:
        if path.startswith("/permissions/user/"):
            return grant("user")
        if params.get("fields"):
            raise ContextureError("upstream.not_found", "deleted", status_code=404)
        return ALICE

    with pytest.raises(ContextureError) as exc:
        await MemberReader(get)(user_context(), "getMemberUser", {"userId": UUID(U)}, ACCESS)
    assert exc.value.status_code == 404


async def test_approved_directory_uses_actor_get_and_complete_labels() -> None:
    from unittest.mock import Mock

    from contexture_bff.api.members import bind_runtime

    actor = user_context()
    om = Mock()

    async def request(ctx: Any, method: str, path: str, *, params: dict[str, Any]) -> Any:
        assert ctx is actor and method == "GET" and "domain" not in params
        if path.startswith("/permissions/"):
            return grant(path.split("/")[2])
        assert path == "/users/" + U
        return dict(ALICE, roles=[], inheritedRoles=[], personas=[PERSONA], inheritedPersonas=[])

    om.request = AsyncMock(side_effect=request)
    labels = [PERSONA, dict(PERSONA, id=V, name="other")]
    directory = AsyncMock(return_value=labels)
    collisions = Mock(return_value={P, V})
    rt = bind_runtime(
        om,
        personal=AsyncMock(),
        audit_operation=Mock(),
        timeout=1,
        directory=directory,
        collisions=collisions,
    )
    data: Any = await rt.read(actor, "getMemberUser", {"userId": U}, ACCESS)
    assert data["personas"]["value"]["direct"] == [dict(PERSONA, disambiguate=True)]
    directory.assert_awaited_once_with(om, actor)
    collisions.assert_called_once_with(labels)


async def test_binding_keeps_unverified_mixed_search_closed() -> None:
    from unittest.mock import Mock

    from contexture_bff.api.members import bind_runtime

    om = Mock()
    om.request = AsyncMock(
        side_effect=[{"data": [dict(GROUP, teamType="Group")], "paging": {}}, grant("team")]
    )
    rt = bind_runtime(om, personal=AsyncMock(), audit_operation=Mock(), timeout=1)
    with pytest.raises(ContextureError) as e:
        await rt.read(user_context(), "listMemberTeamAssets", {"teamId": G, "path": [G]}, ACCESS)
    assert e.value.code == "members.not_configured"
    assert om.request.await_count == 2


@pytest.mark.parametrize(
    "direct,groups", [(False, 0), (True, 0), (False, 1), (True, 1), (False, 2)]
)
async def test_assignment_matrix_and_invisible_sources(direct: bool, groups: int) -> None:
    from contexture_bff.app.members import MemberReader

    all_groups = [dict(GROUP, id=str(UUID(int=100 + i)), name=f"team-{i}") for i in range(groups)]

    async def get(ctx: Any, path: str, params: dict[str, Any]) -> Any:
        if path.startswith("/permissions/"):
            return grant(path.split("/")[2])
        if path.startswith("/teams/"):
            entry = next(t for t in all_groups if path.endswith(t["id"]))
            return {**entry, "teamType": "Group", "defaultPersona": PERSONA}
        assert path == "/users/" + U
        return dict(
            ALICE,
            teams=all_groups,
            roles=[],
            inheritedRoles=[],
            personas=[PERSONA] if direct else [],
            inheritedPersonas=[PERSONA] if groups else [],
            defaultPersona=PERSONA,
        )

    label = AsyncMock(return_value={P: dict(PERSONA, nameCollision=False)})
    read = MemberReader(get, labels=label)
    for allowed in (True, False):
        data = await read(
            user_context(),
            "getMemberUser",
            {"userId": U},
            {"memberUsers": "visible", "memberTeams": "visible" if allowed else "denied"},
        )
        value = data["personas"]["value"]
        assert len(value["direct"]) == int(direct)
        assert len(value["inherited"]) == int(bool(groups))
        if groups:
            assert value["inherited"][0]["sources"] == (all_groups if allowed else [])
        if not allowed:
            assert "team-" not in str(data)
    if not groups and not direct:
        label.assert_not_awaited()


async def test_unicode_and_literal_candidates_from_multiple_origins() -> None:
    from contexture_bff.app.members import MemberReader

    async def get(ctx: Any, path: str, params: dict[str, Any]) -> Any:
        if path.startswith("/permissions/"):
            return grant("user")
        return {
            "data": [
                dict(ALICE, name="Straße*", provider="external"),
                dict(BOB, name="strasse?", provider="044"),
            ],
            "paging": {},
        }

    read = MemberReader(get)
    for q, ids in [("STRASSE", [U, V]), (" * ", [U]), ("?", [V])]:
        result = await read(user_context(), "listMemberUsers", {"q": q}, ACCESS)
        assert [row["user"]["id"] for row in result["items"]] == ids
        assert "provider" not in str(result)


@pytest.mark.parametrize("path", ["/users", "/teams"])
@pytest.mark.parametrize("total", [True, -1, 2, 0, None])
async def test_directory_rejects_contradictory_totals(path: str, total: object) -> None:
    from contexture_bff.adapters.om_members import Directory

    get = AsyncMock(return_value={"data": [ALICE], "paging": {"total": total}})
    with pytest.raises(ContextureError) as failure:
        _ = [row async for row in Directory(user_context(), get).scan(path)]
    assert failure.value.status_code == 502


async def test_candidate_replay_counts_distinct_records_before_visibility() -> None:
    from contexture_bff.app.members import MemberReader

    async def get(ctx: Any, path: str, params: dict[str, Any]) -> Any:
        if path.startswith("/permissions/user/"):
            return grant("user")
        return {
            None: {"data": [ALICE], "paging": {"total": 2, "after": "mid"}},
            "mid": {"data": [], "paging": {"after": "end"}},
            "end": {"data": [ALICE, BOB], "paging": {"total": 2}},
        }[params.get("after")]

    result = await MemberReader(get)(user_context(), "listMemberUsers", {"q": "bob"}, ACCESS)
    assert [item["user"]["id"] for item in result["items"]] == [V]

"""本人关系始终来自当前委托下的读取。用例不建立网络连接。"""

from typing import Any, cast
from unittest.mock import AsyncMock

import pytest
from bff_fakes import user_context
from my_data_samples import GROUP, ME, OTHER, TABLE, hit, response

from contexture_bff.adapters import om_my_data as om
from contexture_bff.adapters.om_client import OmClient, OmScope, current_om_scope
from contexture_core.errors import ContextureError


async def test_current_person_and_group_proof() -> None:
    ctx = user_context()
    lookup = AsyncMock()
    lookup.request.return_value = {
        "id": ME,
        "teams": [
            {"id": GROUP, "type": "team", "name": "Organization"},
            {"id": OTHER, "type": "team", "name": "other"},
        ],
        "follows": [{"id": TABLE, "type": "table"}, {"id": ME, "type": "database"}],
    }
    token = current_om_scope.set(OmScope(domain_fqn="parent"))
    try:
        scope = await om.read_scope(
            cast(OmClient, lookup),
            ctx,
            user=ME,
            team_types={GROUP: "Group", OTHER: "Organization"},
            complete_follows=True,
        )
        assert scope == om.Scope(ME, (GROUP,), frozenset({TABLE}), "parent")
        lookup.request.assert_awaited_once_with(
            ctx,
            "GET",
            "/users/loggedInUser",
            params={"fields": "teams,follows"},
            persona=False,
            domain_rule="none",
        )
        lookup.request.return_value = {"id": ME, "teams": [], "follows": []}
        second = await om.read_scope(
            cast(OmClient, lookup), ctx, user=ME, team_types={}, complete_follows=True
        )
        assert second.teams == () and second.followed_tables == frozenset()
        assert lookup.request.await_count == 2
    finally:
        current_om_scope.reset(token)


@pytest.mark.parametrize(
    "raw",
    [
        {"id": ME},
        {
            "id": ME,
            "teams": [{"id": OTHER, "type": "team"}],
            "follows": [{"id": "bad", "type": "table"}],
        },
        {"id": ME, "teams": [{"id": OTHER, "type": "user"}], "follows": [{}]},
    ],
)
async def test_missing_is_unknown(raw: dict[str, Any]) -> None:
    lookup = AsyncMock()
    lookup.request.return_value = raw
    token = current_om_scope.set(OmScope())
    try:
        scope = await om.read_scope(
            cast(OmClient, lookup), user_context(), user=ME, team_types={}, complete_follows=True
        )
        assert scope.teams is None and scope.followed_tables is None
    finally:
        current_om_scope.reset(token)


async def test_unverified_empty_and_wrong_identity() -> None:
    lookup = AsyncMock()
    lookup.request.return_value = {"id": ME, "teams": [], "follows": []}
    token = current_om_scope.set(OmScope())
    try:
        reader = cast(OmClient, lookup)
        scope = await om.read_scope(
            reader, user_context(), user=ME, team_types=None, complete_follows=False
        )
        assert scope.teams is None and scope.followed_tables is None
        with pytest.raises(ContextureError):
            await om.read_scope(
                reader, user_context(), user=OTHER, team_types={}, complete_follows=True
            )
    finally:
        current_om_scope.reset(token)


@pytest.mark.parametrize(
    "buckets",
    [
        [{"key": "table", "doc_count": 1}, {"key": "table", "doc_count": 1}],
        [{"key": "tableColumn", "doc_count": 1}],
        [{"key": "database", "doc_count": 2}],
        [{"key": "topic", "doc_count": -1}],
    ],
)
def test_bad_aggregate_cannot_certify_total(buckets: list[dict[str, Any]]) -> None:
    data = response(total=1) | {"aggregations": {"entityType": {"buckets": buckets}}}
    assert om.exact_stats(data, {"table": response(total=1)}) == {
        "total": None,
        "table": 1,
        "database": None,
    }


def test_incomplete_followers_do_not_prove_absence() -> None:
    s = om.Scope(ME, (), frozenset(), None)
    bad = hit(1, "dashboard", followers=["broken"])
    assert om.page_result(response(bad), s)["items"][0]["follow"] == "unknown"
    assert om.direct_follow({"id": TABLE, "followers": [{"id": "broken"}]}, s) is None
    assert om.index_follow(response(hit(1, followers=["broken"])), TABLE, s) is None


def test_wrong_number_of_empty_pages_is_not_normal_end() -> None:
    s = om.Scope(ME, (), frozenset(), None)
    assert om.page_result(response(total=3), s)["stopReason"] == "incomplete"


async def test_om_projection_uses_delegated_identity_and_never_writes() -> None:
    from contexture_bff.adapters.om_my_data import OmReads
    from contexture_bff.app.my_data import MyData, Search

    ctx = user_context()
    lookup = AsyncMock()
    lookup.request.side_effect = [{"id": ME, "teams": [], "follows": []}, response(hit(1))]
    calls: list[str | None] = []

    async def approved(c: Any) -> str:
        calls.append(c.user_id)
        return ME

    token = current_om_scope.set(OmScope(domain_fqn="a"))
    try:
        reads = OmReads(
            cast(OmClient, lookup),
            approved,
            verified=frozenset({"table"}),
            evidence=om.Evidence(ownership=frozenset({"table"}), stable=frozenset({"table"})),
            complete_follows=True,
        )
        scope = await reads.authorize(ctx)
        result = await MyData(reads, ctx, scope).search(Search(tab="owned", page=1, type="table"))
        assert result["items"][0]["name"] == "item1"
        assert calls == [ctx.user_id]
        assert [call.args[:3] for call in lookup.request.await_args_list] == [
            (ctx, "GET", "/users/loggedInUser"),
            (ctx, "GET", "/search/query"),
        ]
        with pytest.raises(ContextureError):
            await reads.read(ctx, "/users/other", {})
        assert lookup.request.await_count == 2
    finally:
        current_om_scope.reset(token)


async def test_om_gate_before_person_and_organization_excluded() -> None:
    from contexture_bff.adapters.om_my_data import OmReads

    ctx = user_context()
    lookup = AsyncMock()

    async def denied(c: Any) -> str:
        raise ContextureError("mydata.denied", "无权", status_code=403)

    async def approved(c: Any) -> str:
        return ME

    token = current_om_scope.set(OmScope())
    try:
        reads = OmReads(cast(OmClient, lookup), denied)
        with pytest.raises(ContextureError):
            await reads.authorize(ctx)
        lookup.request.assert_not_awaited()
        lookup.request.side_effect = [
            {
                "id": ME,
                "teams": [{"type": "team", "id": GROUP}, {"type": "team", "id": OTHER}],
                "follows": [],
            },
            {"id": GROUP, "teamType": "Group"},
            {"id": OTHER, "teamType": "Organization"},
        ]
        scope = await OmReads(cast(OmClient, lookup), approved).authorize(ctx)
        assert scope.teams == (GROUP,)
        assert scope.followed_tables is None
        assert lookup.request.await_args_list[-1].args == (ctx, "GET", f"/teams/{OTHER}")
    finally:
        current_om_scope.reset(token)


@pytest.mark.parametrize("flag", [0, None, "false", 1])
async def test_ambiguous_deleted_flag_does_not_define_membership_or_follows(flag: Any) -> None:
    lookup = AsyncMock()
    lookup.request.return_value = {
        "id": ME,
        "teams": [{"type": "team", "id": GROUP, "deleted": flag}],
        "follows": [{"type": "table", "id": TABLE, "deleted": flag}],
    }
    token = current_om_scope.set(OmScope())
    try:
        scope = await om.read_scope(
            cast(OmClient, lookup),
            user_context(),
            user=ME,
            team_types={GROUP: "Group"},
            complete_follows=True,
        )
        assert scope.teams is None and scope.followed_tables is None
    finally:
        current_om_scope.reset(token)


@pytest.mark.parametrize("source", ["actor", "group", "membership", "follows"])
async def test_invalid_deletion_evidence_is_not_authoritative(source: str) -> None:
    member = {"type": "team", "id": GROUP}
    follow = {"type": "table", "id": TABLE}
    actor: dict[str, Any] = {"id": ME, "teams": [member], "follows": [follow]}
    team: dict[str, Any] = {"id": GROUP, "teamType": "Group"}
    if source == "actor":
        actor["deleted"] = 0
    if source == "group":
        team["deleted"] = None
    if source == "membership":
        actor["teams"].append({**member, "deleted": True})
    if source == "follows":
        actor["follows"].append({**follow, "deleted": True})
    lookup = AsyncMock()
    lookup.request.side_effect = [actor, team]

    async def read() -> om.Scope:
        return await om.read_scope(
            cast(OmClient, lookup),
            user_context(),
            user=ME,
            team_types=None,
            complete_follows=True,
            verify_teams=True,
        )

    token = current_om_scope.set(OmScope())
    try:
        if source == "actor":
            with pytest.raises(ContextureError):
                await read()
            assert lookup.request.await_count == 1
        else:
            scope = await read()
            if source == "follows":
                assert scope.followed_tables is None and scope.teams == (GROUP,)
            else:
                assert scope.teams is None and scope.followed_tables == frozenset({TABLE})
    finally:
        current_om_scope.reset(token)

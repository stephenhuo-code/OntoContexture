"""047 组织与团队扩展只消费本人可核实的数据。"""

from collections import Counter
from typing import Any
from uuid import UUID

import pytest
from bff_fakes import user_context

from contexture_bff.adapters.om_client import OmScope, current_om_scope
from contexture_bff.adapters.om_members import Directory, Row
from contexture_bff.app.member_enrichment import enrich_team, organization
from contexture_bff.app.member_tree import Tree
from contexture_bff.app.members import Access
from contexture_core.errors import ContextureError

ROOT, A, B, G, H, U, V, D, X = (str(UUID(int=i)) for i in range(1, 10))
ACCESS: Access = {"memberTeams": "visible", "memberUsers": "visible"}
TEAM_ONLY: Access = {"memberTeams": "visible", "memberUsers": "denied"}


def team(key: str) -> Row:
    return dict(
        id=key,
        name=key,
        type="team",
        description="描述",
        teamType="Group" if key in (G, H) else "Department",
        userCount=99,
    )


class Source:
    def __init__(self) -> None:
        self.calls: Counter[str] = Counter()
        self.hidden = {B, V}
        self.children = {"Organization": [A, B], A: [G, G], B: [G, H]}
        self.info: Row = {
            "email": "team@example.org",
            "description": "描述",
            "userCount": 99,
            "profile": {
                "subscription": {
                    "slack": {"endpoint": "private"},
                    "msTeams": {"endpoint": "private"},
                    "private": {"endpoint": "private"},
                }
            },
            "domains": [dict(id=D, type="domain", name="生产", fullyQualifiedName="a.b")],
            "owners": [dict(id=U, type="user", name="private"), team(B), team(G)],
        }
        self.users = [
            dict(id=U, isBot=False, teams=[team(G), team(H)]),
            dict(id=V, isBot=False, teams=[team(G)]),
            dict(id=D, isBot=False, teams=[team(H)]),
            dict(id=X, isBot=True, teams=[team(G)]),
        ]
        self.directory = Directory(user_context(), self.get)
        self.tree = Tree(self.directory)
        self.failure = 0

    async def get(self, ctx: Any, path: str, params: Row) -> Any:
        self.calls[path] += 1
        if path.startswith("/permissions/"):
            kind, key = path.split("/")[-2:]
            return dict(
                resource=kind,
                permissions=[
                    dict(operation="ViewAll", access="deny" if key in self.hidden else "allow")
                ],
            )
        if path == "/teams/name/Organization":
            return dict(self.info, id=ROOT, name="Organization", teamType="Organization")
        if path == "/teams":
            return dict(data=[team(k) for k in self.children[params["parentTeam"]]], paging={})
        if path.startswith("/teams/"):
            return {**team(path.split("/")[-1]), **self.info}
        if path == "/users/" + U:
            return dict(id=U, name="甲", isBot=False)
        if path == "/users":
            if self.failure:
                raise ContextureError("upstream.unavailable", "失败", status_code=self.failure)
            assert params["isBot"] == "false" and "teams" in params["fields"]
            return dict(data=self.users, paging={"total": len(self.users)})
        assert path == "/search/query" and G in params["query_filter"]
        asset = dict(
            entityType="table",
            id=X,
            name="表",
            fullyQualifiedName="d.t",
            deleted=False,
            owners=[team(G)],
            domains=[],
        )
        return dict(
            timed_out=False,
            _shards=dict(total=1, successful=1, failed=0),
            hits=dict(
                total=dict(value=1, relation="eq"), hits=[{"_source": asset, "sort": [X, "表"]}]
            ),
        )


async def test_organization_filters_hidden_paths_and_references() -> None:
    source = Source()
    result = await organization(source.directory, ACCESS)
    assert result == dict(
        name="Organization",
        description="描述",
        email="team@example.org",
        subscription="Slack, Microsoft Teams",
        domains=[dict(name="生产", fqn="a.b")],
        owners=[dict(id=U, type="user", name="甲"), dict(id=G, type="team", name=G)],
        userCount=1,
    )
    assert "private" not in str(result)


async def test_team_only_never_reads_people() -> None:
    source = Source()
    result = await organization(source.directory, TEAM_ONLY)
    assert "userCount" not in result and len(result["owners"]) == 1
    assert all("/user" not in path for path in source.calls)
    source.hidden.add(ROOT)
    assert await organization(Directory(user_context(), source.get), ACCESS) == {}


async def test_shared_visible_membership_and_separate_detail() -> None:
    s = Source()
    s.hidden.remove(B)
    tree = s.tree
    a, b = [node async for node in tree.level(())]
    assert await enrich_team(tree, a, ACCESS) == dict(description="描述", childCount=1, userCount=1)
    assert await enrich_team(tree, b, ACCESS) == dict(description="描述", childCount=2, userCount=2)
    info = await enrich_team(tree, b, ACCESS, detail=True)
    assert info["userCount"] == 2 and info["email"] == "team@example.org"
    assert not {"name", "assetCount", "childCount"} & info.keys()
    assert s.calls["/users"] == 1 and s.calls["/search/query"] == 0


@pytest.mark.parametrize("domain,expected", [(None, 1), ("restricted", 0)])
async def test_group_reuses_asset_evidence(domain: str | None, expected: int) -> None:
    s = Source()
    node = await s.tree.node(await s.tree.locate(G, (A, G)))
    token = current_om_scope.set(OmScope(domain_fqn=domain))
    try:
        for _ in range(2):
            assert await enrich_team(s.tree, node, TEAM_ONLY) == dict(
                description="描述", childCount=0, assetCount=expected
            )
        assert s.calls["/search/query"] == 1
    finally:
        current_om_scope.reset(token)


async def test_unverified_count_and_session_expiry() -> None:
    s = Source()
    s.failure = 503
    s.info["profile"] = {"subscription": {"slack": {}}}
    info = await organization(s.directory, ACCESS)
    assert "userCount" not in info and "subscription" not in info
    s.failure = 401
    with pytest.raises(ContextureError) as exc:
        await organization(s.directory, ACCESS)
    assert exc.value.status_code == 401

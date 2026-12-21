from typing import Any
from uuid import UUID

import pytest
from bff_fakes import user_context

from contexture_bff.app.members import Access, MemberReader
from contexture_core.errors import ContextureError

A, B, C, G, H, U, V = (str(UUID(int=i)) for i in range(1, 8))
ACCESS: Access = {"memberUsers": "visible", "memberTeams": "visible"}


def team(key: str) -> dict[str, Any]:
    return {
        "type": "team",
        "id": key,
        "name": key,
        "teamType": "Group" if key in (G, H) else "Department",
        "defaultRoles": [],
        "defaultPersona": None,
    }


class Graph:
    def __init__(self) -> None:
        self.hidden: set[str] = set()
        self.children = {"Organization": [A, B, A], A: [C], B: [C], C: [G, H]}
        self.groups: list[str] = []

    async def get(self, ctx: Any, path: str, params: dict[str, Any]) -> Any:
        assert "domain" not in params
        if path.startswith("/permissions/"):
            kind, key = path.split("/")[-2:]
            return {
                "resource": kind,
                "permissions": [
                    {"operation": "ViewBasic", "access": "deny" if key in self.hidden else "allow"}
                ],
            }
        if path == "/teams":
            return {
                "data": [team(i) for i in self.children.get(params["parentTeam"], [])],
                "paging": {},
            }
        if path.startswith("/teams/"):
            return team(path.split("/")[-1])
        assert path == "/users"
        grp = params["team"]
        self.groups.append(grp)
        return {
            "paging": {},
            "data": [
                {"id": i, "name": i, "displayName": "同名", "isBot": False, "teams": [team(grp)]}
                for i in ([U] if grp == G else [U, V])
            ],
        }


async def test_visible_paths() -> None:
    graph = Graph()
    read = MemberReader(graph.get)
    ctx = user_context()
    assert [n["team"]["id"] for n in (await read(ctx, "listMemberTeams", {}, ACCESS))["items"]] == [
        A,
        B,
    ]
    for parent in [A, B]:
        result = await read(ctx, "listMemberTeams", {"parentPath": [UUID(parent)]}, ACCESS)
        assert [n["path"] for n in result["items"]] == [[parent, C]]
    graph.hidden.add(A)
    assert (await read(ctx, "getMemberTeam", {"teamId": UUID(G)}, ACCESS))["node"]["path"] == [
        B,
        C,
        G,
    ]
    with pytest.raises(ContextureError) as exc:
        await read(ctx, "getMemberTeam", {"teamId": UUID(G), "path": [A, C, G]}, ACCESS)
    assert exc.value.status_code == 404
    graph.hidden.add(B)
    assert (await read(ctx, "listMemberTeams", {}, ACCESS))["items"] == []
    with pytest.raises(ContextureError) as exc:
        await read(ctx, "getMemberTeam", {"teamId": UUID(G)}, ACCESS)
    assert exc.value.status_code == 404


async def test_union_and_defaults() -> None:
    graph = Graph()
    read = MemberReader(graph.get)
    ctx = user_context()
    params = {"teamId": C, "path": [A, C], "limit": 1}
    first = await read(ctx, "listMemberTeamUsers", params, ACCESS)
    second = await read(ctx, "listMemberTeamUsers", {**params, "after": first["next"]}, ACCESS)
    assert [r["user"]["id"] for r in first["items"] + second["items"]] == [U, V]
    graph.hidden.add(U)
    assert [
        r["user"]["id"] for r in (await read(ctx, "listMemberTeamUsers", params, ACCESS))["items"]
    ] == [V]
    result = await read(ctx, "getMemberTeam", {"teamId": G, "path": [A, C, G]}, ACCESS)
    assert result["defaultPersona"] == {"state": "ready", "value": None}
    assert "defaultPersona" not in await read(
        ctx, "getMemberTeam", {"teamId": C, "path": [A, C]}, ACCESS
    )
    graph.children[C] = [A]
    with pytest.raises(ContextureError) as ex:
        await read(ctx, "listMemberTeamUsers", params, ACCESS)
    assert ex.value.status_code == 502


async def test_intermediate_empty_page_and_stale_membership() -> None:
    graph = Graph()

    async def get(ctx: Any, path: str, params: dict[str, Any]) -> Any:
        if path in ("/teams", "/users") and "after" not in params:
            return {"paging": {"after": "more"}, "data": []}
        body = await graph.get(ctx, path, params)
        if path == "/users":
            body["data"].append({"id": V, "name": "stale", "teams": [team(H)], "isBot": False})
        return body

    read = MemberReader(get)
    result = await read(
        user_context(), "listMemberTeamUsers", {"teamId": G, "path": [A, C, G]}, ACCESS
    )
    assert [row["user"]["id"] for row in result["items"]] == [U]
    assert set(result) == {"items"}
    with pytest.raises(ContextureError) as exc:
        await read(user_context(), "listMemberTeamAssets", {"teamId": C, "path": [A, C]}, ACCESS)
    assert exc.value.status_code == 422

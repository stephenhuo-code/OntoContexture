import pytest

from .test_members_access import actor, collect, ids, read

pytestmark = pytest.mark.cluster


def test_multi_parent_intersection() -> None:
    with actor("BOTH") as client:
        a, b = ids("PATH_A"), ids("PATH_B")
        assert a != b and a[-1] == b[-1]
        for path in (a, b):
            for i, key in enumerate(path):
                query = ",".join(path[:i])
                nodes = (
                    collect(client, "teams", parentPath=query) if i else collect(client, "teams")
                )
                assert [v["path"] for v in nodes if v["team"]["id"] == key] == [path[: i + 1]]
            route = "teams/" + path[-1]
            users = collect(client, route + "/users", path=",".join(path))
            values = [v["user"]["id"] for v in users]
            assert len(values) == len(set(values)) and set(values) == set(ids("USER_IDS"))
        hidden = ids("HIDDEN_PATH")
        read(client, "teams/" + hidden[-1], 404, path=",".join(hidden))


@pytest.mark.parametrize("role,visible", [("ONE_PARENT", True), ("NO_PARENT", False)])
def test_only_complete_paths_survive(role: str, visible: bool) -> None:
    a, b = ids("PATH_A"), ids("PATH_B")
    assert len(a) > 1 and len(b) > 1 and a[-1] == b[-1]
    route = "teams/" + a[-1]
    with actor(role) as client:
        roots = collect(client, "teams", size=1)
        assert a[-1] not in {v["team"]["id"] for v in roots}
        for path, ok in ((a, visible), (b, False)):
            for suffix in ("", "/users"):
                read(client, route + suffix, 200 if ok else 404, path=",".join(path))
        resolved = read(client, route, 200 if visible else 404)
        if visible:
            assert resolved["node"]["path"] == a


def test_union_beyond_invisible_page() -> None:
    with actor("BOTH") as client:
        path = ids("DEPARTMENT_PATH")
        route = "teams/" + path[-1]
        joined = ",".join(path)
        assert read(client, route, path=joined)["node"]["teamType"] == "Department"
        groups = collect(client, "teams", parentPath=joined, size=1)
        assert [g["team"]["id"] for g in groups] == ids("VISIBLE_CHILDREN")
        assert int(input("本次上游子团队分页中，携带后续游标且可见交集为空的中间页数：")) > 0
        assert len(groups) >= 2 and all(g["teamType"] == "Group" for g in groups)
        union: set[str] = set()
        repeated: set[str] = set()
        for node in groups:
            rows = collect(
                client,
                "teams/" + node["team"]["id"] + "/users",
                path=",".join(node["path"]),
                size=1,
            )
            keys = {u["user"]["id"] for u in rows}
            assert len(keys) == len(rows)
            repeated.update(union & keys)
            union.update(keys)
        assert repeated and union == set(ids("DEPARTMENT_USERS"))
        rows = collect(client, route + "/users", path=joined, size=1)
        assert {u["user"]["id"] for u in rows} == union and len(rows) == len(union)
        assert not set(ids("HIDDEN_ID")) & union
        read(client, route + "/assets", 422, path=joined)

import pytest

from .test_members_access import actor, collect, ids, read

pytestmark = pytest.mark.cluster


def test_multi_parent_intersection() -> None:
    with actor("BOTH") as client:
        a, b = ids("PATH_A"), ids("PATH_B")
        assert a != b and a[-1] == b[-1]
        for path in (a, b):
            for i, key in enumerate(path):
                query = {"parentPath": ",".join(path[:i])} if i else {}
                nodes = collect(client, "teams", **query)
                assert [v["path"] for v in nodes if v["team"]["id"] == key] == [path[: i + 1]]
            route = "teams/" + path[-1]
            users = collect(client, route + "/users", path=",".join(path))
            values = [v["user"]["id"] for v in users]
            assert len(values) == len(set(values)) and set(values) == set(ids("USER_IDS"))
        hidden = ids("HIDDEN_PATH")
        read(client, "teams/" + hidden[-1], 404, path=",".join(hidden))

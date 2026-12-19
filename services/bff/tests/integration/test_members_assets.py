import pytest

from .test_members_access import actor, collect, ids, read

pytestmark = pytest.mark.cluster


@pytest.mark.parametrize("role", ["BOTH", "TEAMS"])
def test_group_matches_independent_scope(role: str) -> None:
    with actor(role) as client:
        path = ids("PATH_A")
        route = "teams/" + path[-1] + "/assets"
        joined = ",".join(path)
        rows = collect(client, route, path=joined)
        keys = [row["id"] for row in rows]
        assert keys == sorted(set(keys)) and set(keys) == set(ids(role + "_ASSETS"))
        assert all(row["entityType"] != "tableColumn" for row in rows)
        for row in (rows[0], rows[-1]):
            detail = read(client, route + "/" + row["id"], path=joined)
            assert detail["asset"] == row
            if role == "TEAMS":
                assert "users" not in detail

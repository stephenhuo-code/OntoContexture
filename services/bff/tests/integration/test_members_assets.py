import os
from pathlib import Path
from uuid import UUID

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


def test_beyond_search_window_and_owner_recheck() -> None:
    path = ids("LARGE_PATH")
    joined = ",".join(path)
    route = "teams/" + path[-1] + "/assets"
    with actor("BOTH") as client:
        rows = collect(client, route, path=joined)
        keys = [r["id"] for r in rows]
        assert len(keys) > 10000
        manifest = Path(os.environ["CTX_E2E_047_LARGE_ASSETS_FILE"])
        expected = [str(UUID(s)) for s in manifest.read_text().splitlines()]
        assert len(set(expected)) == len(expected) and keys == sorted(expected)
        for index in (0, 9999, 10000, -1):
            detail = read(client, route + "/" + keys[index], path=joined)
            assert detail["asset"] == rows[index]
            assert detail["teams"]["state"] == "ready"
            assert path[-1] in {t["id"] for t in detail["teams"]["value"]}
        for other in ids("OUTSIDE_ASSETS"):
            assert other not in keys
            read(client, route + "/" + other, 404, path=joined)


@pytest.mark.parametrize("role", ["PARTIAL_SHARDS", "MISSING_SHARDS", "SEARCH_TIMEOUT"])
def test_incomplete_index_never_ready(role: str) -> None:
    path = ids("PATH_A")
    with actor(role) as client:
        route = "teams/" + path[-1] + "/assets"
        status, code = (
            (504, "members.timeout") if role == "SEARCH_TIMEOUT" else (502, "upstream.unavailable")
        )
        joined = ",".join(path)
        if role == "MISSING_SHARDS":
            assert read(client, route, path=joined) == {"state": "unverified"}
        else:
            assert read(client, route, status, path=joined)["code"] == code
        detail = read(client, route + "/" + ids("BOTH_ASSETS")[0], status, path=joined)
        assert detail["code"] == code


def test_authorized_empty_group() -> None:
    path = ids("EMPTY_PATH")
    with actor("BOTH") as client:
        result = read(client, "teams/" + path[-1] + "/assets", path=",".join(path))
        assert result == {"state": "ready", "items": []}

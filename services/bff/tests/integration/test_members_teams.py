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


def test_observed_replay_costs() -> None:
    import os
    import time
    from typing import Any
    from uuid import uuid4

    from members_measure import Sample, report

    with actor("BOTH") as client:
        repeats = int(os.environ["CTX_E2E_047_SAMPLES"])
        assert repeats > 0
        samples: dict[str, list[Sample]] = {}

        def measure(label: str, route: str, **params: Any) -> dict[str, Any]:
            trace = uuid4().hex
            start = time.monotonic()
            reply = client.get(
                "members/" + route,
                params=params,
                headers={"traceparent": f"00-{trace}-{uuid4().hex[:16]}-01"},
            )
            elapsed = time.monotonic() - start
            assert reply.status_code == 200 and "no-store" in reply.headers["cache-control"]
            values = input(
                f"{label} {trace} 核对本次 members.read，输入来源、有效秒数、"
                "BFF耗秒、上游调用数、同期进程峰值字节（空格分隔）："
            ).split()
            source, budget, duration, calls, peak = values
            sample = Sample(elapsed, source, float(budget), float(duration), int(calls), int(peak))
            samples.setdefault(label, []).append(sample)
            print(label, trace, sample)
            body: dict[str, Any] = reply.json()
            return body

        a, b, deep = ids("PATH_A"), ids("PATH_B"), ids("DEEP_PATH")
        assert a != b and a[-1] == b[-1] and len(deep) > len(a)
        expected = ids("DIRECTORY")
        assert len(expected) > 1
        for _ in range(repeats):
            first = measure("first", "users", limit=1)
            assert len(first["items"]) == 1
            cursor = first["next"]
            seen: set[str] = set()
            while True:
                assert cursor and cursor not in seen
                seen.add(cursor)
                page = read(client, "users", limit=1, after=cursor)
                if "next" not in page:
                    break
                cursor = page["next"]
            last = measure("last", "users", limit=1, after=cursor)
            assert last == page and len(last["items"]) == 1 and len(seen) + 1 == len(expected)
            assert measure("miss", "users", q=uuid4().hex) == {"items": []}
            for name, path in (("parent_a", a), ("parent_b", b), ("deep", deep)):
                detail = measure(name, "teams/" + path[-1], path=",".join(path))
                assert detail["node"]["path"] == path
        for name, rows in samples.items():
            assert len(rows) == repeats
            print(name, report(rows))


@pytest.mark.parametrize("disconnect", [True, False])
def test_observed_stop(disconnect: bool) -> None:
    import math
    import os
    from uuid import uuid4

    import httpx

    with actor("SLOW") as client:
        trace = uuid4().hex
        headers = {"traceparent": f"00-{trace}-{uuid4().hex[:16]}-01"}
        stop = float(os.environ["CTX_E2E_047_DISCONNECT_SECONDS"])
        assert math.isfinite(stop) and stop > 0
        if disconnect:
            with pytest.raises(httpx.ReadTimeout):
                client.get(
                    "members/users",
                    headers=headers,
                    timeout=httpx.Timeout(**{**client.timeout.as_dict(), "read": stop}),
                )
        else:
            reply = client.get("members/users", headers=headers)
            assert reply.status_code == 504 and reply.json()["code"] == "members.timeout"
            assert reply.json()["trace_id"] == trace and "items" not in reply.json()
        source, seconds, elapsed, before, after = input(
            f"{trace} 核对本次入口与上游记录，输入来源、有效秒数、"
            "停止耗秒、停止前与停止后新增调用数："
        ).split()
        budget, duration = float(seconds), float(elapsed)
        assert source in {"runtime", "ingress"}
        assert all(math.isfinite(v) and v > 0 for v in (budget, duration))
        assert stop < budget and (duration < budget) == disconnect
        assert int(before) > 0 and int(after) == 0
        print(
            trace,
            source,
            "disconnect" if disconnect else "timeout",
            budget,
            duration - budget,
            int(before),
            int(after),
        )

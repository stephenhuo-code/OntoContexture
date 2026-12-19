"""V1/V2/V4。独立预置清单按已核定顺序排列，实际行与统计均由当前会话读取。"""

from collections import Counter

import pytest
from my_data_window import actor, check_access, inventory, matches, pages, request

pytestmark = pytest.mark.cluster


@pytest.mark.parametrize("role", ["A", "B"])
@pytest.mark.parametrize(("scope", "size"), [("all", 10001), ("parent", 10000), ("child", 9999)])
def test_ordered_scope(role: str, scope: str, size: int) -> None:
    data = inventory()
    who = data["actors"][role]
    domain = None if scope == "all" else data[scope]
    rows = data["ordered"]
    owned = [r for r in rows if matches(r, who, domain, "owned")]
    assert len(owned) == size
    assert len({r["asset"]["id"] for r in owned}) == size
    personal = {r["asset"]["id"] for r in owned if ["user", who["om"]] in r["owners"]}
    teams = {
        r["asset"]["id"] for r in owned if any(["team", g] in r["owners"] for g in who["groups"])
    }
    assert personal - teams and teams - personal and personal & teams
    counts = Counter(r["asset"]["entityType"] for r in owned)
    expected = {
        "total": size - counts["tableColumn"],
        "table": counts["table"],
        "database": counts["database"],
    }
    if size > 10000:
        assert expected["total"] > 10000
    with actor(data, role, scope) as c:
        assert request(c, "stats") == expected
        for tab in ("owned", "following"):
            candidates = [r for r in rows if matches(r, who, domain, tab)]
            assert len(candidates) == size
            received = list(pages(c, {"tab": tab}, overflow=size > 10000))
            assert [i["asset"] for _, i in received] == [r["asset"] for r in candidates[:10000]]
            if tab == "following":
                assert all(i["follow"] == "following" for _, i in received)
            if size > 10000:
                last = candidates[-1]
                narrowed = list(pages(c, {"tab": tab, "keyword": last["uniqueTerm"]}))
                assert [i["asset"] for _, i in narrowed] == [last["asset"]]
            assert request(c, "stats") == expected


def test_web_admin_alone_has_no_personal_access() -> None:
    data = inventory()
    assert data["actors"]["C"]["role"] == "admin"
    with actor(data, "C") as c:
        request(c, "stats", status=403)
        for tab in ("owned", "following"):
            request(c, "search", {"tab": tab, "page": 1}, status=403)


@pytest.mark.parametrize("role", ["A", "B", "C"])
def test_window_access(role: str) -> None:
    data = inventory()
    if role == "C":
        assert data["actors"][role]["role"] == "admin"
    with actor(data, role) as c:
        check_access(c, role)

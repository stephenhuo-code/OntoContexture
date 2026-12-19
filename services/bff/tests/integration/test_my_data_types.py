"""V3。逐类核验真实索引投影、精确引用、同组与拒绝，不从被测接口生成预期。"""

from uuid import UUID

import pytest
from contract_helpers import SPEC
from my_data_window import actor, inventory, matches, pages, request, summary

pytestmark = pytest.mark.cluster
KINDS = SPEC["components"]["schemas"]["EntityType"]["enum"]
UNSUPPORTED = {"tableColumn", "tag", "apiCollection", "glossaryTerm"}


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("role", ["A", "B"])
def test_type_as_current_user(kind: str, role: str) -> None:
    data = inventory()
    assert len(KINDS) == 24 and set(data["types"]) == set(KINDS)
    sample = data["types"][kind]
    who = data["actors"][role]
    rows = sample["rows"]
    assert all(r["asset"]["entityType"] == kind for r in rows)
    if kind == "page":
        assert any(r["domains"] == [] and matches(r, who, None, "owned") for r in rows)
    if kind == "tag":
        assert any(
            matches(r, who, None, "owned") and not matches(r, who, data["parent"], "owned")
            for r in rows
        )
    owned = [r for r in rows if matches(r, who, None, "owned")]
    assert any(["user", who["om"]] in r["owners"] for r in owned)
    assert any(any(["team", group] in r["owners"] for group in who["groups"]) for r in owned)
    assert any(matches(r, who, data["parent"], "owned") for r in rows)
    assert any(not matches(r, who, None, "owned") for r in rows)
    if kind not in UNSUPPORTED:
        assert any(matches(r, who, None, "following") for r in rows)
        assert any(not matches(r, who, None, "following") for r in rows)
    for scope in ("all", "parent", "child"):
        with actor(data, role, scope) as c:
            domain = None if scope == "all" or kind == "tag" else data[scope]
            for tab in ("owned", "following"):
                query = {"tab": tab, "type": kind, "keyword": sample["term"]}
                expected = [r for r in rows if matches(r, who, domain, tab)]
                assert len(expected) <= 25
                pairs = list(pages(c, query))
                assert [i["asset"] for _, i in pairs] == [r["asset"] for r in expected]
                for (search, item), row in zip(pairs, expected, strict=True):
                    info = summary(c, search, item)
                    if kind != "table":
                        assert info["canChangeFollow"] is False and "recheckProof" not in info
                    state = "following" if who["om"] in row["followers"] else "absent"
                    if kind in UNSUPPORTED:
                        state = "unsupported"
                    assert item["follow"] == info["item"]["follow"] == state
                    assert not info["unavailable"]
                    assert {(o["type"], o["id"]) for o in info["owners"]} == {
                        tuple(o) for o in row["owners"]
                    }
                    assert {d["fullyQualifiedName"] for d in info["domains"]} == set(row["domains"])
                    assert info.get("description") == row.get("description")
                for row in rows:
                    if row not in expected:
                        request(
                            c,
                            "summary",
                            {"search": {**query, "page": 1}, "asset": row["asset"]},
                            status=409,
                        )
                if kind == "tableColumn" and tab == "owned" and scope == "all":
                    refs = [i["asset"] for _, i in pairs]
                    assert len(refs) >= 2 and len({a["parentTableId"] for a in refs}) == 1
                    assert len({a["id"].rsplit(".", 1)[-1] for a in refs}) < len(refs)
                    assert len({a["fqn"] for a in refs}) == len(refs)


@pytest.mark.parametrize("role", ["A", "B"])
@pytest.mark.parametrize("scope", ["all", "parent", "child"])
def test_same_visible_group(role: str, scope: str) -> None:
    data = inventory()
    path = [str(UUID(x)) for x in data["groupPath"]]
    who = data["actors"][role]
    assert path[-1] in who["groups"]
    domain = None if scope == "all" else data[scope]
    rows = data["groupRows"]
    expected = {
        r["asset"]["id"]
        for r in rows
        if ["team", path[-1]] in r["owners"]
        and r["asset"]["entityType"] != "tableColumn"
        and matches(r, who, domain, "owned")
    }
    assert expected and len(expected) < len(rows)
    with actor(data, role, scope) as c:
        actual: set[str] = set()
        cursors: set[str] = set()
        params = {"path": ",".join(path), "limit": "100"}
        while True:
            res = c.get(f"members/teams/{path[-1]}/assets", params=params)
            assert res.status_code == 200
            page = res.json()
            assert page["state"] == "ready"
            for item in page["items"]:
                assert item["id"] not in actual
                actual.add(item["id"])
            cursor = page.get("next")
            if not cursor:
                break
            assert cursor not in cursors
            cursors.add(cursor)
            params["after"] = cursor
        assert actual == expected
        mixed = list(pages(c, {"tab": "owned", "keyword": data["groupTerm"]}))
        assert {item["asset"]["id"] for _, item in mixed} == expected

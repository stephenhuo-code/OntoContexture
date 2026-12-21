import json
from typing import Any

import pytest
from contract_helpers import check
from my_data_samples import GROUP, ME, OTHER, TYPES, cases, hit, response, window

from contexture_core.errors import ContextureError


def test_scope_filter_and_follow_rebuild() -> None:
    from contexture_bff.adapters.om_my_data import Scope, search_params

    scope = Scope(ME, (GROUP,), frozenset({OTHER}), "a")
    p = search_params(scope, "owned", None, "x:y", 2)
    assert p["from"] == 0 and p["size"] == 50 and p["q"] == r"x\:y"
    assert len(set(p["index"].split(","))) == len(TYPES) == 24
    q = json.loads(p["query_filter"])
    assert "owners" in str(q) and ME in str(q) and GROUP in str(q)
    assert "page" in str(q) and "domains.fullyQualifiedName" in str(q)
    assert search_params(scope, "owned", "tag", "", 1)["index"] == "tag_search_index"
    assert OTHER in search_params(scope, "following", "table", "", 1)["query_filter"]
    assert (
        OTHER
        not in search_params(Scope(ME, (), frozenset(), None), "following", "table", "", 1)[
            "query_filter"
        ]
    )
    with pytest.raises(ContextureError):
        search_params(Scope(ME, None, None, None), "owned", None, "", 1)


def test_page_checks_visibility_before_projecting() -> None:
    from contexture_bff.adapters.om_my_data import Scope, page_result

    scope = Scope(ME, (GROUP,), frozenset(), "a")
    rows = cases()
    for k in ("wrong", "outside", "deleted", "tag"):
        with pytest.raises(ContextureError):
            page_result(response(rows[k]), scope)
    p = page_result(response(rows["both"], rows["column"], rows["page"]), scope)
    check(p, "MyDataPage")
    assert p["pageState"] == "end" and len(p["items"]) == 3
    assert p["items"][1]["asset"]["parentTableId"] == rows["both"]["_source"]["id"]
    assert p["items"][1]["follow"] == "unsupported"
    assert page_result(response(rows["tag"]), scope, kind="tag")["items"]
    assert page_result(response(rows["both"]), scope, tab="following")["stopReason"] == "syncing"


@pytest.mark.parametrize("n", [9999, 10000, 10001])
def test_full_prefix(n: int) -> None:
    from contexture_bff.adapters.om_my_data import Scope, page_result

    scope = Scope(ME, (), frozenset(), None)
    full = window(n)
    hits = full["hits"]["hits"]
    before = page_result(response(*hits[:9975], total=n), scope, page=399, prior=prefix(9950))
    assert before["more"] and before["prefix"] == prefix(9975)
    last = page_result(full, scope, page=400, prior=before["prefix"])
    check(last, "MyDataPage")
    assert last["overflow"] == (n > 10000) and not last["more"]
    assert len(last["items"]) == (24 if n == 9999 else 25)
    hits[-1] = hits[-2]
    assert page_result(full, scope, page=400, prior=before["prefix"])["stopReason"] == "duplicate"


def prefix(n: int) -> str:
    from hashlib import sha256
    from uuid import UUID

    keys = [str(UUID(int=i)) for i in range(1, n + 1)]
    return sha256(json.dumps(keys, separators=(",", ":")).encode()).hexdigest()


def test_drift_and_missing_evidence() -> None:
    from contexture_bff.adapters.om_my_data import Scope, page_result

    scope = Scope(ME, (), frozenset(), None)
    data = window(26)
    assert page_result(data, scope, page=2, prior="0" * 64)["stopReason"] == "drift"
    data["hits"]["hits"][-1] = hit(25)
    assert page_result(data, scope, page=2, prior=prefix(25))["stopReason"] == "duplicate"
    for bad in (
        {},
        response() | {"timed_out": True},
        response() | {"_shards": {"total": 0, "successful": 0, "failed": 0}},
    ):
        p = page_result(bad, scope)
        check(p, "MyDataPage")
        assert p["pageState"] == "interrupted" and p["overflow"] is None


def test_independent_exact_statistics() -> None:
    from contexture_bff.adapters.om_my_data import exact_stats

    data = response(total=10001)
    data["aggregations"] = {"entityType": {"buckets": [{"key": "table", "doc_count": 10001}]}}
    assert exact_stats(data, {"database": response()}) == {
        "total": 10001,
        "table": 10001,
        "database": 0,
    }
    assert exact_stats(data, {})["database"] is None
    data["timed_out"] = True
    assert exact_stats(data, {"database": response(total=2)}) == {
        "total": None,
        "table": None,
        "database": 2,
    }
    data["timed_out"] = False
    data["hits"]["total"]["relation"] = "gte"
    assert exact_stats(data, {})["total"] is None
    data["aggregations"]["entityType"]["buckets"].append({"key": "table", "doc_count": 1})
    assert exact_stats(data, {})["table"] is None


@pytest.mark.parametrize("change", ["insert", "remove", "swap", "short"])
def test_tied_prefix_rejects_shifts(change: str) -> None:
    from contexture_bff.adapters.om_my_data import Scope, page_result

    scope = Scope(ME, (), frozenset(), None)
    rows = [hit(i, totalVotes=1) for i in range(1, 28)]
    if change == "insert":
        rows.insert(0, hit(99, totalVotes=1))
    if change == "remove":
        rows.pop(0)
    if change == "swap":
        rows[0], rows[1] = rows[1], rows[0]
    if change == "short":
        rows = rows[:24]
    page = page_result(response(*rows), scope, page=2, prior=prefix(25))
    assert page["pageState"] == "interrupted" and page["stopReason"] == "drift"
    assert not page["items"] and not page["more"]


async def test_unverified_cross_index_uniqueness_blocks_window_and_aggregate() -> None:
    from bff_fakes import user_context

    from contexture_bff.adapters.om_my_data import Evidence, Scope
    from contexture_bff.app.my_data import MyData, Search

    class Isolated:
        verified = frozenset({"table"})
        evidence = Evidence(ownership=verified, counts=verified)

        async def authorize(self, ctx: Any) -> Scope:
            return Scope(ME, (), frozenset(), None)

        async def read(self, ctx: Any, path: str, params: dict[str, Any]) -> dict[str, Any]:
            assert params["index"] == "table_search_index" and params["size"] == 0
            return response(total=10000)

    gate = Isolated()
    ctx = user_context()
    reader = MyData(gate, ctx, await gate.authorize(ctx))
    # 同一个 UUID 落在表窗口和窗口外的另一个索引。单索引通过不证明混合完整。
    inside = hit(1)
    outside = hit(1, "dashboard")
    assert inside["_source"]["id"] == outside["_source"]["id"]
    with pytest.raises(ContextureError):
        await reader.search(Search(tab="owned", page=1))
    assert await reader.stats() == {"total": None, "table": 10000, "database": None}


def test_team_sample_matches_group_subset_without_extending_membership() -> None:
    from my_data_samples import EXPECTED_GROUP_IN_A, EXPECTED_OWNED_IN_A, team_fixture

    from contexture_bff.adapters.om_my_data import Scope, page_result

    fixture = team_fixture()
    current = Scope(ME, (GROUP,), frozenset(), "a")
    eligible = [fixture[k] for k in EXPECTED_OWNED_IN_A]
    actual = page_result(response(*eligible), current)
    ids = [row["asset"]["id"] for row in actual["items"]]
    assert ids == [fixture[k]["_source"]["id"] for k in EXPECTED_OWNED_IN_A]
    assert set(ids) - {fixture["mine"]["_source"]["id"]} == {
        fixture[k]["_source"]["id"] for k in EXPECTED_GROUP_IN_A
    }
    for name in ("other", "removed", "sibling", "outsideTag", "noDomainTable"):
        with pytest.raises(ContextureError):
            page_result(response(fixture[name]), current)
    assert page_result(response(fixture["outsideTag"]), current, kind="tag")["items"]


@pytest.mark.parametrize(
    "bad",
    [
        {"error": "partial"},
        {"_shards": {"failures": [{}]}},
        {"_shards": {"skipped": 4}},
        {"_shards": {"skipped": False}},
    ],
)
def test_partial_execution_never_proves_empty(bad: dict[str, Any]) -> None:
    from contexture_bff.adapters.om_my_data import Scope, exact_stats, page_result

    raw = response()
    raw["_shards"].update(bad.get("_shards", {}))
    if "error" in bad:
        raw["error"] = bad["error"]
    result = page_result(raw, Scope(ME, (), None, None))
    assert result["pageState"] == "interrupted"
    assert exact_stats(raw, {"table": raw, "database": raw}) == dict.fromkeys(
        ["total", "table", "database"]
    )


@pytest.mark.parametrize("value", [None, 0, "false"])
def test_malformed_owner_status_never_proves_ownership(value: Any) -> None:
    from contexture_bff.adapters.om_my_data import Scope, owned_by_scope

    row = hit(1, owners=[{"id": ME, "type": "user", "deleted": value}])
    assert not owned_by_scope(row["_source"], Scope(ME, (), None, None))


def test_independent_manifest() -> None:
    from my_data_samples import TABLE, type_manifest

    from contexture_bff.adapters.om_my_data import Scope, page_result

    rows, owned, following, organization = type_manifest()
    assert len(rows) == len(owned) == 24 and len(following) == 20
    assert len({row["_source"]["entityType"] for row in rows}) == 24
    scope = Scope(ME, (), frozenset({TABLE}), None)
    page = page_result(response(*rows), scope)
    assert [(x["asset"]["entityType"], x["asset"]["id"]) for x in page["items"]] == owned
    assert [x["asset"]["id"] for x in page["items"] if x["follow"] == "following"] == following
    direct = [r for r in rows if r["_source"]["id"] in following]
    assert [
        x["asset"]["id"] for x in page_result(response(*direct), scope, tab="following")["items"]
    ] == following
    with pytest.raises(ContextureError):
        page_result(response(organization), scope)


@pytest.mark.parametrize("name", ["", "  ", "D.", "D.  ", "D.sub."])
def test_incomplete_domain_evidence(name: str) -> None:
    from contexture_bff.adapters import om_my_data as md

    scope = md.Scope(ME, (), frozenset(), "D")
    row = hit(1, domains=[{"fullyQualifiedName": name}], followers=[])
    src = row["_source"]
    assert not md.in_domain(src, scope, None)
    with pytest.raises(ContextureError, match="暂时无法核实") as error:
        md.page_result(response(row), scope)
    assert error.value.code == "mydata.unverified"
    with pytest.raises(ContextureError) as error:
        md.verify_entity(src, scope, "table", src["id"])
    assert error.value.code == "mydata.unverified"
    with pytest.raises(ContextureError) as error:
        md.index_follow(response(row), src["id"], scope)
    assert error.value.code == "mydata.unverified"


@pytest.mark.parametrize(
    ("kind", "names", "expected"),
    [
        ("table", ["D"], True),
        ("table", ["D.sub.deep"], True),
        ("table", ["D2", "D.sub"], True),
        ("table", ["D2"], False),
        ("table", [], False),
        ("page", [], True),
        ("page", ["D2"], False),
        ("page", ["D."], False),
        ("page", ["  "], False),
        ("page", None, False),
        ("tag", [], False),
    ],
)
def test_domain_boundary(kind: str, names: list[str] | None, expected: bool) -> None:
    from contexture_bff.adapters import om_my_data as md

    scope = md.Scope(ME, (), frozenset(), "D")
    domains = None if names is None else [{"fullyQualifiedName": n} for n in names]
    src = hit(1, kind, domains=domains)["_source"]
    assert md.in_domain(src, scope, None) is expected
    assert md.in_domain(src, scope, kind) is (expected or kind == "tag")


@pytest.mark.parametrize("kind", TYPES)
async def test_unproven_order_never_returns_window(kind: str) -> None:
    from bff_fakes import user_context
    from my_data_samples import TrustedRead

    from contexture_bff.adapters.om_my_data import Evidence
    from contexture_bff.app.my_data import MyData, Search

    gate = TrustedRead()
    gate.row = cases()["column"] if kind == "tableColumn" else hit(1, kind)
    gate.evidence = Evidence(ownership=gate.verified)
    page = await MyData(gate, user_context(), gate.scope).search(
        Search(tab="owned", type=kind, page=1)
    )
    assert not gate.params and page["stopReason"] == "incomplete"
    assert page["overflow"] is None and not page["items"] and "prefix" not in page


async def test_mixed_scope_needs_independent_domain_evidence() -> None:
    from dataclasses import replace

    from bff_fakes import user_context
    from my_data_samples import TrustedRead

    from contexture_bff.app.my_data import MyData, Search

    gate = TrustedRead()
    gate.scope = replace(gate.scope, domain="a")
    reader = MyData(gate, user_context(), gate.scope)
    gate.row = cases()["page"]
    for tab in ("owned", "following"):
        with pytest.raises(ContextureError):
            await reader.search(Search(tab=tab, page=1))
    assert not gate.params
    assert (await reader.stats())["total"] is None
    assert all("," not in p["index"] for p in gate.params)
    gate.evidence = replace(gate.evidence, mixed_domain=True)
    assert (await reader.search(Search(tab="owned", page=1)))["items"]
    assert (await reader.stats())["total"] == 10001
    assert len(gate.params[-2]["index"].split(",")) == 23


@pytest.mark.parametrize("other", [-1, True, 2, 0])
def test_contradictory_remaining_buckets_cannot_prove_counts(other: int) -> None:
    from contexture_bff.adapters.om_my_data import exact_stats

    agg = {"buckets": [{"key": "database", "doc_count": 1}], "sum_other_doc_count": other}
    data = response(total=2) | {"aggregations": {"entityType": agg}}
    assert exact_stats(data, {"table": response(total=1)}) == {
        "table": 1,
        "database": None,
        "total": None,
    }

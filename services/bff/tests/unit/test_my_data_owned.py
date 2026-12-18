import json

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

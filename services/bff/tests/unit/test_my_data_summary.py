from typing import Any, cast

import pytest
from contract_helpers import check
from fastapi import FastAPI
from my_data_samples import BASE, GROUP, ME, TABLE, TYPES, cases, client, hit, response

from contexture_bff.adapters.om_my_data import Scope
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError


class TrustedRead:
    """测试组合点。仅返回当前请求已核实的作用域及授权投影。"""

    def __init__(self) -> None:
        self.scope = Scope(ME, (GROUP,), frozenset(), None)
        self.verified = frozenset(TYPES)
        self.row = hit(1)
        self.params: list[dict[str, Any]] = []
        self.entity: dict[str, Any] = {
            **self.row["_source"],
            "description": "<b>visible</b>",
            "owners": [
                {"type": "user", "id": ME, "email": "private"},
                {"type": "team", "id": GROUP},
            ],
            "followers": [],
        }
        self.denied = False

    async def authorize(self, ctx: RequestContext) -> Scope:
        assert ctx.user_id == "user-1-id"
        if self.denied:
            raise ContextureError("mydata.denied", "无权", status_code=403)
        return self.scope

    async def read(self, ctx: RequestContext, path: str, params: dict[str, Any]) -> dict[str, Any]:
        self.params.append(params)
        if path == "/search/query":
            if params["size"] == 0:
                return response(total=0)
            return response(self.row)
        if path == "/search/entityTypeCounts":
            return response(total=10001) | {
                "aggregations": {"entityType": {"buckets": [{"key": "table", "doc_count": 10001}]}}
            }
        if path.startswith("/tables/"):
            return self.entity
        raise AssertionError(path)


def test_bound_reads_and_revocation() -> None:
    gate = TrustedRead()
    c = client()
    cast(FastAPI, c.app).state.services.my_data = gate
    q = {"tab": "owned", "page": 1, "keyword": "  x:y  "}
    r = c.post(BASE + "/search", json=q)
    assert r.status_code == 200, r.text
    check(r.json(), "MyDataPage")
    assert gate.params[-1]["q"] == r"x\:y"
    item = r.json()["items"][0]
    selector = {"search": q, "asset": item["asset"]}
    summary = c.post(BASE + "/summary", json=selector)
    assert summary.status_code == 200
    check(summary.json(), "MyDataSummary")
    assert len(summary.json()["owners"]) == 2 and not summary.json()["canChangeFollow"]
    assert "private" not in summary.text and "<b>" not in summary.text
    assert c.get(BASE + "/stats").json() == {"total": 10001, "table": 10001, "database": 0}
    assert gate.params[-1]["q"] == "*"
    gate.entity["id"] = ME
    assert c.post(BASE + "/summary", json=selector).status_code == 409
    gate.denied = True
    assert c.get(BASE + "/stats").status_code == 403
    assert c.post(BASE + "/search", json=q).status_code == 403


def test_missing_evidence_blocks_search_and_unknown_is_not_zero() -> None:
    gate = TrustedRead()
    gate.verified = frozenset()
    c = client()
    cast(FastAPI, c.app).state.services.my_data = gate
    assert c.get(BASE + "/stats").json() == dict.fromkeys(["total", "table", "database"])
    assert c.post(BASE + "/search", json={"tab": "owned", "page": 1}).status_code == 503
    assert not gate.params


def test_exact_nested_column_and_forged_selection() -> None:
    gate = TrustedRead()
    gate.row = cases()["column"]
    fqn = gate.row["_source"]["fullyQualifiedName"]
    gate.entity["columns"] = [
        {"name": "x", "fullyQualifiedName": "other.x", "description": "wrong"},
        {
            "name": "obj",
            "children": [{"name": "x", "fullyQualifiedName": fqn, "description": "correct"}],
        },
    ]
    c = client()
    cast(FastAPI, c.app).state.services.my_data = gate
    selector = {
        "search": {"tab": "owned", "page": 1},
        "asset": {"id": fqn, "fqn": fqn, "entityType": "tableColumn", "parentTableId": TABLE},
    }
    r = c.post(BASE + "/summary", json=selector)
    assert r.status_code == 200, r.text
    assert r.json()["description"] == "correct"
    selector["asset"]["parentTableId"] = ME
    assert c.post(BASE + "/summary", json=selector).status_code == 409


def test_follow_without_ownership_and_stale_index() -> None:
    c = client()
    gate = TrustedRead()
    cast(FastAPI, c.app).state.services.my_data = gate
    path = f"{BASE}/tables/{TABLE}/follow"
    gate.row["_source"]["followers"] = [ME]
    assert c.get(path).json() == {"following": False, "indexStatus": "lagging"}
    gate.entity["owners"] = []
    assert c.get(path).status_code == 404
    gate.entity["followers"] = [{"id": ME}]
    gate.scope = Scope(ME, (), frozenset({TABLE}), None)
    assert c.get(path).json() == {"following": True, "indexStatus": "synced"}
    assert c.delete(path).status_code == 503
    assert c.put(path).status_code == 503


@pytest.mark.parametrize("kind", TYPES)
def test_declared_types(kind: str) -> None:
    from contexture_bff.adapters.om_my_data import INDEXES, NO_FOLLOW, page_result

    assert set(INDEXES) == set(TYPES)
    scope = Scope(ME, (), frozenset({TABLE}), None)
    row = cases()["column"] if kind == "tableColumn" else hit(1, kind, followers=[ME])
    page = page_result(response(row), scope, kind=kind)
    assert page["items"][0]["follow"] == ("unsupported" if kind in NO_FOLLOW else "following")

from typing import Any, cast

import pytest
from contract_helpers import check
from fastapi import FastAPI
from my_data_samples import BASE, ME, TABLE, TYPES, TrustedRead, cases, client, hit, response

from contexture_bff.adapters.om_my_data import Scope
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError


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


async def test_summary_rejects_changed_kind_and_projects_only_unique_public_refs() -> None:
    from bff_fakes import user_context

    from contexture_bff.app.my_data import MyData, Selection

    gate = TrustedRead()
    gate.entity["owners"] += [
        {"type": "user", "id": ME, "name": "duplicate"},
        {"type": "role", "id": TABLE, "name": "unrelated"},
    ]
    gate.entity["domains"] = [{"id": ME, "type": "domain", "name": "sales", "email": "private"}]
    selection = Selection.model_validate(
        {
            "asset": {"id": TABLE, "entityType": "table", "fqn": "svc.db.schema.item1"},
            "search": {"tab": "owned", "page": 1},
        }
    )
    reader = MyData(gate, user_context(), gate.scope)
    result = await reader.summary(selection)
    assert [r["type"] for r in result["owners"]] == ["user", "team"]
    assert "owners" in result["unavailable"]
    assert "private" not in str(result)
    gate.entity["entityType"] = "dashboard"
    with pytest.raises(ContextureError, match="资产已变更"):
        await reader.summary(selection)


async def test_stats_rechecks_only_eligible_buckets_on_timeout() -> None:
    from bff_fakes import user_context

    from contexture_bff.app.my_data import MyData

    class Partial(TrustedRead):
        async def read(
            self, ctx: RequestContext, path: str, params: dict[str, Any]
        ) -> dict[str, Any]:
            if path.endswith("entityTypeCounts") or params["index"] == "database_search_index":
                raise TimeoutError
            return response(total=10001)

    gate = Partial()
    assert await MyData(gate, user_context(), gate.scope).stats() == {
        "total": None,
        "table": 10001,
        "database": None,
    }


async def test_unverified_types_not_silently_omitted() -> None:
    from bff_fakes import user_context

    from contexture_bff.app.my_data import MyData, Search

    gate = TrustedRead()
    gate.verified = frozenset({"table"})
    reader = MyData(gate, user_context(), gate.scope)
    with pytest.raises(ContextureError):
        await reader.search(Search(tab="owned", page=1))
    blocked = await reader.search(Search(tab="following", page=1, type="tag"))
    assert blocked["issues"] == [{"type": "tag", "reason": "unsupported"}]
    assert not gate.params


@pytest.mark.parametrize("kind", TYPES)
async def test_search_evidence_is_not_ownership_or_follow(kind: str) -> None:
    from bff_fakes import user_context

    from contexture_bff.adapters.om_my_data import NO_FOLLOW, Evidence
    from contexture_bff.app.my_data import MyData, Search

    gate = TrustedRead()
    gate.row = cases()["column"] if kind == "tableColumn" else hit(1, kind, followers=[ME])
    gate.evidence = Evidence()
    reader = MyData(gate, user_context(), gate.scope)
    owned = Search(tab="owned", page=1, type=kind)
    with pytest.raises(ContextureError, match="核实"):
        await reader.search(owned)
    assert not gate.params
    gate.evidence = Evidence(ownership=frozenset({kind}), stable=frozenset({kind}))
    result = await reader.search(owned)
    assert result["items"][0]["follow"] == ("unsupported" if kind in NO_FOLLOW else "unknown")
    if kind not in NO_FOLLOW:
        with pytest.raises(ContextureError):
            await reader.search(Search(tab="following", page=1, type=kind))
    assert len(gate.params) == 1


async def test_mixed_summary_stats_and_follow_require_independent_evidence() -> None:
    from bff_fakes import user_context

    from contexture_bff.adapters.om_my_data import Evidence
    from contexture_bff.app.my_data import MyData, Search, Selection

    gate = TrustedRead()
    gate.evidence = Evidence(ownership=frozenset(TYPES), stable=frozenset({"table"}))
    reader = MyData(gate, user_context(), gate.scope)
    query = Search(tab="owned", page=1, type="table")
    ref = (await reader.search(query))["items"][0]["asset"]
    with pytest.raises(ContextureError):
        await reader.search(Search(tab="owned", page=1))
    with pytest.raises(ContextureError):
        await reader.summary(Selection(search=query, asset=ref))
    with pytest.raises(ContextureError):
        await reader.relation(TABLE)
    assert await reader.stats() == dict.fromkeys(["total", "table", "database"])
    assert len(gate.params) == 1


@pytest.mark.parametrize("kind", TYPES)
async def test_each_summary_rechecks_reference_and_redacts(kind: str) -> None:
    from bff_fakes import user_context

    from contexture_bff.adapters.om_assets import COLLECTIONS
    from contexture_bff.app.my_data import MyData, Search, Selection

    class Projection(TrustedRead):
        async def read(
            self, ctx: RequestContext, path: str, params: dict[str, Any]
        ) -> dict[str, Any]:
            if path == "/search/query":
                return response(self.row)
            if kind == "tableColumn":
                assert path == "/tables/" + TABLE
                return {
                    **self.entity,
                    "columns": [
                        {
                            "name": "x",
                            "fullyQualifiedName": "svc.db.schema.item1.x",
                            "description": "visible",
                        }
                    ],
                }
            assert path == COLLECTIONS[kind] + "/name/svc.db.schema.item1"
            return self.entity

    gate = Projection()
    if kind == "tableColumn":
        gate.row = cases()["column"]
    else:
        gate.row = hit(1, kind)
        gate.entity["entityType"] = kind
    reader = MyData(gate, user_context(), gate.scope)
    query = Search(tab="owned", page=1, type=kind)
    item = (await reader.search(query))["items"][0]
    selection = Selection(search=query, asset=item["asset"])
    data = await reader.summary(selection)
    check(data, "MyDataSummary")
    assert data["item"] == item and data["description"] == "visible"
    assert not data["canChangeFollow"] and "private" not in str(data)
    gate.entity["id"] = ME
    with pytest.raises(ContextureError, match="资产已变更"):
        await reader.summary(selection)


async def test_quoted_nested_column_rename_and_ambiguous_path() -> None:
    from bff_fakes import user_context

    from contexture_bff.app.my_data import MyData, Search, Selection

    gate = TrustedRead()
    parent = 'svc.db."sales.eu".records'
    path = parent + '."order.item".code'
    gate.row = cases()["column"]
    gate.row["_source"]["fullyQualifiedName"] = path
    gate.row["_source"]["table"]["fullyQualifiedName"] = parent
    gate.entity["fullyQualifiedName"] = parent
    leaf = {"fullyQualifiedName": path, "name": "code", "description": "correct"}
    gate.entity["columns"] = [
        {
            "name": "other",
            "children": [
                {**leaf, "fullyQualifiedName": parent + ".other.code", "description": "wrong"}
            ],
        },
        {"name": "order.item", "children": [leaf]},
    ]
    reader = MyData(gate, user_context(), gate.scope)
    query = Search(tab="owned", page=1, type="tableColumn")
    ref = (await reader.search(query))["items"][0]["asset"]
    selection = Selection(search=query, asset=ref)
    data = await reader.summary(selection)
    assert data["description"] == "correct" and data["item"]["follow"] == "unsupported"
    assert gate.params[-1]["fields"] == "owners,domains,columns"
    gate.entity["columns"].append({**leaf})
    with pytest.raises(ContextureError, match="资产已变更"):
        await reader.summary(selection)
    gate.entity["columns"].pop()
    gate.entity["fullyQualifiedName"] = parent + "2"
    with pytest.raises(ContextureError, match="资产已变更"):
        await reader.summary(selection)

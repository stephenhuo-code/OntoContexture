"""现场同构响应。验证真实生产工厂只按本次委托的清单与索引共同证据开放。"""

from typing import Any, cast

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from my_data_samples import BASE, GROUP, ME, OTHER, TABLE, hit, response
from om_fake import FakeOM
from shell_helpers import make_shell

from contexture_bff.adapters import om_my_data as md
from contexture_bff.main import Services


class Inventory(FakeOM):
    def __init__(self) -> None:
        super().__init__()
        self.rows = [
            hit(1, owners=[{"type": "team", "id": GROUP}]),
            hit(2, owners=[{"type": "user", "id": ME}]),
        ]
        self.entities = [dict(r["_source"]) for r in self.rows] + [
            hit(3, owners=[{"type": "user", "id": OTHER}])["_source"]
        ]
        self.paging: dict[str, Any] = {"total": 3}
        self.detail = self.entities[0].copy()
        self.stats_body = response(*self.rows)
        self.paths: list[str] = []

    def _logged_in_user(self, fields: str) -> dict[str, Any]:
        return {**self.me, "id": ME, "isAdmin": True, "teams": [{"type": "team", "id": GROUP}]}

    def _handle(self, req: httpx.Request) -> httpx.Response:
        assert req.method == "GET"
        path = req.url.path.removeprefix("/api/v1")
        self.paths.append(path)
        if path == "/teams/" + GROUP:
            return self._ok({"id": GROUP, "teamType": "Group"})
        if path == "/tables":
            assert req.url.params["limit"] == "100" and req.url.params["fields"] == "owners,domains"
            return self._ok({"data": self.entities, "paging": self.paging})
        if path == "/search/query":
            assert req.url.params["index"] == "table_search_index"
            assert GROUP in req.url.params["query_filter"] and ME in req.url.params["query_filter"]
            return self._ok(
                response(self.rows[1]) if req.url.params["q"] == "item2" else self.stats_body
            )
        if path == "/tables/" + TABLE:
            return self._ok(self.detail)
        return super()._handle(req)


def mounted(om: Inventory) -> TestClient:
    c, _ = make_shell(om, cookie=True)
    svc: Services = cast(FastAPI, c.app).state.services
    assert svc.shell
    svc.my_data = md.build_my_data(svc.shell.om)
    assert not svc.my_data.verified
    c.headers["Origin"] = "http://testserver"
    return c


QUERY = {"tab": "owned", "type": "table", "page": 1}


def test_reconcile_count_and_read_selected_detail_only() -> None:
    om = Inventory()
    c = mounted(om)
    assert c.get(BASE + "/stats").json() == {"total": None, "table": 2, "database": None}
    assert om.paths.count("/tables") == om.paths.count("/search/query") == 1
    page = c.post(BASE + "/search", json=QUERY).json()
    assert page["pageState"] == "end" and page["overflow"] is False
    assert [i["name"] for i in page["items"]] == ["item1", "item2"]
    assert all(i["follow"] == "unknown" for i in page["items"])
    narrowed = c.post(BASE + "/search", json=QUERY | {"keyword": "item2"}).json()
    assert [i["name"] for i in narrowed["items"]] == ["item2"]
    assert "/tables/" + TABLE not in om.paths
    body = {"search": QUERY, "asset": page["items"][0]["asset"]}
    result = c.post(BASE + "/summary", json=body).json()
    assert result["canChangeFollow"] is False and result["owners"][0]["id"] == GROUP
    assert om.paths.count("/tables/" + TABLE) == 1
    om.detail["owners"] = []
    assert c.post(BASE + "/summary", json=body).status_code == 409
    om.entities[0]["owners"] = []
    assert c.get(BASE + "/stats").json()["table"] is None
    assert c.post(BASE + "/search", json=QUERY).status_code == 503
    assert c.post(BASE + "/search", json={"tab": "owned", "page": 1}).status_code == 503
    assert c.put(BASE + f"/tables/{TABLE}/follow").status_code == 503


@pytest.mark.parametrize(
    "fault",
    [
        "after",
        "truncated",
        "duplicate",
        "stale",
        "over",
        "failed",
        "deleted",
        "missing",
        "wrong",
        "lower",
        "partial",
    ],
)
def test_never_release_partial_scope(fault: str) -> None:
    om = Inventory()
    if fault == "after":
        om.paging["after"] = "more"
    elif fault == "truncated":
        om.paging["total"] = 4
    elif fault == "duplicate":
        om.entities[2] = om.entities[1]
    elif fault == "stale":
        om.entities[0]["fullyQualifiedName"] = "changed"
    elif fault == "over":
        om.rows = [hit(i) for i in range(1, 27)]
        om.entities = [row["_source"] for row in om.rows]
        om.paging["total"] = 26
        om.stats_body = response(*om.rows[:25], total=26)
    elif fault == "failed":
        om.stats_body["_shards"]["failed"] = 1
    elif fault == "deleted":
        om.entities[0]["deleted"] = True
    elif fault == "missing":
        om.entities[0].pop("owners")
    elif fault == "wrong":
        om.entities[0]["owners"] = [{"type": "user", "id": GROUP}]
    elif fault == "lower":
        om.stats_body["hits"]["total"]["relation"] = "gte"
    else:
        om.stats_body = response(om.rows[1])
    c = mounted(om)
    assert c.get(BASE + "/stats").json()["table"] is None
    assert c.post(BASE + "/search", json=QUERY).status_code == 503


class Mixed(Inventory):
    def __init__(self) -> None:
        super().__init__()
        for row in self.entities:
            row["columns"] = []
        self.columns = []
        parent = self.entities[0]
        for i in range(28):
            name = f"field{i}"
            fqn = parent["fullyQualifiedName"] + "." + name
            parent["columns"].append(
                {"fullyQualifiedName": fqn, "name": name, "description": "column detail"}
            )
            self.columns.append(
                hit(
                    100 + i,
                    "tableColumn",
                    table={
                        "id": TABLE,
                        "fullyQualifiedName": parent["fullyQualifiedName"],
                        "type": "table",
                        "deleted": False,
                    },
                    fullyQualifiedName=fqn,
                    name=name,
                )
            )
        self.detail = parent.copy()
        self.mixed = [*self.rows, *self.columns]
        for i, row in enumerate(self.mixed):
            row["sort"] = [0, 0, str(i)]

    def _handle(self, req: httpx.Request) -> httpx.Response:
        if (
            req.url.path.endswith("/search/query")
            and req.url.params["index"] != "table_search_index"
        ):
            assert req.method == "GET" and req.url.params["size"] == "200"
            assert GROUP in req.url.params["query_filter"]
            if req.url.params["index"] == "column_search_index":
                return self._ok(response(*self.columns))
            assert len(req.url.params["index"].split(",")) == 24
            return self._ok(
                response(*(self.mixed if req.url.params["q"] == "*" else self.columns[:1]))
            )
        return super()._handle(req)


MIXED = {"tab": "owned", "page": 1}


def test_mixed_full_reconciliation_paging_selection_and_counts() -> None:
    om = Mixed()
    c = mounted(om)
    first = c.post(BASE + "/search", json=MIXED).json()
    assert first["pageState"] == "next" and len(first["items"]) == 25
    query = MIXED | {"page": 2, "priorPrefix": first["prefix"]}
    last = c.post(BASE + "/search", json=query).json()
    assert last["pageState"] == "end" and len(last["items"]) == 5
    ref = last["items"][0]["asset"]
    assert ref["id"] == ref["fqn"] and ref["parentTableId"] == TABLE
    detail = c.post(BASE + "/summary", json={"search": query, "asset": ref}).json()
    assert detail["description"] == "column detail" and not detail["canChangeFollow"]
    assert c.get(BASE + "/stats").json() == {"total": 2, "table": 2, "database": None}
    narrowed = c.post(BASE + "/search", json=MIXED | {"keyword": "field0"}).json()
    assert len(narrowed["items"]) == 1
    columns = c.post(BASE + "/search", json=MIXED | {"type": "tableColumn"}).json()
    assert (
        all(i["asset"]["entityType"] == "tableColumn" for i in columns["items"]) and columns["more"]
    )
    om.mixed[0], om.mixed[1] = om.mixed[1], om.mixed[0]
    assert c.post(BASE + "/search", json=query).json()["stopReason"] == "drift"


@pytest.mark.parametrize(
    "fault",
    ["other", "sort", "missing", "parent", "moved", "duplicate", "partial", "extra", "empty"],
)
def test_mixed_not_a_table_only_fallback(fault: str) -> None:
    om = Mixed()
    if fault == "other":
        om.mixed.append(hit(421, "database") | {"sort": [0, 0, "new"]})
    elif fault == "sort":
        om.mixed[-1]["sort"] = om.mixed[0]["sort"]
    elif fault == "missing":
        om.mixed[-1].pop("sort")
    elif fault == "parent":
        om.mixed[-1]["_source"]["table"]["id"] = OTHER
    elif fault == "moved":
        om.mixed[-1]["_source"]["fullyQualifiedName"] += "changed"
    elif fault == "duplicate":
        om.mixed[-1]["_source"] = om.mixed[-2]["_source"]
    elif fault == "partial":
        om.mixed.pop()
    elif fault == "extra":
        om.entities[0]["columns"].append(om.entities[0]["columns"][0])
    else:
        om.mixed.clear()
    c = mounted(om)
    assert c.post(BASE + "/search", json=MIXED).status_code == 503
    assert c.get(BASE + "/stats").json() == {"total": None, "table": 2, "database": None}


def test_same_persona_all_reads_and_reject_domain() -> None:
    from dataclasses import replace

    from shell_helpers import SESSION_ID

    from contexture_bff.adapters.om_client import PERSONA_HEADER

    class Scoped(Mixed):
        def _handle(self, req: httpx.Request) -> httpx.Response:
            if req.url.path.endswith(("/tables", "/search/query", "/tables/" + TABLE)):
                assert req.headers.get(PERSONA_HEADER) == OTHER
            return super()._handle(req)

    om = Scoped()
    c, sessions = make_shell(om)
    svc: Services = cast(FastAPI, c.app).state.services
    svc.bind_settings_reads()
    c.headers["Origin"] = "http://testserver"
    active = replace(sessions.sessions[SESSION_ID], persona_id=OTHER)
    sessions.sessions[SESSION_ID] = active
    assert c.get(BASE + "/stats").json()["total"] == 2
    first = c.post(BASE + "/search", json=MIXED)
    assert first.status_code == 200
    selection = {"search": MIXED, "asset": first.json()["items"][0]["asset"]}
    assert c.post(BASE + "/summary", json=selection).status_code == 200
    sessions.sessions[SESSION_ID] = replace(active, domain_fqn="D")
    assert c.get(BASE + "/stats").json()["table"] is None
    assert c.post(BASE + "/search", json=MIXED).status_code == 503
    assert c.post(BASE + "/summary", json=selection).status_code == 503


class Empty(Mixed):
    fault = ""

    def _logged_in_user(self, fields: str) -> dict[str, Any]:
        actor = super()._logged_in_user(fields)
        if self.fault != "absent":
            actor["follows"] = [] if self.fault != "other" else [{"id": OTHER, "type": "dashboard"}]
        return actor

    def _handle(self, req: httpx.Request) -> httpx.Response:
        import json

        path = req.url.path.removeprefix("/api/v1")
        q = req.url.params
        assert req.method == "GET"
        if path == "/databases":
            return self._ok(
                {
                    "data": [hit(4, "database", owners=[])["_source"]],
                    "paging": {"total": 2 if self.fault == "db-page" else 1},
                }
            )
        if path == "/tables" and "followers" in q["fields"]:
            data = [e | {"followers": []} for e in self.entities]
            if self.fault == "missing":
                data[0].pop("followers")
            if self.fault == "conflict":
                data[0]["followers"] = [{"type": "user", "id": ME}]
            return self._ok({"data": data, "paging": {"total": len(data)}})
        if path == "/search/query":
            if q["index"] == "database_search_index":
                return self._ok(response(total=1 if self.fault == "db-hit" else 0))
            if "owners" not in q["query_filter"]:
                assert "match_none" not in q["query_filter"]
                filters = json.loads(q["query_filter"])["query"]["bool"]["filter"]
                assert {"term": {"followers": ME}} in filters
                assert q["q"] == "*"
                data = response(total=1 if self.fault == "stale" else 0)
                if self.fault == "partial":
                    data["timed_out"] = True
                return self._ok(data)
        return super()._handle(req)


@pytest.mark.parametrize("kind", [None, "table"])
@pytest.mark.parametrize(
    "fault", ["", "missing", "absent", "conflict", "other", "stale", "partial"]
)
def test_empty_requires_three_agreeing_sources(kind: str | None, fault: str) -> None:
    source = Empty()
    source.fault = fault
    c = mounted(source)
    query = {"tab": "following", "page": 1}
    if kind:
        query["type"] = kind
    result = c.post(BASE + "/search", json=query).json()
    assert result["pageState"] == ("interrupted" if fault else "end")
    assert not result["items"]
    if not fault:
        assert result["overflow"] is False
        assert len(result["issues"]) == (0 if kind else 3)


@pytest.mark.parametrize("fault", ["", "db-page", "db-hit"])
def test_zero_database_requires_independent_complete_list(fault: str) -> None:
    source = Empty()
    source.fault = fault
    c = mounted(source)
    assert c.get(BASE + "/stats").json() == {
        "total": 2,
        "table": 2,
        "database": None if fault else 0,
    }

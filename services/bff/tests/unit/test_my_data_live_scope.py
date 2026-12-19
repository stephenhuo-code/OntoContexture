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

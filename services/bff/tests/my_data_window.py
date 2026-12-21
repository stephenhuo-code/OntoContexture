"""048 预约工具。仅调用浏览器契约，测试收集阶段不读取配置和会话。"""

import json
import os
import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

import httpx
import pytest

Row = dict[str, Any]


def checked_origin(value: str) -> str:
    url = urlsplit(value)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or value != "https://" + url.netloc
    ):
        raise ValueError("须指定预约的 HTTPS BFF 源")
    return value


def inventory() -> Row:
    if os.environ.get("CTX_E2E_048") != "1":
        pytest.skip("等待 048 隔离窗口授权")
    data: Row = json.loads(Path(os.environ["CTX_E2E_048_INVENTORY"]).read_text())
    assert data["revision"] == "69b4f421"
    assert data["child"].startswith(data["parent"] + ".") and not data["child"].endswith(".")
    assert len({data["actors"][k]["subject"] for k in ("A", "B", "C")}) == 3
    return data


def validate_actor(session: Row, expected: Row) -> None:
    user = session["user"]
    assert user["tenant_id"] == expected["tenant"] and user["user_id"] == expected["subject"]
    assert expected["role"] in user["roles"]
    domain = session["currentDomain"]
    assert (domain["fqn"] if domain is not None else None) == expected["domain"]


@contextmanager
def actor(data: Row, role: str, scope: str = "all") -> Iterator[httpx.Client]:
    if os.environ.get("CTX_E2E_048") != "1":
        pytest.skip("等待 048 隔离窗口授权")
    origin = checked_origin(os.environ["CTX_E2E_048_ORIGIN"])
    expected = data["actors"][role] | {"domain": None if scope == "all" else data[scope]}
    with httpx.Client(
        base_url=origin + "/bff/v1/",
        headers={"Origin": origin},
        trust_env=False,
        follow_redirects=False,
    ) as client:
        client.cookies.set("ctx_session", os.environ[f"CTX_E2E_048_SESSION_{role}_{scope.upper()}"])
        shell = client.get("shell/session")
        assert shell.status_code == 200
        validate_actor(shell.json(), expected)
        yield client


def request(c: httpx.Client, route: str, body: Row | None = None, *, status: int = 200) -> Row:
    path = "my-data/" + route
    r = c.get(path) if body is None else c.post(path, json=body)
    assert r.status_code == status and "no-store" in r.headers["cache-control"]
    result: Row = r.json()
    if status != 200:
        assert result["code"] and not (
            {"items", "item", "following", "total", "relation"} & result.keys()
        )
    return result


def pages(c: httpx.Client, filters: Row, *, overflow: bool = False) -> Iterator[tuple[Row, Row]]:
    seen: set[str] = set()
    prior: Row = {}
    for page in range(1, 401):
        query = {**filters, "page": page, **prior}
        result = request(c, "search", query)
        assert result["pageState"] in ("next", "end") and not result.get("stopReason")
        assert result["overflow"] is overflow
        if filters["tab"] == "following":
            kinds = {"tag", "apiCollection", "glossaryTerm"}
            if "type" in filters:
                kinds &= {filters["type"]}
            assert result["issues"] == [
                {"type": kind, "reason": "unsupported"} for kind in sorted(kinds)
            ]
        for issue in result["issues"]:
            assert filters["tab"] == "following" and issue["reason"] == "unsupported"
            assert issue["type"] in {"tag", "apiCollection", "glossaryTerm"}
        rows = result["items"]
        assert isinstance(rows, list) and len(rows) <= 25
        assert page == 1 or rows
        for row in rows:
            key = row["asset"]["id"]
            assert key and key not in seen
            seen.add(key)
            yield query, row
        if result["pageState"] == "end":
            assert result["more"] is False and "prefix" not in result
            assert not overflow or len(seen) == 10000
            return
        assert result["more"] is True and len(rows) == 25 and page < 400
        assert re.fullmatch("[a-f0-9]{64}", result.get("prefix", ""))
        prior = {"priorPrefix": result["prefix"]}
    raise AssertionError("禁止请求第 401 页")


def summary(c: httpx.Client, query: Row, item: Row) -> Row:
    result = request(c, "summary", {"search": query, "asset": item["asset"]})
    assert result["item"]["asset"] == item["asset"]
    return result


def matches(row: Row, who: Row, domain: str | None, tab: str) -> bool:
    if row["deleted"] or who["subject"] not in row["visible"]:
        return False
    kind = row["asset"]["entityType"]
    domains = row["domains"]
    if (
        domain
        and not (kind == "page" and domains == [])
        and not any(d == domain or d.startswith(domain + ".") for d in domains)
    ):
        return False
    if tab == "following":
        return (
            kind not in {"tableColumn", "tag", "apiCollection", "glossaryTerm"}
            and who["om"] in row["followers"]
        )
    return ["user", who["om"]] in row["owners"] or any(
        ["team", group] in row["owners"] for group in who["groups"]
    )


def change_once(c: httpx.Client, table: str, target: bool, timeout: float, interval: float) -> bool:
    """仅供已授权隔离表测试。返回是否实际观测到延迟。未知结果由窗口负责人核实。"""
    assert 0 < interval < timeout < float("inf")
    route = f"tables/{UUID(table)}/follow"
    response = c.request("PUT" if target else "DELETE", "my-data/" + route)
    assert response.status_code == 200 and "no-store" in response.headers["cache-control"]
    body = response.json()
    assert body["outcome"]["status"] == "completed", "停止写入，人工核对"
    relation = body["relation"]
    assert relation["following"] is target and relation["indexStatus"] in ("lagging", "synced")
    delayed = relation["indexStatus"] == "lagging"
    end = time.monotonic() + timeout
    while True:
        current = request(c, route)
        assert current["following"] is target
        if current["indexStatus"] == "synced":
            return delayed
        assert current["indexStatus"] == "lagging" and time.monotonic() < end, "人工核实，禁止重发"
        delayed = True
        time.sleep(interval)


def check_access(c: httpx.Client, role: str) -> None:
    """仅核验 045 个人空间和资产资格，不证明 048 类型或写能力。"""
    assert role in {"A", "B", "C"}
    response = c.get("settings/access", follow_redirects=False)
    assert response.status_code == 200 and "no-store" in response.headers["cache-control"]
    expected = "denied" if role == "C" else "visible"
    data = response.json()
    assert data["personal"] == data["assets"] == expected

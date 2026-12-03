"""T050（US1，-m cluster）：页面助手就选中资产提问，Agent 经 OM 内置 MCP 读取元数据回答。

对应 SC-001、SC-007。前置：集群已部署 Omnigent，模型 key 已配置，
OM 中有开发态测试元数据（make dev-metadata）。
用户经 BFF 像浏览器一样登录（委托身份来自其织境会话）。断言以 OM 实际返回为准，不依据原型数值。
"""

import json
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tests"))
from support.cluster import browser_session, exchange, port_forward, user_token  # noqa: E402

pytestmark = pytest.mark.cluster
BASE = "/bff/v1/assistant/sessions"
TURN_TIMEOUT = 420  # 首个会话含 runner 冷启动（E3：约 100 秒）


@pytest.fixture(scope="module")
def app() -> Iterator[httpx.Client]:
    client = browser_session("engineer1", "engineer1")
    yield client
    client.close()


@pytest.fixture(scope="module")
def om() -> Iterator[tuple[str, dict[str, str]]]:
    token = exchange(user_token("admin1", "admin1"), "contexture-openmetadata")
    with port_forward("svc/openmetadata", 8585) as url:
        yield url, {"Authorization": f"Bearer {token}"}


def first_table(om: tuple[str, dict[str, str]]) -> dict[str, Any]:
    url, headers = om
    tables = httpx.get(
        f"{url}/api/v1/tables", params={"limit": 20, "fields": "columns"}, headers=headers
    ).json()["data"]
    with_columns = [t for t in tables if t.get("columns")]
    if not with_columns:
        pytest.skip("OM 中没有带字段的表（先执行 make cloud-dev-metadata）")
    return with_columns[0]


def ask(app: httpx.Client, table: dict[str, Any], text: str) -> list[dict[str, Any]]:
    ctx = {
        "kind": "asset",
        "entity_type": "table",
        "fqn": table["fullyQualifiedName"],
        "display_name": table.get("displayName") or table["name"],
    }
    created = app.post(
        BASE, json={"title": "集成测试", "first_message": {"text": text, "context": ctx}}
    )
    assert created.status_code == 201, created.text
    sid = created.json()["session_id"]
    deadline = time.monotonic() + TURN_TIMEOUT
    items: list[dict[str, Any]] = []
    while time.monotonic() < deadline:
        items = app.get(f"{BASE}/{sid}/items").json()["items"]
        status = next(
            (s["status"] for s in app.get(BASE).json()["items"] if s["session_id"] == sid), ""
        )
        if status == "idle" and any(i["raw"].get("role") == "assistant" for i in items):
            return items
        time.sleep(5)
    pytest.fail(f"会话 {sid} 在 {TURN_TIMEOUT} 秒内没有完成：{[i['type'] for i in items]}")


def calls(items: list[dict[str, Any]], suffix: str) -> list[dict[str, Any]]:
    """Omnigent 以「服务器名__工具名」命名 MCP 工具（如 metadata__get_entity_details）。"""
    return [
        i["raw"]
        for i in items
        if i["type"] == "function_call" and str(i["raw"].get("name", "")).endswith(suffix)
    ]


def answer(items: list[dict[str, Any]]) -> str:
    texts = [i["raw"].get("content") for i in items if i["raw"].get("role") == "assistant"]
    return json.dumps(texts[-1], ensure_ascii=False)


def test_answer_matches_om_columns(app: httpx.Client, om: tuple[str, dict[str, str]]) -> None:
    table = first_table(om)
    items = ask(app, table, "这张表有哪些字段？")
    assert items[0]["page_context"]["fqn"] == table["fullyQualifiedName"]
    details = calls(items, "get_entity_details")
    assert details, "Agent 没有经 OM 读取资产详情"
    assert json.loads(details[0]["arguments"]).get("fqn") == table["fullyQualifiedName"]
    text = answer(items)
    for column in table["columns"][:5]:
        assert column["name"] in text, f"回答缺少字段 {column['name']}"


@pytest.mark.xfail(
    strict=True,
    reason=(
        "2026-12-03 实测：OM 2.0.3 内置 MCP 的 get_entity_details 在 REST 修改描述后"
        "至少 5 分钟仍返回旧值（REST 与搜索索引已更新），疑为 OM 服务端缓存；"
        "记入 acceptance.md 已知限制，OM 修复后本用例会转为通过并提醒"
    ),
)
def test_answer_follows_om_changes(app: httpx.Client, om: tuple[str, dict[str, str]]) -> None:
    url, headers = om
    table = first_table(om)
    marker = f"集成测试说明{int(time.time())}"
    patch_headers = {**headers, "Content-Type": "application/json-patch+json"}
    original = table.get("description")
    op = "replace" if original else "add"
    resp = httpx.patch(
        f"{url}/api/v1/tables/{table['id']}",
        headers=patch_headers,
        content=json.dumps([{"op": op, "path": "/description", "value": marker}]),
    )
    assert resp.status_code == 200, resp.text
    # OM 内置 MCP 经搜索索引读取实体，索引异步更新：等新描述可被搜索到再提问
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        hits = httpx.get(
            f"{url}/api/v1/search/query",
            params={"q": marker, "index": "table_search_index"},
            headers=headers,
        ).json()
        if hits.get("hits", {}).get("total", {}).get("value"):
            break
        time.sleep(3)
    try:
        items = ask(app, table, "这张表的描述是什么？请以 OpenMetadata 中的当前描述原文回答。")
        assert marker in answer(items)
    finally:
        restore = (
            [{"op": "replace", "path": "/description", "value": original}]
            if original
            else [{"op": "remove", "path": "/description"}]
        )
        httpx.patch(
            f"{url}/api/v1/tables/{table['id']}", headers=patch_headers, content=json.dumps(restore)
        )


def test_lineage_question_uses_lineage_tool(
    app: httpx.Client, om: tuple[str, dict[str, str]]
) -> None:
    url, headers = om
    tables = httpx.get(f"{url}/api/v1/tables", params={"limit": 100}, headers=headers).json()[
        "data"
    ]
    target = None
    for t in tables:
        lineage = httpx.get(
            f"{url}/api/v1/lineage/table/name/{t['fullyQualifiedName']}", headers=headers
        )
        if lineage.status_code == 200 and (
            lineage.json().get("upstreamEdges") or lineage.json().get("downstreamEdges")
        ):
            target = t
            break
    if target is None:
        pytest.skip("OM 中没有带血缘的表")
    items = ask(app, target, "这张表的上下游血缘是什么？")
    assert calls(items, "get_entity_lineage"), "Agent 没有经 OM 读取血缘"

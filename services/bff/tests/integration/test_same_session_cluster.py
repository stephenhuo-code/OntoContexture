"""T059（US2，-m cluster）：助手与工作台使用同一服务端会话（FR-011、FR-012）。"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_cluster import BASE, PROXY, wait_turn  # noqa: E402
from support.cluster import browser_session  # noqa: E402

pytestmark = pytest.mark.cluster
CTX = {
    "kind": "asset",
    "entity_type": "table",
    "fqn": "devtest-qms.qms.public.customer",
    "display_name": "客户",
}


def test_assistant_and_workbench_share_the_session() -> None:
    app = browser_session("engineer1", "engineer1")
    sid = app.post(
        BASE,
        json={"title": "同会话", "first_message": {"text": "这张表有几个字段？", "context": CTX}},
    ).json()["session_id"]
    wait_turn(app, sid, 1)
    # 工作台经代理读取同一会话：条目与助手一致，且能看到页面上下文前缀（D8）
    via_proxy = app.get(
        f"{PROXY}/v1/sessions/{sid}/items", params={"order": "asc", "limit": 200}
    ).json()["data"]
    via_assistant = app.get(f"{BASE}/{sid}/items").json()["items"]
    assert [i["id"] for i in via_proxy] == [i["id"] for i in via_assistant]
    first_user = next(i for i in via_proxy if i.get("role") == "user")
    assert first_user["content"][0]["text"].startswith(
        "[页面上下文] 数据表 客户 · devtest-qms.qms.public.customer"
    )
    # 在工作台（经代理）追问，助手中可见
    follow = {
        "type": "message",
        "data": {"role": "user", "content": [{"type": "input_text", "text": "再说一下字段名"}]},
    }
    assert app.post(f"{PROXY}/v1/sessions/{sid}/events", json=follow).status_code in (200, 202)
    items = wait_turn(app, sid, 2)
    assert any(i["user_text"] == "再说一下字段名" for i in items)

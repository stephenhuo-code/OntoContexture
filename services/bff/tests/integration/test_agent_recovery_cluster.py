"""T083（US5，-m cluster）：中断与多连接恢复（FR-010、FR-014）。

生成中中断后服务端停止该轮；两个连接对同一会话发送后快照一致。
"""

import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_cluster import BASE, status, wait_turn  # noqa: E402
from support.cluster import browser_session  # noqa: E402

pytestmark = pytest.mark.cluster


def test_interrupt_stops_the_turn() -> None:
    app = browser_session("engineer1", "engineer1")
    sid = app.post(
        BASE, json={"title": "中断", "first_message": {"text": "你好", "context": None}}
    ).json()["session_id"]
    wait_turn(app, sid, 1)
    assert (
        app.post(
            f"{BASE}/{sid}/messages", json={"text": "请分 20 段详细介绍 OpenMetadata 的全部功能"}
        ).status_code
        == 202
    )
    deadline = time.monotonic() + 120
    while status(app, sid) != "running" and time.monotonic() < deadline:
        time.sleep(1)
    assert app.post(f"{BASE}/{sid}/interrupt").status_code == 202
    deadline = time.monotonic() + 60
    while status(app, sid) == "running" and time.monotonic() < deadline:
        time.sleep(2)
    assert status(app, sid) != "running"


def test_two_connections_same_snapshot() -> None:
    first = browser_session("engineer1", "engineer1")
    second = browser_session("engineer1", "engineer1")
    sid = first.post(
        BASE, json={"title": "双连接", "first_message": {"text": "你好", "context": None}}
    ).json()["session_id"]
    wait_turn(first, sid, 1)
    assert (
        second.post(f"{BASE}/{sid}/messages", json={"text": "第二个连接的问题"}).status_code == 202
    )
    wait_turn(second, sid, 2)
    a = [i["id"] for i in first.get(f"{BASE}/{sid}/items").json()["items"]]
    b = [i["id"] for i in second.get(f"{BASE}/{sid}/items").json()["items"]]
    assert a == b and len(a) == len(set(a))

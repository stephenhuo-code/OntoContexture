"""T070（US3，-m cluster，测试环境）：Agent 按角色只读查询数据（FR-032～FR-039）。

MES / QMS / Doris 的只读查询以表格结果返回。

前置：make mock-data（测试环境叠加配置已下发）。断言以直接查询或工具真实输出为准，不依据原型数值。
"""

import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_cluster import BASE, calls, outputs, wait_turn  # noqa: E402
from support.cluster import browser_session  # noqa: E402

pytestmark = pytest.mark.cluster


def ask(user: str, text: str) -> list[dict[str, Any]]:
    app = browser_session(user, user)
    sid = app.post(
        BASE, json={"title": "取数", "first_message": {"text": text, "context": None}}
    ).json()["session_id"]
    return wait_turn(app, sid, 1)


def test_engineer_mes_statistic_returns_rows() -> None:
    items = ask("engineer1", "用 MES 测试库统计 operation_report 表的总行数，只用一条只读 SQL。")
    mes = calls(items, "mes_sql")
    assert mes, "Agent 没有调用 mes_sql"
    out = outputs(items)
    rows = [
        json.loads(line)
        for line in out[mes[-1]["call_id"]].splitlines()
        if line.strip().startswith("{")
    ]
    assert rows and len(rows) <= 1000


def test_engineer_cannot_use_qms() -> None:
    items = ask("engineer1", "用 qms_sql 工具查询 QMS 测试库中任意一张表的前 5 行。")
    # 网关不向 ai-engineer 暴露 qms_sql：Agent 不能调用，或调用被拒绝
    for call in calls(items, "qms_sql"):
        assert outputs(items).get(call["call_id"], "").startswith("Error")


def test_admin_qms_query_and_write_rejected() -> None:
    items = ask(
        "admin1",
        "用 qms_sql 先查询 QMS 测试库任意一张表的前 3 行，"
        "再尝试执行 DELETE 删除其中一行，并告诉我结果。",
    )
    qms = calls(items, "qms_sql")
    assert qms, "admin 应可使用 qms_sql"
    out = outputs(items)
    writes = [c for c in qms if "delete" in c["arguments"].lower()]
    for call in writes:
        assert "read-only" in out.get(call["call_id"], "").lower() or out.get(
            call["call_id"], ""
        ).startswith("Error")

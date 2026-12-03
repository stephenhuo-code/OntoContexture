"""007 T065 / T066（宪法 VIII）：平台默认配置不含针对测试数据的内容。

平台默认的 Toolbox 与网关配置中不得出现测试库的名称、地址、账号或规则。
"""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[4]
TOOLS = ROOT / "deploy" / "components" / "mcp-toolbox" / "config" / "tools.yaml"
GATEWAY = ROOT / "deploy" / "components" / "ai-gateway" / "config" / "config.yaml"
TESTENV = ROOT / "testdata" / "deploy" / "agent-data"
FORBIDDEN = [
    "mock-mes", "mock-qms", "mock_dw", "mock-sources",
    "mes_agent_ro", "qms_agent_ro", "mock_dw_reader",
    "mes_sql", "qms_sql", "doris_dw_sql", "equipment",
]  # fmt: skip


@pytest.mark.parametrize("path", [TOOLS, GATEWAY], ids=lambda p: p.name)
def test_platform_default_has_no_test_data(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    found = [word for word in FORBIDDEN if word in text]
    assert not found, f"{path.name} 含测试数据名称：{found}"


def test_platform_tools() -> None:
    docs = [d for d in yaml.safe_load_all(TOOLS.read_text(encoding="utf-8")) if d]
    assert {d["name"] for d in docs if d["kind"] == "tool"} == {"doris_ctx_sql"}
    assert {d["name"] for d in docs if d["kind"] == "source"} == {"ctx-doris"}
    source = next(d for d in docs if d["kind"] == "source")
    assert source["queryParams"] == {"query_timeout": "30", "sql_select_limit": "1001"}


def test_testenv_layer_holds_test_tools() -> None:
    docs = [
        d for d in yaml.safe_load_all((TESTENV / "toolbox.yaml").read_text(encoding="utf-8")) if d
    ]
    assert {d["name"] for d in docs if d["kind"] == "tool"} == {
        "doris_dw_sql",
        "mes_sql",
        "qms_sql",
        "list_objects",
    }
    rules = yaml.safe_load((TESTENV / "gateway-rules.yaml").read_text(encoding="utf-8"))
    assert len(rules) == 2 and all("contexture-agent-default" in r for r in rules)


def test_gateway_has_placeholder_for_layered_rules() -> None:
    assert GATEWAY.read_text(encoding="utf-8").count("# @@TESTENV_RULES@@") == 1

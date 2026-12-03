"""T030：默认 Agent 定义只有网关 MCP 工具（research R14、contracts/omnigent-proxy.md §4）。"""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

import pytest
import yaml
from omnigent.spec.parser import parse_tool_groups
from omnigent.spec.types import ToolGroupsConfig

AGENT = Path(__file__).resolve().parents[1] / "agents" / "genius" / "agent.yaml"


@pytest.fixture(scope="module")
def spec() -> dict[str, Any]:
    return yaml.safe_load(AGENT.read_text(encoding="utf-8"))


def test_identity(spec: dict[str, Any]) -> None:
    assert spec["name"] == "genius"


def test_no_execution_surface(spec: dict[str, Any]) -> None:
    for key in ("terminals", "os_env", "skills", "sub_agents", "agents", "spawn", "environments"):
        assert not spec.get(key), key


def test_only_gateway_mcp(spec: dict[str, Any]) -> None:
    assert spec["tools"] == {
        "data": {"type": "mcp", "url": "@@CTX_GATEWAY_MCP_URL@@"},
        "metadata": {"type": "mcp", "url": "@@CTX_GATEWAY_OM_MCP_URL@@"},
    }


def test_every_tool_group_disabled(spec: dict[str, Any]) -> None:
    groups = {f.name for f in dataclasses.fields(ToolGroupsConfig)}
    assert set(spec["tool_groups"]) == groups, "Omnigent 新增或删除了工具组，须评审后更新"
    parsed = parse_tool_groups(spec["tool_groups"], spawn=False)
    assert not any(getattr(parsed, name) for name in groups)


def test_executor_through_gateway(spec: dict[str, Any]) -> None:
    executor = spec["executor"]
    assert executor["harness"] == "openai-agents"
    assert executor["model"] == "@@CTX_MODEL_NAME@@"
    assert executor["auth"] == {
        "type": "api_key",
        "api_key": "${CTX_GATEWAY_LLM_KEY}",
        "base_url": "${CTX_GATEWAY_LLM_URL}",
    }


def test_placeholders_documented(spec: dict[str, Any]) -> None:
    text = AGENT.read_text(encoding="utf-8")
    for token in ("@@CTX_GATEWAY_MCP_URL@@", "@@CTX_GATEWAY_OM_MCP_URL@@", "@@CTX_MODEL_NAME@@"):
        assert text.count(token) >= 2  # 注释说明 + 使用处


def test_loads_with_omnigent_loader(tmp_path: Path) -> None:
    from omnigent.spec import load

    rendered = (
        AGENT.read_text(encoding="utf-8")
        .replace("@@CTX_GATEWAY_MCP_URL@@", "http://ai-gateway.example.svc:8080/mcp")
        .replace("@@CTX_GATEWAY_OM_MCP_URL@@", "http://ai-gateway.example.svc:8080/om-mcp")
        .replace("@@CTX_MODEL_NAME@@", "test-model")
    )
    path = tmp_path / "genius.yaml"
    path.write_text(rendered, encoding="utf-8")
    spec = load(path, expand_env=False)
    assert spec.name == "genius"
    assert not spec.terminals
    assert not any(getattr(spec.tool_groups, f.name) for f in dataclasses.fields(ToolGroupsConfig))
    assert sorted(s.url for s in spec.mcp_servers) == [
        "http://ai-gateway.example.svc:8080/mcp",
        "http://ai-gateway.example.svc:8080/om-mcp",
    ]
    assert not spec.local_tools and not spec.tools.builtins and not spec.sub_agents
    assert spec.os_env is None and not spec.spawn

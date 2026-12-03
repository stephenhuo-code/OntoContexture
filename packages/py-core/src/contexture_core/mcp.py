"""经 AI 网关的 MCP 客户端（ADR-0013）。

以服务自己的 Keycloak 客户端身份做标准令牌交换（受众 = AI 网关），按人与受众缓存；
用 MCP SDK 的 Streamable HTTP 客户端调用工具，请求带 Bearer 令牌、traceparent 与 Baggage。
"""

import json
from typing import Any

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.types import CallToolResult, TextContent
from opentelemetry import trace
from pydantic import BaseModel

from contexture_core import telemetry
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError, UpstreamUnavailable
from contexture_core.token_exchange import TokenExchanger

__all__ = ["MAX_LIMIT", "McpClient", "Rows", "TokenExchanger"]

MAX_LIMIT = 100

tracer = trace.get_tracer(__name__)


class Rows(BaseModel):
    """取数工具的结果（contracts/mcp/list_objects.yaml）。"""

    columns: list[str]
    rows: list[list[Any]]
    truncated: bool = False


def _rows_from_result(result: CallToolResult) -> Rows:
    data: Any
    if result.structured_content is not None:
        data = result.structured_content
        if isinstance(data, dict) and "result" in data and len(data) == 1:
            data = data["result"]
    else:
        texts = [c.text for c in result.content if isinstance(c, TextContent) and c.text.strip()]
        # MCP Toolbox：每行一个文本块（JSON 对象）；也兼容单个文本块中的 JSON 数组
        data = texts[0] if len(texts) == 1 else [json.loads(t) for t in texts]
    if isinstance(data, str):
        data = json.loads(data)
    if isinstance(data, dict) and "columns" not in data:
        data = [data]
    if isinstance(data, dict):
        return Rows.model_validate(data)
    if isinstance(data, list):
        records: list[dict[str, Any]] = [r for r in data if isinstance(r, dict)]
        columns = list(records[0].keys()) if records else []
        return Rows(columns=columns, rows=[[r.get(c) for c in columns] for r in records])
    raise ValueError("无法解析的工具结果")


class McpClient:
    def __init__(
        self,
        *,
        url: str,
        exchanger: TokenExchanger,
        audience: str,
        timeout_seconds: float = 30,
    ) -> None:
        self.url = url
        self.exchanger = exchanger
        self.audience = audience
        self.timeout = timeout_seconds

    async def call_tool(
        self, ctx: RequestContext, name: str, arguments: dict[str, Any]
    ) -> CallToolResult:
        with tracer.start_as_current_span(f"mcp.call_tool {name}") as span:
            span.set_attribute("mcp.tool.name", name)
            token = await self.exchanger.exchange(ctx.token, self.audience)
            headers = telemetry.inject_headers({"Authorization": f"Bearer {token}"})
            try:
                async with (
                    httpx2.AsyncClient(headers=dict(headers), timeout=self.timeout) as http,
                    Client(streamable_http_client(self.url, http_client=http)) as client,
                ):
                    result = await client.call_tool(name, arguments)
            except ContextureError:
                raise
            except Exception as exc:
                raise UpstreamUnavailable(
                    "AI 网关不可用", details={"upstream": "ai-gateway", "tool": name}
                ) from exc
            if result.is_error:
                raise UpstreamUnavailable("工具执行失败", details={"tool": name})
            return result

    async def call_rows(self, ctx: RequestContext, name: str, arguments: dict[str, Any]) -> Rows:
        result = await self.call_tool(ctx, name, arguments)
        try:
            return _rows_from_result(result)
        except ValueError as exc:
            raise UpstreamUnavailable("工具结果格式不符", details={"tool": name}) from exc

    async def list_objects(self, ctx: RequestContext, *, type_key: str, limit: int = 20) -> Rows:
        if not 1 <= limit <= MAX_LIMIT:
            raise ValueError(f"limit 须在 1–{MAX_LIMIT} 之间，实际为 {limit}")
        return await self.call_rows(ctx, "list_objects", {"type_key": type_key, "limit": limit})

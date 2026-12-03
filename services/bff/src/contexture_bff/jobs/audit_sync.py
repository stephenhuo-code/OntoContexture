"""审计同步作业（007 T075，contracts/audit-to-om.md）：网关访问日志 → OM ``mcpExecution``。

网关访问日志（OpenSearch ``ctx-logs``）是审计正本，OM 中的记录是治理视图。每分钟运行一次：
登记 Toolbox 为 ``mcpServer``（幂等）→ 读取 [游标 - 5 分钟, 现在 - 30 秒] 的 toolbox 调用 →
按 ``audit_key`` 查重后写入。日志后端或 OM 不可用时以非零退出，下一轮自动重放。
"""

import json
import logging
import os
import sys
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

log = logging.getLogger("contexture_bff.audit_sync")
SERVICE = "contexture-ai-gateway"
SERVER = "mcp-toolbox"
MAX_ARGUMENTS = 2000
LOOKBACK = timedelta(minutes=5)
SETTLE = timedelta(seconds=30)


def _ts(value: str) -> int:
    return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() * 1000)


def audit_key(row: dict[str, Any]) -> str:
    return f"{row.get('trace.id', '')}:{row.get('time', '')}:{row.get('audit.mcp.tool', '')}"


def parse_rows(hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """日志后端中网关访问日志是 body 里的 JSON 字符串（E8 实测）；只取 toolbox 的 tools/call。"""
    rows: list[dict[str, Any]] = []
    for hit in hits:
        body = hit.get("_source", {}).get("body")
        if not isinstance(body, str):
            continue
        try:
            row = json.loads(body)
        except ValueError:
            continue
        if row.get("mcp.method.name") == "tools/call" and row.get("mcp.target") == "toolbox":
            rows.append(row)
    return rows


def to_execution(row: dict[str, Any], *, server_id: str, environment: str) -> dict[str, Any]:
    ts = _ts(row["time"])
    ok = 200 <= int(row.get("http.status", 500)) < 300 and not row.get("error")
    trace = str(row.get("trace.id", ""))
    arguments = row.get("audit.mcp.arguments", "")
    text = arguments if isinstance(arguments, str) else json.dumps(arguments, ensure_ascii=False)
    execution: dict[str, Any] = {
        "server": {"id": server_id, "type": "mcpServer"},
        "serverId": server_id,
        "timestamp": ts,
        "status": "Success" if ok else "Failed",
        "executedBy": f"{row.get('audit.user')}（{row.get('audit.sub')}）/ {row.get('audit.azp')}",
        "environment": environment,
        "sessionId": trace,
        # OM 2.0.3：toolCalls[].tool 是实体引用（工具不是实体，不填），parameters 为对象
        "toolCalls": [
            {
                "parameters": {
                    "toolName": row.get("audit.mcp.tool"),
                    "arguments": text[:MAX_ARGUMENTS],
                },
                "success": ok,
                "timestamp": ts,
            }
        ],
        "metadata": {
            "audit_key": audit_key(row),
            "trace_id": trace,
            "tenant": row.get("audit.tenant"),
        },
    }
    if not ok:
        execution["errorMessage"] = str(row.get("error") or f"HTTP {row.get('http.status')}")
    rows = row.get("audit.mcp.rows")
    if isinstance(rows, int):
        execution["dataAccessed"] = [{"accessType": "Read", "recordCount": rows}]
    return execution


class AuditSync:
    def __init__(
        self, *, om: httpx.Client, logs: httpx.Client, toolbox: httpx.Client, environment: str
    ) -> None:
        self.om = om
        self.logs = logs
        self.toolbox = toolbox
        self.environment = environment
        self.server_id: str | None = None

    def register(self) -> str:
        r = self.om.put(
            "/services/mcpServices",
            json={
                "name": SERVICE,
                "serviceType": "Mcp",
                "connection": {
                    "config": {"type": "Mcp", "discoveryMethod": "DirectConnection", "servers": []}
                },
            },
        )
        r.raise_for_status()
        listed = self.toolbox.post(
            "/mcp",
            headers={"Accept": "application/json, text/event-stream", "Host": "mcp-toolbox"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        )
        listed.raise_for_status()
        tools = [
            {
                "name": t["name"],
                "description": t.get("description", ""),
                "riskLevel": "High" if t["name"].endswith("_sql") else "Medium",
            }
            for t in listed.json()["result"]["tools"]
        ]
        server = self.om.put(
            "/mcpServers",
            json={
                "name": SERVER,
                "service": SERVICE,
                "serverType": "Database",
                "transportType": "StreamableHTTP",
                "developmentStage": "Production",
                "tools": tools,
            },
        )
        server.raise_for_status()
        self.server_id = str(server.json()["id"])
        return self.server_id

    def _existing(self, server_id: str, start: int, end: int) -> set[str]:
        r = self.om.get(
            "/mcpExecutions",
            params={"serverId": server_id, "startTs": start, "endTs": end, "limit": 1000},
        )
        r.raise_for_status()
        return {str((e.get("metadata") or {}).get("audit_key")) for e in r.json().get("data", [])}

    def run_once(self, now: datetime) -> int:
        server_id = self.server_id or self.register()
        end = now - SETTLE
        start = end - LOOKBACK
        query = {
            "size": 1000,
            "sort": [{"@timestamp": "asc"}],
            "query": {
                "bool": {
                    "filter": [
                        {
                            "range": {
                                "@timestamp": {"gte": start.isoformat(), "lte": end.isoformat()}
                            }
                        },
                        {"query_string": {"query": '"tools/call" AND toolbox'}},
                    ]
                }
            },
        }
        r = self.logs.post("/ctx-logs*/_search", json=query)
        r.raise_for_status()
        rows = parse_rows(r.json()["hits"]["hits"])
        if not rows:
            return 0
        seen = self._existing(
            server_id, _ts(start.isoformat()) - 60_000, _ts(end.isoformat()) + 60_000
        )
        written = 0
        for row in rows:
            if audit_key(row) in seen:
                continue
            post = self.om.post(
                "/mcpExecutions",
                json=to_execution(row, server_id=server_id, environment=self.environment),
            )
            post.raise_for_status()
            seen.add(audit_key(row))
            written += 1
        return written


def main() -> int:  # pragma: no cover - 由 CronJob 运行，集成测试覆盖
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    from pathlib import Path

    token = Path(os.environ["CTX_OM_TOKEN_FILE"]).read_text(encoding="utf-8").strip()
    sync = AuditSync(
        om=httpx.Client(
            base_url=f"{os.environ['CTX_OM_URL']}/api/v1",
            headers={"Authorization": f"Bearer {token}"},
            timeout=30,
        ),
        logs=httpx.Client(base_url=os.environ["CTX_OPENSEARCH_URL"], timeout=30),
        toolbox=httpx.Client(base_url=os.environ["CTX_TOOLBOX_URL"], timeout=30),
        environment=os.environ.get("CTX_AUDIT_ENVIRONMENT", "Testing"),
    )
    try:
        written = sync.run_once(datetime.now(UTC))
    except httpx.HTTPError as exc:
        log.error(
            json.dumps(
                {
                    "event": "audit_sync_failed",
                    "error": type(exc).__name__,
                    "detail": str(exc)[:300],
                }
            )
        )
        return 1
    log.info(json.dumps({"event": "audit_sync_done", "written": written}))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

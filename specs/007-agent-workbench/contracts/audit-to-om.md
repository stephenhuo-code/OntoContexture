# 契约：网关审计同步到 OM（`mcpExecution`）与 Toolbox 登记

依据：clarify Q2、research R10；OM 2.0.3 `mcpExecution.json`、`createMcpServer.json`、`McpExecutionResource.java`。

## 1. 登记（作业启动时幂等执行）

1. `PUT /api/v1/services/mcpServices`：`{name: "contexture-ai-gateway", serviceType: "Mcp", connection: {config: {type: "Mcp", discoveryMethod: "DirectConnection", servers: []}}}`
2. `PUT /api/v1/mcpServers`：
   - 字段：`name: "mcp-toolbox"`、`service: "contexture-ai-gateway"`、`serverType: "Database"`、`transportType: "StreamableHTTP"`、`developmentStage: "Production"`、`owners`（负责人）；
   - `tools`：来自 Toolbox `tools/list`（name、description、inputSchema；`riskLevel` 写为 Medium，`doris_*_sql` 写为 High）。
3. OM 内置 MCP 不登记（它本身就是 OM）。

## 2. 审计行 → `mcpExecution`

网关日志在 OpenSearch `ctx-logs` 中是 `body` 里的 JSON 字符串，作业先解析 `body`，再按 `mcp.method.name = tools/call` 与 `mcp.target = toolbox` 过滤（E8 实测）。

| 网关访问日志字段 | `mcpExecution` 字段（OM 2.0.3 实际 schema，E8 实测） |
| --- | --- |
| `time` | `timestamp`（毫秒）；`toolCalls[0].timestamp` |
| `gen_ai.tool.name` / `audit.mcp.tool` | `toolCalls[0].parameters.toolName`（`toolCalls[].tool` 是实体引用，工具不是实体，不填） |
| `audit.mcp.arguments` | `toolCalls[0].parameters.arguments`；SQL 原文截断到 2000 字符 |
| `http.status` / `error` | `status`（Success、Failed、Timeout），`errorMessage`；`toolCalls[0].success` |
| `audit.mcp.rows` | `dataAccessed[0].recordCount`，`accessType: Read` |
| `audit.user` + `audit.sub` + `audit.azp` | `executedBy`：`"<user>（<sub>）/ <azp>"` |
| `audit.tenant` | `metadata.tenant`（`environment` 是枚举 Development / Testing / Staging / Production，按部署环境填写） |
| `trace.id` | `sessionId` 与 `metadata.trace_id` |
| 调用序号 | `metadata.audit_key = <trace_id>:<序号>`（幂等键） |
| — | `server` / `serverId`：`mcp-toolbox` 的引用 |

查重方式：`GET /api/v1/mcpExecutions?serverId=…&startTs=…&endTs=…`，在客户端比对 `metadata.audit_key`。

- 只同步发往 `toolbox` 后端的调用，OM 后端的调用不同步。
- 同步作业以专用服务账号调用 OM。该账号只被授予 `mcpExecution` 的 Create 与 `mcpServer` 的 Create / Edit 权限。

## 3. 行为

- 每分钟运行一次。读取的时间窗口是 `[游标 - 5 分钟, 现在 - 30 秒]`，游标取 OM 中该 server 最新记录的 `timestamp`。写入前按 `audit_key` 查重。
- 日志后端或 OM 不可用时：作业以非零退出，并输出结构化告警日志；下一轮自动重放，不丢记录（以网关日志的保留期为界）。
- 网关访问日志始终是审计正本；OM 中的记录是治理视图。

## 4. 测试

- 单元测试：日志行 → `mcpExecution` 的映射，以及幂等键。
- 集成测试（cluster 标记）：发起一次取数后 2 分钟内，OM 中能按 trace_id 查到该记录；作业重复运行不产生重复记录。

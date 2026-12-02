# 契约：Agent 取数工具、按角色授权与限制

依据：spec FR-032～FR-041、clarify Q1 / Q4 / Q5、research R9、R11；`deploy/components/ai-gateway/config/config.yaml`、`deploy/components/mcp-toolbox/config/tools.yaml`。

## 1. 数据源（MCP Toolbox `sources`）

| 名称 | 类型 | 连接 | 账号（Secret） | 可见范围 |
| --- | --- | --- | --- | --- |
| `ctx-doris` | mysql（Doris FE 9030） | `doris-fe-service.contexture` | `ctx_reader`（已有） | `ctx_<tenant>` |
| `ctx-doris-dw` | mysql（Doris FE 9030） | 同上 | `mock-dw-reader`（已有 Secret） | `mock_dw` |
| `mock-mes` | mysql | `mock-mes.mock-sources:3306` | 新建只读查询账号 `mes_agent_ro`（只授 SELECT） | MES 业务库 |
| `mock-qms` | postgres | `mock-qms-rw.mock-sources:5432`（E7 核实服务名） | 新建只读账号 `qms_agent_ro` | QMS 业务库 |

各账号的限制（30 秒 / 1000 行，research R9）：

- **MES**：`max_execution_time=30000`；
- **QMS**：`statement_timeout='30s'`、`default_transaction_read_only=on`；
- **Doris**：用户属性 `query_timeout=30`、`sql_select_limit=1001`。

## 2. 工具（全部为只读 SQL，负责人 2026-12-02 决定不做预定义查询）

| 工具名 | 类型 | 数据源 | 参数 | 说明 |
| --- | --- | --- | --- | --- |
| `list_objects` | mysql-sql（已有） | ctx-doris | type_key、limit | 001 已有，保留 |
| `doris_ctx_sql` | mysql-execute-sql | ctx-doris | `sql`（单条只读语句） | 可见范围：`ctx_<tenant>` |
| `doris_dw_sql` | mysql-execute-sql | ctx-doris-dw | `sql` | 可见范围：`mock_dw` |
| `mes_sql` | mysql-execute-sql | mock-mes | `sql` | 可见范围：MES 业务表（`mes_agent_ro` 的 SELECT 授权） |
| `qms_sql` | postgres-execute-sql | mock-qms | `sql` | 可见范围：QMS 业务表（`qms_agent_ro` 的 SELECT 授权） |

- 所有工具的说明中都写明：只读、30 秒、1000 行、单条语句。
- **行数上限**：
  - MySQL 与 Doris 用会话变量 `sql_select_limit=1001`；
  - PostgreSQL 没有对应变量，需在 E7 核实 Toolbox `postgres-execute-sql` 有无行数上限；没有时报负责人，在扩展或补丁、只读视图包装之间选择。
- 预定义查询（参数化、按列裁剪）留给后续 OM 治理特性。

## 3. OM 内置 MCP（网关第二后端 `om`）

- 后端地址：`http://openmetadata.contexture:8585/mcp`。E4 实测令牌是否需要换成 OM 受众。
- 网关只放行这些工具：`search_metadata`、`semantic_search`、`get_entity_details`、`get_entity_lineage`、`get_user_context`。
- 以下工具一律拒绝，不论角色：`create_entity`、`patch_entity`、`create_lineage`、`create_test_case`、`describe_entity_type`、`root_cause_analysis`、`get_test_definitions`、`company_context`、`find_context`、`get_persona_context`。

## 4. 网关 `mcpAuthorization`（角色 → 工具，负责人 2026-12-02 确认）

| 角色 | 可用工具 |
| --- | --- |
| `ai-engineer` | OM 只读工具；`list_objects`、`doris_ctx_sql`、`doris_dw_sql`、`mes_sql` |
| `admin` | `ai-engineer` 的全部工具，加 `qms_sql` |
| `business-user` | 无（不能使用织境 Web） |

另有两条要求：

- 令牌的 `azp` 必须等于 `contexture-agent-default`，或其他已登记的 Agent 客户端。
- 受众必须是 `contexture-ai-gateway`。

规则写成 CEL，放在 `deploy/components/ai-gateway/config/config.yaml`。测试扩展 `deploy/components/ai-gateway/tests/test_policies.py`，按「角色 × 工具」矩阵逐项断言。

## 5. 返回与截断

- Toolbox 每返回一行，就是一个文本块（JSON 对象，见 F2）。
- 返回行数大于 1000 时视为已截断：结果组件只显示前 1000 行，并带 `truncated: true`。
- 超时、语法错误、权限拒绝都原样返回数据库或网关的错误，助手按 FR-039 显示。

## 6. 契约测试

- `deploy/components/mcp-toolbox/tests/`：每个工具一条真实数据库调用（cluster 标记）。
- 写语句（INSERT / UPDATE / DELETE / DDL）经任一 `*_sql` 工具执行，必须失败。
- 超过 30 秒的查询必须被取消。
- 取数结果与只读账号直接执行同一语句的结果一致（SC-010）。

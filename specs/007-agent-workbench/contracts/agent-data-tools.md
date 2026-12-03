# 契约：Agent 取数工具、按角色授权与限制

依据：spec FR-032～FR-041、clarify Q1 / Q4 / Q5、research R9、R11；宪法 v2.5.0 原则 VIII。

## 0. 配置分层（宪法 VIII）

| 层 | 位置 | 内容 | 是否随产品交付 |
| --- | --- | --- | --- |
| 平台默认 | `deploy/components/mcp-toolbox/config/tools.yaml`、`deploy/components/ai-gateway/config/config.yaml` | `ctx-doris` 数据源，`doris_ctx_sql`；OM 后端及其只读工具放行与写工具拒绝；`azp` / 受众校验；平台工具的角色规则 | 是 |
| 测试环境 | `testdata/deploy/agent-data/`（新增；由 `make mock-data` / `make cloud-mock-data` 下发） | `ctx-doris-dw`、`mock-mes`、`mock-qms` 数据源，`doris_dw_sql`、`mes_sql`、`qms_sql`，以及这三个工具的角色规则；`list_objects` 工具定义（其 `type_key` 的 `allowedValues: [equipment]` 是测试数据的对象类型，负责人 2026-12-03 决定移入） | 否 |
| 客户环境 | 客户部署时提供，与测试环境同一格式 | 客户业务库的数据源、工具与角色规则 | 由客户配置 |

- 平台默认配置 MUST NOT 出现测试库的名称、地址、账号或表名；契约测试断言这一点。
- 叠加方式（E7 实测）：
  - Toolbox 1.14.0 用 `--configs <默认>,<环境>` 原生合并加载；只给默认文件时只有平台工具。
  - agentgateway 只读一个配置文件，环境规则在部署时追加到 `mcpAuthorization.rules` 列表末尾（规则之间是“任一满足即放行”）。

## 1. 数据源（MCP Toolbox `sources`）

| 名称 | 类型 | 连接 | 账号（Secret） | 可见范围 |
| --- | --- | --- | --- | --- |
| `ctx-doris` | mysql（Doris FE 9030） | `doris-fe-service.contexture` | `ctx_reader`（已有） | `ctx_<tenant>`（平台默认） |
| `ctx-doris-dw` | mysql（Doris FE 9030） | 同上 | `mock-dw-reader`（已有 Secret） | `mock_dw`（测试环境） |
| `mock-mes` | mysql | `mock-mes.mock-sources:3306` | 新建只读查询账号 `mes_agent_ro`（只授 SELECT） | MES 业务库（测试环境） |
| `mock-qms` | postgres | `mock-qms-rw.mock-sources:5432`（E7 已核实） | 新建只读账号 `qms_agent_ro` | QMS 业务库（测试环境） |

限制（E7 实测）：

- **超时与只读**：以数据源的 `queryParams` 设为会话变量，不改数据库账号。
  - MES：`max_execution_time=30000`；
  - QMS：`statement_timeout=30000`、`default_transaction_read_only=on`；
  - Doris：`query_timeout=30`。
  - 实测都在 30 秒取消，写操作全部失败。
- **行数**（负责人 2026-12-03 决定，不用包装模板工具）：见第 2 节“行数上限”。
- **QMS 服务名**：`mock-qms-ro` 没有端点（单实例集群），使用 `mock-qms-rw` 加只读事务。

## 2. 工具（全部为只读 SQL，负责人 2026-12-02 决定不做预定义查询）

| 工具名 | 类型 | 数据源 | 参数 | 说明 |
| --- | --- | --- | --- | --- |
| `list_objects` | mysql-sql（已有） | ctx-doris | type_key、limit | 001 已有；工具定义移入测试环境配置（`allowedValues` 是测试数据的对象类型，宪法 VIII），平台默认不含 |
| `doris_ctx_sql` | mysql-execute-sql | ctx-doris | `sql`（单条只读语句） | 可见范围：`ctx_<tenant>` |
| `doris_dw_sql` | mysql-execute-sql | ctx-doris-dw | `sql` | 可见范围：`mock_dw` |
| `mes_sql` | mysql-execute-sql | mock-mes | `sql` | 可见范围：MES 业务表（`mes_agent_ro` 的 SELECT 授权） |
| `qms_sql` | postgres-execute-sql | mock-qms | `sql` | 可见范围：QMS 业务表（`qms_agent_ro` 的 SELECT 授权） |

- 所有工具的说明中都写明：只读、30 秒、1000 行、单条语句。
- **行数上限（负责人 2026-12-03 决定）**：
  - 各 `*_sql` 工具保持 `*-execute-sql`，不改为子查询包装模板工具；Agent 可执行 `SHOW` / `DESCRIBE`。
  - 查询没写 LIMIT 时，MySQL / Doris 由会话变量 `sql_select_limit=1001` 兜底；Agent 自己写了 LIMIT 时按其 LIMIT 执行（E7 实测会绕过会话变量，负责人接受）。
  - PostgreSQL 没有对应会话变量；工具说明要求 Agent 写 LIMIT（不超过 1000）。
  - 结果超过 1000 行时，结果组件只显示前 1000 行并标记“已达行数上限”（FR-036）。
  - 不采用的方案：子查询包装模板工具（E7 实测可严格限行，但不能执行 `SHOW` / `DESCRIBE`，负责人不采用）；只读视图包装，需逐表维护，违反宪法 VIII；改 Toolbox 源码，属于补丁。
- 预定义查询（参数化、按列裁剪）留给后续 OM 治理特性。

## 3. OM 内置 MCP（网关独立路由 `/om-mcp`，T042 实现）

- 后端地址：`http://openmetadata:8585/mcp`（chart 值 `omMcpUrl`）；路由只在集群内，不挂入口。
- E4 / E7 实测：OM 接受受众为 `contexture-ai-gateway` 的委托令牌，并以其中的用户执行。后端配置 `backendAuth: {passthrough: {}}` 透传令牌即可，不需要换受众。
- **实现调整（2026-12-03）**：不与 Toolbox 挂在同一路由。同一路由挂多个后端时工具名带后端前缀（`om_search_metadata`、`toolbox_list_objects`），会改变 001 页面取数调用的 `list_objects` 名称；改为两条路由，工具名保持原样，规则按路由分开写。Agent 定义因此声明两个 MCP 服务器（`/mcp` 与 `/om-mcp`）。
- 没有规则放行的工具不会出现在 `tools/list` 中，调用时返回 “Unknown tool”。
- 所有规则同时校验 `jwt.azp`：Agent 工具只允许 `contexture-agent-default`；`list_objects` 另允许 `contexture-bff`（001 页面取数）。
- 模型入口 `/v1` 改为虚拟 key 认证（`apiKey`，Secret `agent-llm-key`），Agent 执行器不持有 Keycloak 令牌（E5、research R7）。

## 4. 网关 `mcpAuthorization`（角色 → 工具，负责人 2026-12-02 确认；测试环境的完整规则）

| 角色 | 可用工具 |
| --- | --- |
| `ai-engineer` | OM 只读工具；`list_objects`、`doris_ctx_sql`、`doris_dw_sql`、`mes_sql` |
| `admin` | `ai-engineer` 的全部工具，加 `qms_sql` |
| `business-user` | 无（不能使用织境 Web） |

另有两条要求：

- 令牌的 `azp` 必须等于 `contexture-agent-default`，或其他已登记的 Agent 客户端。
- 受众必须是 `contexture-ai-gateway`。

规则写成 CEL。平台工具（OM 只读工具、`list_objects`、`doris_ctx_sql`）的规则放在 `deploy/components/ai-gateway/config/config.yaml`，由 `deploy/components/ai-gateway/tests/test_policies.py` 断言；`doris_dw_sql`、`mes_sql`、`qms_sql` 的规则放在 `testdata/deploy/agent-data/`，「角色 × 工具」完整矩阵由 `testdata/tests/cluster/` 断言。

## 5. 返回与截断

- Toolbox 每返回一行，就是一个文本块（JSON 对象，见 F2）。
- 返回行数大于 1000 时视为已截断：结果组件只显示前 1000 行，并带 `truncated: true`。
- 超时、语法错误、权限拒绝都原样返回数据库或网关的错误，助手按 FR-039 显示。

## 6. 契约测试

- `deploy/components/mcp-toolbox/tests/`：平台工具一条真实数据库调用（cluster 标记）；默认配置中不含测试库的名称、地址或账号。
- `testdata/tests/cluster/`：测试环境的每个 `*_sql` 工具一条真实数据库调用（cluster 标记）。
- 写语句（INSERT / UPDATE / DELETE / DDL）经任一 `*_sql` 工具执行，必须失败。
- 超过 30 秒的查询必须被取消。
- 取数结果与只读账号直接执行同一语句的结果一致（SC-010）。

# 007 定稿前实验记录（E1–E8）

依据：spec FR-030 / SC-009，research.md §3，tasks.md T008–T017。

- **环境**：DOKS 云端开发环境，2026-12-03。
- **实验命名空间**：`agent-spike`；runner 在 `agent-spike-sandboxes`。
- **清单与脚本**：在 [`spike/`](spike/)，实验结束已删除对应资源（T017）。
- **规则**：凭证、令牌一律不写入本记录。
- **负责人决定（2026-12-03）**：云端环境没有可用的模型 key，实验先不用模型。凡需要模型真实回答的部分都记为未执行，并在下文注明。

| # | 主题 | 任务 | 结论 |
| --- | --- | --- | --- |
| E3 | 部署与云端沙箱 | T008 | pass（有 5 处偏差，均已用配置或扩展点解决） |
| E1 | 身份与授权 | T009 | pass（需实现 `mint_runner_token`） |
| E2 | 同会话与恢复 | T010 | pass（REST / SSE 层）；浏览器嵌入经正式 BFF 代理归 T059 / T064 |
| E4 | 委托凭证 | T011 | pass（补丁 21 行；主体令牌改为以 runner 令牌换取，见偏差） |
| E5 | 模型调用经网关 | T012 | 部分通过：虚拟 key 与执行器链路通过；真实模型回答 not_run（无 key） |
| E6 | 执行与分享边界 | T013 | pass（发现 2 处缺口，已用会话创建请求体检查补上） |
| E7 | 取数限制与配置分层 | T014 | pass（数据库会话变量限行不可靠，改用子查询包装，需负责人确认） |
| E8 | 审计同步到 OM | T015 | pass（字段映射按 OM 实际 schema 修正） |

所有 pass 项的最终回归（2026-12-03 01:30 UTC）：

| 脚本 | 结果 |
| --- | --- |
| `tests/e1_auth.py` | 17/17 |
| `tests/e3_sandbox.py` | 4/4 |
| `tests/e6_boundaries.py` | 32/32 |
| `tests/e2_session.py` | 9/9 |
| `tests/e7_roles.py` | 9/9 |
| `tests/e7_wrapped.py` | 13/13 |
| `tests/e8_audit.py` | 6/6 |

## 实验所用镜像与原型

- **server 镜像**：`registry.digitalocean.com/contexture/omnigent-server:v0.18.0-ctx.0-spike007`。
  - 由 T002 的 `third_party/omnigent/build/build-images.sh` 构建，这次构建同时验证了该脚本。
  - 底座是官方 `omnigent-server-kubernetes:v0.18.0`，按摘要锁定，叠加了 ctx 源码与 `extensions/omnigent-plugins`。
- **host 镜像**：`…/omnigent-host:v0.18.0-ctx.0-spike007`，包含实验补丁。
- **实验层**：`…-spike007-mcp-2`，在 host 镜像上加装原型请求头提供器。
- **原型代码**（非生产代码，只用于证明可行性）：
  - [`spike/proto/ctx_spike_launcher.py`](spike/proto/ctx_spike_launcher.py)：自有启动模块、`KeycloakAuthProvider`、拒绝中间件；
  - [`spike/proto/ctx_spike_mcp`](spike/proto/ctx_spike_mcp)：MCP 请求头提供器；
  - [`spike/proto/bff_stub.py`](spike/proto/bff_stub.py)：BFF 主体令牌接口的实验桩。
- **补丁**：在子仓库的本地分支 `spike/007-mcp-header-provider` 上，提交 `3880af6`，未推送远端。正式补丁按 T035 / T036 在 `ctx/v0.18.0` 上重做并登记。

## E3 部署与云端沙箱（T008）

- **输入**：
  - Omnigent server 一个副本，PostgreSQL 为实验用实例；
  - `sandbox: {provider: kubernetes}`，runner 命名空间 `agent-spike-sandboxes`（PSS restricted）；
  - 官方 RBAC：Role 只能管理 Job / Pod / Secret，并跨命名空间绑定到 server 的 ServiceAccount；
  - 预登记 Agent `genius`（`OMNIGENT_BUILTIN_AGENT_DIRS`），只有网关 MCP 工具，没有 `terminals:`，没有 `os_env`。
- **命令**：`spike/up.sh`，然后 `spike/run.sh tests/e3_sandbox.py`。
- **输出**：
  - **runner 启动**：托管会话发出第一条消息后，在 `agent-spike-sandboxes` 中创建 Job 和 Pod，runner 回连并绑定会话。
    - 冷启动约 102 秒，其中拉取 1.75 GB 的 host 镜像用了 76 秒；
    - 节点已缓存镜像时约 23–31 秒。
  - **Pod 安全**：
    - `runAsNonRoot`，uid 1000660000，`seccompProfile: RuntimeDefault`，`drop: [ALL]`，禁止特权提升；
    - `automountServiceAccountToken: false`，ServiceAccount 为 `omnigent-runner`（无权限）；
    - 带 `omnigent.ai/agent: genius` 标签。
  - **NetworkPolicy**（DOKS 使用 Cilium，策略生效）：runner 只能访问 DNS、Omnigent server、AI 网关、BFF 主体令牌接口（实验桩）和 Keycloak。OM、Toolbox、MES、BFF 主端口和公网都被阻断（见 `spike/` 的出站核对）。
- **结论**：pass。
- **偏差与处理**（全部已在实验中解决，需写入实现）：
  1. **主机回调路径**：拒绝清单中的 `/v1/hosts*` 拦住了托管主机自己的回调（`/v1/hosts/{id}/tunnel`、`/v1/hosts/{id}/credentials/{provider}`）。
     - 改为：带 `X-Omnigent-Host-Token` 头的这两类路径放行，令牌由 Omnigent 校验；伪造令牌返回 404。
     - BFF 必须从浏览器请求中剥离该头。
  2. **runner 回调认证**：自定义 AuthProvider 不签发 runner 令牌时，runner 的 HTTP 回调（取 Agent 定义、历史）全部 401。
     - 需实现官方扩展点 `AuthProvider.mint_runner_token`：签发短期令牌，HS256，密钥只在 server，`iss` / `aud` 为 `contexture-omnigent-runner`；`get_user_id` 同时接受这种令牌。
  3. **runner 环境变量**：host 只把允许清单中的环境变量传给 runner。Agent 定义中 `${VAR}` 用到的变量，要放进 `omnigent-creds`，并列入 `OMNIGENT_RUNNER_ENV_PASSTHROUGH`（配置项）。
  4. **私有镜像拉取**：kubernetes 提供方不支持配置镜像拉取凭证（v0.18.0）。改为在 runner 的 ServiceAccount 上设置 `imagePullSecrets`。
  5. **runner 自动创建终端**：runner 会为会话自动创建一个 REPL 终端（`terminal_tui_main`），即使 Agent 没有声明 `terminals:`。
     - 终端接口已由拒绝中间件 403；
     - 终端进程存在于沙箱内，但只能访问上述放行地址。
     - 是否需要彻底关闭，列为后续评估项（012 沙箱加固）。

## E1 身份与授权（T009）

- **输入**：
  - 自有启动模块：复用官方 `entrypoint.py` 的装配，替换 `create_auth_provider`，并在外层包一层 ASGI 拒绝中间件；
  - `KeycloakAuthProvider` 只认 `Authorization: Bearer` 中的 RS256 签名令牌（受众 `contexture-omnigent`，签发方为 Keycloak 公网地址）。
- **命令**：`spike/run.sh tests/e1_auth.py`。
- **输出**：17/17。
  - `/v1/me` 识别为 engineer1 的 `sub`；
  - 以下情况都返回 401：无令牌、伪造 `X-Forwarded-Email`、签名无效、受众不符、HS256 自签（算法混淆）、令牌过期；
  - `single_user=False`，`sharing_mode=off`；
  - admin1 看不到 engineer1 的会话：读取、条目、发送都返回 404。
- **结论**：pass。
- **偏差**：
  - 官方启动器写死了 `create_auth_provider()`。实验中用替换模块属性的方式注入，生产按 T029 复刻装配，不依赖替换。
  - `mint_runner_token` 必须实现，见 E3 偏差 2。

## E2 同会话与恢复（T010）

- **输入**：
  - 两个客户端（模拟助手与工作台）以同一用户操作同一托管会话；
  - 原始 REST 调用：`POST /v1/sessions`、`POST /v1/sessions/{id}/events`，SSE `GET …/stream`，`GET …/items`。
- **命令**：`spike/run.sh tests/e2_session.py`。
- **输出**：9/9。
  - 流 A 收到两个客户端发出的消息；用户消息的条目 ID 在 `session.input.consumed.data.item_id` 中；
  - 新订阅只推送实时事件，不回放历史；
  - “先订阅、再读快照、按条目 ID 去重”后没有重复，也没有快照中不存在的条目；
  - `interrupt` 返回 202，并收到 `session.interrupted`，该轮停止。
- **结论**：pass（REST / SSE 层）。
- **未执行**：
  - 浏览器内 OmnigentApp 嵌入经织境代理打开同一会话：需要 T060 的 BFF 代理与嵌入产物，归 T059 / T064 的集成与 e2e 测试。004 已验证嵌入接缝（fetcher / WebSocket）。
  - 切换用户后清空缓存属于前端行为，归 T078。
  - 模型真实回答之后的流事件（`response.output_text.delta` 等）没有覆盖，因为没有模型 key。

## E4 委托凭证（T011）

- **补丁**：`omnigent/tools/mcp.py` 新增 21 行，提交 `3880af6`。
  - `_resolve_http_headers` 加载 entry point 组 `omnigent.mcp_header_providers` 中的提供器；
  - 提供器的返回值用 `setdefault` 合并，Agent 定义中显式写的头优先；
  - 没有安装提供器时，行为与上游一致。
- **链路（实测）**：
  1. 连接建立在 runner 内；工具调用的策略评估在 server（`/v1/sessions/{id}/mcp`），执行仍在 runner。
  2. 提供器取得 runner 的服务端令牌（Omnigent 为会话所有者签发，`sub` 为用户）。
  3. 用这个令牌调用 BFF 主体令牌接口（实验桩）。BFF 拿它调用 Omnigent `GET /v1/me` 核验，得到会话所有者，再返回该用户的主体令牌。
  4. 提供器以 Agent 客户端做标准令牌交换，得到受众为 `contexture-ai-gateway` 的令牌，然后连接网关。
- **输出**：
  - runner 日志：`delegated token issued for gateway MCP`，`runner mcp connected … tools=1`；
  - 网关访问日志：`audit.sub` 与 `audit.user` 为 engineer1，`audit.azp` 为 Agent 客户端，`trace.id` 存在；
  - 经 server 的会话 MCP 代理调用 `list_objects` 成功，返回 Doris 本体实例；
  - OM 内置 MCP 接受这个令牌（受众为网关），`initialize`、`tools/list`、`search_metadata` 都以 engineer1 身份执行，网关透传即可，不需要改写受众；
  - 模拟用户退出后，新连接的提供器抛出 `auth.session_expired`，网关工具在该轮不可用。
- **结论**：pass。
- **偏差与处理**：
  1. **主体令牌接口的调用方认证（安全改进）**：原设计是 Agent 客户端凭证加 `user_sub`，这样能为任意用户换取令牌。改为以 runner 令牌换取：BFF 经 Omnigent `/v1/me` 核验，只能取得该会话所有者的令牌。需要修改 contracts/bff-agent.yaml 与 T037 / T038。
  2. **私有接口**：提供器通过 `omnigent.runner._entry._make_auth_token_factory` 取得 runner 令牌，这是私有接口。上游 issue 中一并请求公开“当前 runner 身份”，补丁登记里注明。
  3. **`${VAR}` 展开**：`tools.url` 与 `executor.model` 中的 `${VAR}` 不展开，`executor.auth.api_key` / `base_url` 会展开。网关地址等非密值直接写在 Agent 定义中，或在部署时渲染。
  4. **令牌有效期**：请求头在建立连接时解析一次。已建立的连接会沿用令牌，直到 Keycloak 访问令牌过期（默认 5 分钟），之后重连才重新取。退出后最迟一个令牌周期内失效；续期归 012。
  5. **阻塞调用**：提供器是同步函数，在事件循环中发出了阻塞的 HTTP 请求。生产实现要控制超时（10 秒），或在补丁中支持异步提供器。

## E5 模型调用经网关（T012）

- **输入**：
  - 实验网关的模型入口配置 agentgateway `apiKey` 认证（虚拟 key），服务商为 DeepSeek（`api.deepseek.com:443`），服务商 key 为占位值；
  - Agent：`harness: openai-agents`，`auth: {type: api_key, api_key: ${CTX_GATEWAY_LLM_KEY}, base_url: ${CTX_GATEWAY_LLM_URL}}`。
- **输出**：
  - 有效虚拟 key：网关放行，换成服务商 key 后转发，由 DeepSeek 返回 401（“api key … is invalid”），证明网关认证通过并替换了凭证；
  - 无效或缺失的虚拟 key：网关返回 401；
  - runner 执行器经网关 `/v1/chat/completions` 发出请求，同样由服务商返回 401。
- **结论**：部分通过。真实模型回答 not_run（没有模型 key，负责人决定）。
- **偏差与处理**：
  1. **接口不兼容**：`openai-agents` 默认使用 Responses API（`/v1/responses`），网关把它当作 Chat Completions 解析，返回 400。需设置 `HARNESS_OPENAI_AGENTS_USE_RESPONSES=false`（配置项）。
  2. **虚拟 key 的位置**：虚拟 key 放在 runner 的 `omnigent-creds` 中，server 创建会话时也要能解析同名变量（会校验）。生产中两处都引用同一 Secret。
  3. **区分调用方**：网关访问日志按虚拟 key 区分调用方的字段（`apiKey` 元数据）尚未配置。有 key 后补测。

## E6 执行与分享边界（T013）

- **命令**：`spike/run.sh tests/e6_boundaries.py`。
- **输出**：32/32。
  - **拒绝**（403 `agent.capability_not_enabled`）：终端（含 `terminal_tui_main`）、environments / shell、files、github、scheduled-tasks、hosts（含 filesystem、mcp-servers）、permissions / owner、sharing、切换 Agent、修改 Agent 的 MCP、用户令牌访问会话 MCP 代理、fork、switch-agent、上传 Agent；
  - **放行**：会话、条目、Agent 列表、`/v1/me`；
  - 伪造主机令牌访问主机回调，由 Omnigent 拒绝；
  - `sharing_mode=off`。
- **结论**：pass。
- **偏差与处理**（发现的缺口已补上）：
  1. **上游内置 Agent 无法关闭**：上游会登记 16 个内置 Agent（`claude-native-ui` 等，含终端能力），没有关闭配置；直接以这些 Agent 创建会话会成功。
     - 拒绝中间件增加会话创建请求体检查：只允许 `genius`，只允许 `host_type: managed`，不允许 `host_id`、`workspace(s)`、`git`、`agent_bundle`、`initial_items`。之后均返回 403。
     - 工作台的 Agent 列表仍会显示这些 Agent。建议 BFF 代理过滤 `GET /v1/agents` 的响应（新增任务）。
  2. **托管会话可克隆外部仓库**：托管会话接受外部 git `workspace`，已由同一检查拒绝。
- **未执行**：经 BFF 代理的同一组请求，归 T057 / T060。

## E7 取数限制与配置分层（T014）

- **输入**：
  - 实验 Toolbox 1.14.0：`--configs default.yaml,testenv.yaml`；
  - 实验网关（agentgateway v1.6.0）：平台默认配置，部署时追加测试环境规则；
  - 使用已有的只读账号 `mes_meta_ro`、`qms_meta_ro`、`mock_dw_reader`、`ctx_reader`。
- **输出**：
  - **配置分层**：
    - Toolbox `--configs` 原生合并，两个文件共加载 4 个工具；只加载默认文件时只有 `doris_ctx_sql`；
    - 网关规则列表在部署时追加；默认文件中没有任何测试库名称。
  - **超时**：
    - Doris（`query_timeout=30`）与 PostgreSQL（`statement_timeout`）30.0 秒报错取消；
    - MySQL（`max_execution_time`）在 30.0 秒中断 `SLEEP`。
    - 限制都以 Toolbox 数据源的 `queryParams` 设为会话变量，不需要改数据库账号。
  - **只读**：4 个工具执行 CREATE / INSERT / UPDATE / DELETE / DROP 全部失败。PostgreSQL 由 `default_transaction_read_only=on` 与账号权限共同保证。多语句全部被拒（驱动不支持多语句，或预编译语句不允许多条）。
  - **行数上限**：
    - 不带 LIMIT 时，`sql_select_limit=1001` 生效；
    - Agent 自带 `LIMIT 5000` 时返回 5000 行，会话变量失效；
    - PostgreSQL 没有对应变量，返回 5000 行。
  - **子查询包装（只改配置）**：工具改为 Toolbox 模板工具 `SELECT * FROM ({{.sql}}) AS ctx_q LIMIT 1001`（mysql-sql / postgres-sql）。
    - 三个库在有无 LIMIT、ORDER BY 时都严格返回 1001 行；
    - 非 SELECT、SHOW、注入形式（`) ; DROP …`）全部失败；
    - 表结构可经 `information_schema` 查询。
  - **按角色授权**（`tests/e7_roles.py` 9/9）：
    - engineer1 看不到也调不了 QMS 工具，admin1 可以；
    - MES / Doris 两个角色都可用；
    - OM 只读工具经 `backendAuth: passthrough` 透传令牌后可用；
    - OM 写工具（`patch_entity`、`create_entity` 等）不在工具清单中，调用返回“Unknown tool”。
- **结论**：pass。
- **偏差与处理（需负责人确认）**：
  1. **行数上限的实现方式**：原方案用数据库会话变量限行，实测不可靠（MySQL / Doris 会被 Agent 自己写的 LIMIT 绕过，PostgreSQL 没有对应变量）。改用子查询包装的模板工具。
     - 好处：只改配置；同时把语句限定为单条 SELECT。
     - 代价：Agent 不能执行 `SHOW` / `DESCRIBE`，要改用 `information_schema`。
     - 工具语义从“只读 SQL”收窄为“只读 SELECT”。
  2. **QMS 服务名**：`mock-qms-ro` 没有端点（单实例集群），改用 `mock-qms-rw` 加只读事务。
  3. **工具命名**：网关多后端时工具名带后端前缀（`toolbox_mes_sql`、`om_search_metadata`），网关规则以 `mcp.tool.target` 加 `mcp.tool.name` 判断。

## E8 审计同步到 OM（T015）

- **命令**：`spike/run.sh tests/e8_audit.py`（实验以 admin1 令牌调用 OM；生产用专用服务账号，T075）。
- **输出**：
  - `PUT /api/v1/services/mcpServices`（`spike-007-ai-gateway`）与 `PUT /api/v1/mcpServers`（`spike-007-mcp-toolbox`，工具清单来自 Toolbox `tools/list`）均成功，重复执行返回 200，是幂等的；
  - 网关的 toolbox 调用审计行在 OpenSearch `ctx-logs` 中；
  - `POST /api/v1/mcpExecutions` 成功，`executedBy` 为“admin1（sub）/ spike-007-agent”；
  - 按 `serverId` 加时间窗能查到该记录，`audit_key` 一致；重复同步不产生重复记录。
  - 正式网关的审计行包含 `trace.id`、`audit.mcp.arguments`、`audit.mcp.rows`。
- **结论**：pass。
- **偏差与处理**（修正 contracts/audit-to-om.md）：
  1. **OpenSearch 中的格式**：网关日志在 OpenSearch 中是 `body` 里的 JSON 字符串，没有拆成字段。同步作业需要先解析 `body`。
  2. **OM 2.0.3 的实际 schema**：
     - `toolCalls[].tool` 是实体引用，工具不是实体，所以不填；`parameters` 为对象，填 `{toolName, arguments}`；
     - 补充 `success` 与 `timestamp`；
     - `environment` 是枚举（Development / Testing / Staging / Production），不能写租户 ID。租户 ID 放在 `metadata`。
  3. **查询方式**：`GET /api/v1/mcpExecutions` 按 `serverId` 与 `startTs` / `endTs` 查询，`audit_key` 在客户端比对。

## 其他发现

- **平台默认配置中有一处针对测试数据的内容**：`deploy/components/mcp-toolbox/config/tools.yaml` 中，已有工具 `list_objects` 的 `allowedValues: [equipment]` 写的是本体实例的具体类型名，与宪法 VIII 冲突。负责人 2026-12-03 决定移到测试环境配置（tasks T072）。
- **镜像体积**：host 镜像 1.75 GB，含官方 harness CLI。首个会话冷启动受镜像拉取影响。可选用官方 warm-pool，或精简 host 镜像（012）。

## v0.24.0 回归（2026-12-03，负责人决定升级）

- **输入**：
  - 上游 v0.24.0，提交 `0814a55`；官方镜像按摘要锁定（见 `third_party/omnigent/build/build-images.sh`）；
  - 本地发布分支 `ctx/v0.24.0`（无补丁）。实验补丁在本地分支 `spike/007-mcp-header-provider-0.24`，从 `3880af6` 原样拣选，提交 `24d9228`；
  - 镜像 `…/omnigent-server:v0.24.0-ctx.0-spike007`、`…/omnigent-host:v0.24.0-ctx.0-spike007-mcp-1`，回归后已删除；
  - 扩展包依赖锁升级到 omnigent 0.24.0（插件环境 mcp 1.30.0，根 workspace 仍为 2.3.0）。
- **结果**（最终一轮）：

  | 脚本 | 结果 |
  | --- | --- |
  | `e1_auth` | 17/17 |
  | `e3_sandbox` | 6/6（新增两项：用户消息已交付、没有启动失败条目） |
  | `e6_boundaries` | 62/62（新增 v0.24 能力族抽样、会话创建新字段、事件类型） |
  | `e2_session` | 9/9 |
  | `e4_om` | 3/3 |
  | `e7_wrapped` | 13/13 |
  | `e7_roles` | 9/9 |
  | `e8_audit` | 6/6 |

  - 经会话 MCP 代理的委托 `tools/call` 成功；
  - 模型请求经网关 `/v1/chat/completions` 到达服务商，由服务商以占位 key 拒绝，与 v0.18.0 一致；
  - 未包装的 `*_sql` 限行失败仍然存在，属于 E7 已知发现，与版本无关。
- **v0.24.0 带来的变化与处理**：
  1. **新增约 97 个接口**（gadgets、memory、workflows、proactive agent、inbox、`/v1/mcp/{id}`、workspace direct-access、rewind、side chats 等）。
     - 拒绝中间件改为允许清单：用户请求只放行 contracts/omnigent-proxy.md §2 的路径。
     - runner 回调（`/v1/runners/*`、`/v1/sessions/{id}/hooks/*`）、带主机启动令牌的请求、带 runner 令牌的请求交给 Omnigent 自行校验，并记录路径。
  2. **允许清单首版误伤**：首版没有放行 runner 隧道（`/v1/runners/{id}/tunnel`，以一次性绑定令牌认证）和主机的 `GET /v1/me`，导致 runner 无法连接。
     - 原 E3 脚本只检查“runner 已绑定”，没有发现这个问题；
     - 已补充检查：用户消息已持久化、没有启动失败条目。
  3. **runner 实际使用的路径**（允许清单依据）：
     - `GET /v1/hosts/{id}/tunnel`、`GET /v1/hosts/{id}/credentials/{github|databricks}`；
     - `GET /v1/info`、`GET /v1/me`；
     - `GET /v1/runners/{id}/tunnel`、`POST /v1/runners/{id}/token`；
     - `GET|PATCH /v1/sessions/{id}`，`GET /v1/sessions/{id}/agent/contents`、`…/child_sessions`、`…/items`；
     - `POST /v1/sessions/{id}/events`、`…/mcp`、`…/policies/evaluate`。
  4. **内置工具组默认开启（新增 `tool_groups`）**：browser、scheduled_tasks、comments、policies、agent_discovery、journal、projects、user_inbox、memory、gadgets 默认开启，files 默认关闭。
     - Agent 经 runner 令牌调用这些工具，服务端拦截挡不住，例如 Agent 自己创建定时任务。
     - Genius 定义中已全部设为 `false`。用 Omnigent 自己的加载器核对：11 个组全部关闭，只剩网关 MCP 工具。
  5. **消息先进入待处理状态**：`POST /events` 返回 `pending_id`，runner 接收后才生成会话条目。助手要按流事件 `session.input.consumed` 或快照取得条目 ID；恢复逻辑（快照加实时、按条目 ID 去重）不变。
  6. **`/v1/info` 不再返回认证方式**：核对改看 `single_user`、`sharing_mode`、`public_sharing_enabled`。
  7. **会话创建新字段**：新增 `workflow_id`、`mcp_registry_services`、`harness_override`、`terminal_launch_args`、`permission_mode` 等。会话创建检查改为字段允许清单：`agent_id`、`title`、`host_type`、`sandbox_provider`、`project_id`、`labels`。
- **未执行**：
  - 维护仓库 `main` 同步与推送 `ctx/v0.24.0`（待负责人确认）；
  - 浏览器嵌入（React Router 7.18.4 对齐，归 T061）。
- **清理**：OM 实验对象、Keycloak 实验客户端、`agent-spike*` 命名空间、实验镜像已删除，集群已停到 0 节点。


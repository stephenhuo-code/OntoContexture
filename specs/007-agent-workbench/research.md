# 007 调研与设计决定（Phase 0）

日期：2026-12-02。依据为锁定版本的源码与仓库现状：
- Omnigent v0.18.0（`third_party/omnigent/src`，提交 a8676d2）；2026-12-03 升级到 v0.24.0（提交 0814a55），实验已在 v0.24.0 重跑（evidence/spike.md）；
- OpenMetadata 2.0.3（提交 b76076bf，经 `gh api` 读取）；
- agentgateway v1.6.0 / MCP Toolbox 1.14.0（001 已部署，`deploy/components/ai-gateway`、`deploy/components/mcp-toolbox`）；
- 本仓库 HEAD（`services/bff`、`packages/py-core`、`apps/web`、`deploy/`）。

行号均指对应源码。**本文的设计为候选方案，凡标注 E# 的结论须由“定稿前隔离实验”（第 3 节）在 DOKS 上实测确认后，plan 才算定稿（spec FR-030 / SC-009）。**

---

## 1. 现状核对（与规划直接相关的事实）

| # | 事实 | 依据 |
| --- | --- | --- |
| F1 | AI 网关（agentgateway v1.6.0）与 MCP Toolbox 1.14.0 已由 001 部署并验收：网关校验 Keycloak 令牌（受众 `contexture-ai-gateway`）、按 `jwt.realm_access.roles` 以 CEL 授权工具、访问日志记录 `sub` / `azp` / 租户 / 工具 / 参数 / 行数 / trace；模型入口 `/v1` 以服务商 key 转发 | `deploy/components/ai-gateway/config/config.yaml`；`docs/research/ai-gateway-spike/README.md` |
| F2 | Toolbox 的 `mysql` 数据源可直接连接 Doris 4.1.5（`ctx_reader` 只读账号）；Doris 不支持 `LIMIT ?` 占位符 | 同上 §4 |
| F3 | Keycloak realm `digital-workforce`：角色 `admin` / `ai-engineer` / `business-user`，**没有组**；测试用户 admin1、engineer1、user1；`contexture-bff` 已开启标准令牌交换，受众映射到 bff / ai-gateway / openmetadata | `deploy/components/keycloak/config/contexture.yaml`、`test-users.yaml` |
| F4 | BFF 以 OIDC 授权码流程登录，**访问 / 刷新令牌保存在服务端** `sessions` 表；`require_web_context` 只允许 admin / ai-engineer；py-core 已有 `TokenExchanger`、`TokenVerifier`、`McpClient` | `services/bff/src/contexture_bff/api/deps.py`、`packages/py-core/src/contexture_core/{auth,mcp}.py` |
| F5 | 资产页搜索条件保存在 `AppShell` 层的 `AssetsCriteriaProvider`，切换到 `/agents` 再返回时保留；但选中项（`ExploreView` 局部状态）会丢失 | `apps/web/src/features/assets/criteria.tsx`、`ExploreView.tsx` |
| F6 | 004 已验证嵌入构建与挂载，以及经 BFF 前缀转发 HTTP / WS 的接缝；规定 BFF 用方法 + 路径白名单转发、剥离浏览器身份头、校验 WS 握手的 Origin 与会话、令牌不进 URL | `specs/004-web-shell/evidence/embed-boundaries.md` |
| F7 | 仓库没有 Omnigent 组件、镜像构建或 `extensions/omnigent-plugins/` | `deploy/components/`、`.github/workflows/cloud-images.yml` |

## 2. 决定

### R1 Omnigent 用户识别：自定义 AuthProvider + 自有启动模块（E1）

- **决定**：BFF 把用户令牌交换为受众 `contexture-omnigent` 的令牌，以 `Authorization: Bearer` 发给 Omnigent。Omnigent 用我们的启动模块调用官方 `create_app(auth_provider=...)`，注入 `KeycloakAuthProvider`：用 JWKS 校验签名、签发方、受众，取 `sub` 作为用户 ID。
- **理由**：
  - `AuthProvider.get_user_id(HTTPConnection)` 是官方扩展点（`omnigent/server/auth.py:383-418`），同时覆盖 HTTP 与 WebSocket；
  - `create_app` 接受 `auth_provider`（`app.py:1328`），属于宪法 VI 的第二级（官方扩展点），不需要补丁；
  - 默认的 header 模式只读 `X-Forwarded-Email`、不验签（`auth.py:284-322`），不满足宪法 IV “只信任受信 IdP 签名”；
  - `OMNIGENT_LOCAL_SINGLE_USER` 必须关闭（`auth.py:219-233`）。
- **代价**：官方启动器写死了 `create_auth_provider()`（`cli.py:4621`、`deploy/docker/entrypoint.py:441-443`），所以需要自有启动模块 `contexture_omnigent.launcher`，放在 `extensions/omnigent-plugins/`，复刻 `entrypoint.py` 的装配。
- **会话隔离**：Omnigent 自带会话所有权与授权检查（`routes/_auth_helpers.py:256-330`、`permissions.py`）。创建者是 owner，其他用户读写返回 404 / 403。启动时必须装配 `permission_store`（`app.py:1489-1490`）；`admins:` 配置置空，不把任何织境用户设为 Omnigent 管理员。
- **备选**：
  - BFF 按 `mint_session_token` 格式签发 HS256 会话令牌（未公开、OIDC 启动仍需签发方），不采用；
  - header 模式 + 网络隔离（不验签），不采用。

### R2 浏览器 → Omnigent 的唯一通道：BFF 白名单代理（E1、E6）

- **决定**：BFF 新增 `/bff/v1/agent/omnigent/{path}` 反向代理，覆盖 HTTP、SSE 与 WebSocket，供嵌入工作台与页面助手共用：
  - 按「方法 + 路径」白名单放行，白名单之外返回 403 `agent.capability_not_enabled`；
  - 剥离浏览器的 `Authorization`、`Cookie`、`X-Forwarded-*` 等身份头，换成交换后的令牌；
  - WebSocket 握手时校验 Origin 与织境会话；
  - 令牌不进 URL。
- **白名单**：见 [contracts/omnigent-proxy.md](contracts/omnigent-proxy.md)。只开放会话列表 / 创建 / 读取 / 事件 / 流、项目、Agent 列表、`/v1/info`、`/v1/me`、品牌资源，以及会话更新 WebSocket。
- **不开放**：
  - 终端、环境 shell / 文件系统、文件、GitHub、定时任务、主机；
  - 会话权限、分享、`agent` 修改与会话级 MCP 增删、fork、`switch-agent`。
- **服务端拒绝（纵深防御）**：
  - Omnigent 启动模块用 ASGI 中间件对同一黑名单返回 403。理由是 Omnigent 在集群内还能被直接访问；只靠 BFF 白名单不算“服务端拒绝”（spec FR-021）。
  - 中间件必须放行 runner 回调（`/v1/runners`、`/v1/sessions/{id}/hooks/*`）（Omnigent 调研 §5）。
  - 另加 NetworkPolicy：Omnigent 只接受 BFF 与 runner 的入站连接。
- **分享**：`OMNIGENT_SHARING_MODE=off`、`OMNIGENT_PUBLIC_SHARING=0`（`app.py:1451-1480`），再加白名单与中间件三重关闭（clarify Q3）。
- **理由**：sidebarConfig / CSS 不构成授权（嵌入契约）；Omnigent 没有关闭终端或定时任务的配置开关（调研 §5）。

### R3 页面助手的服务端接口：BFF 门面 + 原始 HTTP（E2）

- **决定**：页面助手不在浏览器里直接拼 Omnigent API，而是调用 BFF 的门面接口：`/bff/v1/assistant/sessions`、`.../messages`、`.../stream`、`.../items`、`.../interrupt`，契约见 [contracts/bff-agent.yaml](contracts/bff-agent.yaml)。BFF 用 httpx 调 Omnigent 的公开 REST。
- **理由**：
  - 官方 `omnigent-client` 0.18.0 依赖整个 `omnigent==0.18.0` 服务端包（`sdks/python-client/pyproject.toml`），引入 BFF 的代价过大；
  - 原始接口在 `omnigent/server/API.md` 中有正式说明：
    - `POST /v1/sessions`；
    - `POST /v1/sessions/{id}/events`，`type: message` / `interrupt`；
    - `GET /v1/sessions/{id}/stream`（SSE）；
    - `GET /v1/sessions/{id}/items`；
  - 由 BFF 统一拼装页面上下文前缀（R5），工作台看到的文字与助手一致。
- **ADR-0002 的“优先复用官方客户端”**：已评估，因依赖体积不采用，改为复用同版本的公开 REST 契约。BFF 契约测试以 Omnigent `openapi.json` / `API.md` 为准。

### R4 恢复与去重（E2）

- Omnigent 的 SSE **只推送实时事件、不回放，没有序号**（`API.md:1279-1283`）。
- 官方的恢复顺序是：先订阅流，再读快照，按条目的稳定 ID 去重（`API.md:1359-1386`）。
- **决定**：助手照此实现。BFF 的 `stream` 接口透传事件并带上条目 ID；前端按条目 ID 合并，同一消息只显示一次（FR-014、SC-004）。

### R5 页面上下文：写入消息正文前缀（D8）

- Omnigent 消息没有元数据字段：`MessageData` 只有 `role`、`content`、`is_meta`；`API.md:1426-1443` 把消息级 metadata 列为“Not Yet”。
- **决定**：BFF 在用户文字前加一个固定格式的前缀块，例如 `[页面上下文] 数据表 <FQN>`，作为同一条消息的 `input_text` 写入。前缀的语法见 [data-model.md](data-model.md)。
- 助手解析前缀，显示「发送时附带」徽标；工作台按原文显示（D8 = A）。
- 切换资产时只影响下一条消息，历史消息不变（FR-007）。

### R6 委托身份与 MCP 调用凭证（E3、E4，关键风险）

- **缺口**：
  - Omnigent 的 MCP 请求头是静态配置，写在 Agent 包里（`routes/session_mcp_servers.py:144-205`），没有按调用动态注入 Authorization 的钩子（`tools/mcp.py:1215-1231` 只为 `databricks_profile` 动态取令牌）；
  - 会话级 MCP 接口还拒绝集群内地址（`session_mcp_servers.py:67-102`）。
- **候选方案（待 E4 实测）**：
  1. 在 `extensions/omnigent-plugins` 实现「MCP 请求头提供器」，并以**最小补丁**在 `_resolve_http_headers` 增加扩展点（按 entry point 加载）。补丁登记在 `third_party/omnigent/PATCHES.md`，并先向上游提 issue。
  2. 提供器向 BFF 内部接口 `POST /bff/internal/v1/agent-subject-token` 取当前会话所有者的**主体令牌**：
     - 调用方用默认 Agent 的 client credentials 令牌认证，受众为 `contexture-bff`，`azp` 为 Agent 客户端；
     - BFF 按 Omnigent 用户 ID（即 Keycloak `sub`）找到该用户仍有效的织境会话，必要时刷新后返回访问令牌；
     - 没有有效会话（已退出或已过期）时返回 401（FR-020、FR-023）。
  3. 提供器以 **Agent 自己的 Keycloak 客户端** `contexture-agent-default` 做标准令牌交换（RFC 8693），得到 `sub = 人`、`azp = Agent`、受众为 `contexture-ai-gateway` 的令牌，只缓存在内存里，不超过令牌有效期，然后设置 Authorization 请求头（宪法 IV、ADR-0013）。
  4. Agent 的 YAML 里只写网关 URL，不写任何令牌（FR-019）。
- **为什么不用静态头或会话级 MCP 接口**：那样短期令牌会被长期写进 Agent 包，计划明确禁止。
- **装在哪里**：MCP 调用在托管沙箱的 runner Pod 内发生（R8），提供器装在 host 镜像中；由 E3 / E4 确认。

### R7 模型调用（E5）

- **决定**：模型调用经网关的 `/v1` 模型入口（clarify：经现成模型网关），服务商 key 只放在网关的 Secret 里。
- **问题**：网关的 llm 路由要求 Keycloak 签发的 JWT；而 Omnigent 执行器的 `auth: api_key` 是静态值（`spec/types.py:385-425`）。
- **候选**：
  - a) 网关的 llm 路由增加 agentgateway 的 `apiKey` 认证，给 Omnigent 一把虚拟 key（存 Secret）。只改配置。
  - b) 复用 R6 的提供器为模型请求注入 Agent 令牌。需要执行器支持，待核实。
- **倾向**：a。由 E5 实测网关的 `apiKey` 认证与审计字段（虚拟 key 名可以代替 `azp`）。

### R8 Omnigent 部署形态与 runner：云端托管沙箱（E3）

- **负责人决定（2026-12-02）**：使用云端沙箱。
- **方案**：采用 Omnigent 官方托管沙箱（`host_type: managed`）的 `kubernetes` 提供方（`deploy/kubernetes/overlays/sandbox-runners/`）。
  - 每个会话启动一个 batch/v1 Job，运行 `omnigent host`，通过启动令牌隧道回连服务端；
  - 启动令牌放在按 Job 生成的 Secret 里，不出现在 Pod spec、命令行或审计日志中。
- **两个命名空间**：
  - `omnigent`：服务端、数据库、Secret；
  - `omnigent-sandboxes`：runner Pod，受限 Pod 安全级别（非 root、去掉全部 capability、`RuntimeDefault` seccomp）。
  - 服务端只有在 `omnigent-sandboxes` 中创建 / 删除 Job、Secret 的命名空间级权限，没有 `pods/exec`。
- **不采用第三方云沙箱**：Modal、E2B、Daytona 等提供方（`omnigent/onboarding/sandboxes/*`）会让会话内容与 Agent 凭证离开集群，违反部署约束。
- **织境的约束**：
  - **强制托管**：BFF 创建会话时固定 `host_type=managed`、`sandbox_provider=kubernetes`，并删除请求中的 `host_id`、`workspace`；`/v1/hosts*` 仍在拒绝清单内。
  - **只运行预登记 Agent**：
    - Agent 使用不带 shell / 代码工具的 harness，只配 MCP 工具，没有 `terminals:`；
    - runner Pod 的 `omnigent.ai/agent` 标签只在“真正预登记的 Agent”上设置（官方门控），据此限定凭证注入范围；
    - E3 须核实所选 harness 确实没有内置 shell 或代码执行工具。
  - **runner 镜像**：在官方 host 镜像上叠加 `extensions/omnigent-plugins`。MCP 调用发生在 runner 内，所以 R6 的请求头提供器装在这里。
    - `omnigent-creds` 只放默认 Agent 的 Keycloak 客户端凭证与模型网关虚拟 key，通过 `envFrom` 注入；
    - 不放服务商 key，不放用户令牌。
  - **网络**：`omnigent-sandboxes` 的 NetworkPolicy 只允许出站到 Omnigent 服务端、AI 网关、Keycloak、BFF 内部接口与集群 DNS；拒绝公网与其他命名空间。
  - **资源**：按官方默认（0.5–2 CPU / 1–4 GiB），HOME 的 emptyDir 设上限，不挂载数据 PVC。
- **与 012 的边界**：007 只把托管沙箱用作 Agent 的执行隔离。gVisor / Kata、按人隔离加固、配额与终端 / 代码执行的开放仍由 012 验收。
- **存储**：PostgreSQL，复用现有 CNPG 集群，新建 `omnigent` 库与账号（`DATABASE_URL=postgresql+psycopg://…`），另需一个工件存储卷（`ARTIFACT_DIR`）。
- **镜像**：用 `ctx/v0.24.0` 构建 server 与 host 两个镜像，都叠加 `extensions/omnigent-plugins`，纳入 `cloud-images` 流水线（F7）。
- **E3 需核实**：
  - 冷启动时间（官方默认等待 90 秒）是否影响 SC-002；若影响，启用官方 warm-pool overlay；
  - 会话空闲后 runner 的回收与再次唤醒；
  - DOKS 弹性池能否承载并发会话（每个会话一个 Pod，计入集群成本）；
  - runner 回连与 NetworkPolicy 能否同时成立。

### R9 取数工具与按角色授权（E7）

依据为宪法 v2.4.1 Phase 1 例外、clarify Q1 / Q4 / Q5、F1–F3；配置分层依据宪法 v2.5.0 原则 VIII。

- **配置分层（宪法 VIII，负责人 2026-12-02）**：平台默认配置只含 `ctx-doris`（`list_objects`、`doris_ctx_sql`）、OM 只读工具与通用规则；`mock_dw`、MES、QMS 的数据源、工具、账号与角色规则是针对测试数据的配置，放在 `testdata/deploy/agent-data/`，不进入客户交付物。叠加方式在 E7 核实。

- **Toolbox 增加数据源**：
  - `mock-mes`：MySQL，只读账号 `mes-meta-ro` 或新建只读查询账号；
  - `mock-qms`：PostgreSQL，`qms-meta-ro` 同理；
  - 已有的 `ctx-doris`：`ctx_reader`，可见 `ctx_<tenant>`；
  - 新增 `ctx-doris-dw`：`mock-dw-reader`，可见 `mock_dw`。
- **四个数据源都开放只读 SQL**（`mysql-execute-sql` / `postgres-execute-sql`），负责人 2026-12-02 决定不做预定义查询（归后续 OM 治理）。
- **每个数据源一个只读 SQL 工具、一个只读账号**。“本角色可见库表” = 该角色能调用哪些工具（网关规则）+ 该账号的表级授权（clarify Q1）。
- **角色 → 工具的规则**写在网关的 `mcpAuthorization` 里（配置即代码，FR-034）。
  - Toolbox 本身不能按角色声明授权（Toolbox 调研 B：只能按 scope），所以授权放在网关，这也是网关的既有职责。
  - **规则（负责人 2026-12-02 确认，clarify Q5）**：
    - `ai-engineer`（engineer1）：OM 只读工具，MES、Doris `ctx` 与 `mock_dw` 只读 SQL；
    - `admin`（admin1）：以上全部，加上 QMS 只读 SQL；
    - `business-user`：不能用织境 Web（F4），不开放。
    - 这样 engineer1 查 QMS 被拒绝、admin1 能查，作为“有权 / 无权”对照（SC-010）。
- **OM 内置 MCP**：
  - 作为网关的第二个 MCP 后端；
  - 网关只放行只读工具：`search_metadata`、`semantic_search`、`get_entity_details`、`get_entity_lineage`、`get_user_context`；
  - 写工具（`create_entity`、`patch_entity`、`create_lineage`、`create_test_case`）一律拒绝。OM MCP 不能通过配置关闭写工具（OM 调研 §1），所以这一步是 Phase 1 只读的保证。
- **限制（clarify Q4：30 秒 / 1000 行）**：

  | 数据源 | 超时 | 行数上限 | 实测项 |
  | --- | --- | --- | --- |
  | MES（MySQL） | 只读账号 `max_execution_time=30000` | 会话变量 `sql_select_limit=1001` | E7 |
  | QMS（PostgreSQL） | 只读账号 `ALTER ROLE … SET statement_timeout='30s'`，并设 `default_transaction_read_only=on` | 无对应会话变量；E7 核实 Toolbox 是否有行数上限，没有则报负责人 | E7 |
  | Doris | 用户属性 `query_timeout=30` | 会话变量 `sql_select_limit=1001` | E7 |

  - 取到第 1001 行即判定“已截断”，只展示前 1000 行。
  - Toolbox 本身没有行数上限，MySQL 的 `queryTimeout` 只是套接字读超时（Toolbox 调研 C），所以限制全部落在数据库账号与语句上。
- **只读**：
  - 全部使用只读账号；
  - Doris 的 `execute-sql` 工具还依赖账号权限拒绝 DML / DDL（FR-037）；
  - 写操作被拒绝也会进网关审计。

### R10 审计与同步到 OM（E8）

- **正本**：网关访问日志（F1），已包含人、Agent、租户、工具、参数、行数、trace，宪法 IV 已满足。
- **同步写入 OM `mcpExecution`**（clarify Q2）：
  - 新增定时作业 `contexture_bff.jobs.audit_sync`：复用 BFF 镜像，在 bff Chart 中以 CronJob 每分钟运行。**不新增服务**。
  - 作业按时间窗口从日志后端（OpenSearch `ctx-logs*`，001 T079 的日志采集）读取网关审计行，映射后 `POST /api/v1/mcpExecutions`。字段映射见 [contracts/audit-to-om.md](contracts/audit-to-om.md)。
  - 以 trace_id 加工具调用序号作为幂等键，写入 `metadata`。游标取 OM 中该 server 最新的 `timestamp`，**不新建表**。
  - 写入失败时告警，下一轮按窗口重放。
- **OM 字段说明**：
  - `mcpExecution` 的必填字段是 `server`、`serverId`、`timestamp`、`status`；
  - `executedBy` 是字符串，填 `用户名（sub）/ Agent`；
  - 写入所需权限为 `mcpExecution` 的 CREATE（OM 调研 §3），作业使用专用服务账号。
- **Toolbox 登记**：
  - 用 REST 直接 `PUT /api/v1/services/mcpServices` 与 `PUT /api/v1/mcpServers`，工具清单取自 Toolbox 的 `tools/list`，由同一作业在启动时幂等同步；
  - 不使用 CCL 的采集连接器。它对目标 MCP 只支持静态 apiKey，而 Toolbox 在网关后面需要 JWT。
- **许可**：`McpServerResource` / `McpExecutionResource` 属于 Apache-2.0 的 openmetadata-service；OM 内置 MCP 模块为 CCL，已由 ADR-0012 批准。

### R11 OM 内置 MCP 接受委托令牌（E4）

- OM 的 `JwtFilter` 只校验签名与过期，不校验 `iss` / `aud` / `azp`（`JwtFilter.java:137-141, 341-363`）。部署已把 Keycloak 公钥列入 `publicKeys`，并配置 `jwtPrincipalClaims: [preferred_username, email, sub]`。
- **决定**：
  - 交换后的令牌必须带 `preferred_username`（profile scope）；
  - OM 记录不到 `azp`，由网关审计补齐；
  - 工具以调用者的 OM 权限执行；
  - 写工具由网关拒绝（R9）。
- **E4 需实测**：受众为 `contexture-ai-gateway` 的令牌被网关透传给 OM 时，OM 能否接受。若不能，网关后端需要再做一次受众为 `contexture-openmetadata` 的交换，或者由网关改写请求头（属于配置）。

### R12 结果组件与结果类型契约

- Omnigent 把 MCP 结果压平成文本（`tools/mcp.py:1735-1796`），`structuredContent` 不保留，所以结构化结果只能在织境侧识别。
- **决定**：前端按「工具名 → 结果类型适配器」把 `function_call_output` 的 JSON 文本转成织境结果类型：
  - Toolbox 查询 → 表格；
  - OM `get_entity_lineage` → 血缘子图；
  - OM `get_entity_details` → 表格（字段清单）。
- 对象卡片与口径差异只有契约与测试夹具（FR-028）。
- 契约：[contracts/schemas/result-types.json](../../contracts/schemas/result-types.json)。
- 无法识别的输出退化为原文显示（FR-027）。
- 工作台内按上游默认显示（D5）。可行性评估结论：上游 `web/src/extensions` 的 UI 扩展与 `blocks/BlockRenderer.tsx` 没有按工具注册渲染器的公开扩展点，本期不做，记为限制。
- **T094 复核（v0.24.0，2026-12-03）**：
  - 嵌入接口 `OmnigentApp` 只接受 `fetcher`、`resolveWebSocketUrl`、`basename` 等宿主配置，没有让宿主为某个工具注入渲染组件的参数；工作台内的工具输出仍由上游按原文 / Markdown 显示。
  - v0.24.0 新增的 gadgets（`sys_gadget_*` 工具组与服务端 gadgets 功能）可由 Agent 生成可交互小程序，但内容由模型生成、在上游界面中渲染，不是宿主组件注册机制；本期 Genius 已关闭全部工具组（含 gadgets），未评估将其作为织境组件的载体。
  - 上游 `web/src/extensions`（`ExtensionPageHost`、`ExtensionViewHost`）支持服务端扩展包增加独立页面与视图，可作为后续在工作台内放织境视图的候选接缝，但它不是消息内按工具渲染。
  - 结论不变：织境结果组件只在页面助手与业务页面交付（FR-029）；在工作台内渲染织境组件需要上游提供按工具注册渲染器的扩展点，作为上游提议候选，归后续特性。

### R13 前端

- 新增 `features/agent/`：
  - `AssistantPanel`、`ContextAttach`、`MessageList`、`ToolCallBlock`、`SourceList`、`results/*`；
  - `NewChatPage`、`WorkbenchPage`（挂载 `OmnigentApp`，`basename=/agents/workbench`，`fetcher` 与 `resolveWebSocketUrl` 指向 BFF 代理前缀，依据 004 的接缝）。
- 选中资产提升到 `AssetsCriteriaProvider`，解决 F5，满足 FR-013。
- 嵌入产物：
  - 在 CI 中从锁定源码执行 `pnpm --dir web build:embed`（约 100 MB，不入库，F6）；
  - 产物作为 `apps/web` 的构建输入，以动态 import 懒加载，只在 `/agents/workbench` 加载。
- 品牌：Omnigent 服务端配置 `branding: {app_name: 织境 Agent, logo: …}`（D6）。

### R14 默认 Agent：Genius（D2，负责人 2026-12-02 确定名称）

- **定义**：`genius`，显示名「Genius」。
  - 系统提示要求：先经 OM 了解资产再取数；回答注明来源；不编造数据；无权限或失败时如实说明。
  - 工具：网关 MCP，按用户角色可用的工具。
  - 无 `terminals:`，`os_env` 为空。
- 对应 Keycloak 客户端 `contexture-agent-default`：机密客户端，开启令牌交换，受众映射到 `contexture-ai-gateway`。

## 3. 定稿前隔离实验（FR-030 / SC-009，2026-12-03 已在 DOKS 实测，记录见 evidence/spike.md）

在 DOKS 开发环境的独立命名空间 `agent-spike` 中进行，不影响 `contexture`。结果写入 `evidence/spike.md`，每项记录实际输入、命令、输出与结论。

| # | 主题（嵌入契约 007 矩阵） | 要证明的行为 | 失败时的处理 | 状态 |
| --- | --- | --- | --- | --- |
| E1 | 身份与授权 | 自定义 AuthProvider 以 Keycloak 令牌识别用户；两个用户的会话互不可见；无效签名、受众或过期令牌被拒；退出后旧令牌失效（令牌短 TTL 加 BFF 会话失效）；中间件拒绝黑名单路径（含 WebSocket） | 无法通过官方扩展点时，评估最小补丁并报负责人 | pass：17/17；须实现 `AuthProvider.mint_runner_token`（runner 回调认证） |
| E2 | SDK 与同会话 | BFF 用原始 REST 创建会话、发消息、读流与快照、中断；嵌入工作台打开同一会话并继续；流重连加快照去重正确；切换用户后缓存清空 | 不可行时改用官方客户端（接受依赖体积） | pass（REST / SSE 层 9/9）；浏览器嵌入经 BFF 代理归 T059 / T064；切换用户清缓存归 T078 |
| E3 | 部署与云端沙箱 | 服务端与 Postgres 可用；会话在 `omnigent-sandboxes` 自动启动 runner Pod 并回连；Pod 符合受限安全级别；NetworkPolicy 生效；预登记 Agent 没有 shell / 代码工具；用户无法选择其他主机；测量冷启动时间与空闲回收 | 冷启动过慢则启用 warm pool；若 harness 无法去掉 shell 工具，报负责人 | pass：冷启动约 102 秒（含拉取 1.75 GB 镜像 76 秒），缓存后 23–31 秒；偏差 5 项已用配置 / 扩展点解决（主机回调放行、runner 令牌、环境变量透传、拉取凭证、自动 REPL 终端） |
| E4 | MCP 与委托凭证 | MCP 请求头扩展点的最小补丁可行；提供器取得主体令牌并以 Agent 客户端交换；网关校验通过；OM MCP 接受透传令牌；令牌不落盘；用户退出后调用失败 | 补丁不可行时报负责人，并评估“BFF 侧代调工具”等替代 | pass：补丁 21 行；主体令牌改为以 runner 令牌换取并经 Omnigent `/v1/me` 核验；OM 接受透传令牌；退出后新连接失败 |
| E5 | 模型调用 | 网关 llm 路由的 `apiKey` 认证可被 Omnigent 执行器使用，审计带调用方标识 | 退回 R7 的方案 b，或给 Omnigent 配预设 key（需报负责人） | 部分通过：虚拟 key 认证与执行器链路通过（服务商以占位 key 拒绝）；真实回答 not_run（无模型 key，负责人决定）；须关闭 Responses API |
| E6 | 执行与分享边界 | 终端、定时任务、主机、分享、会话级 MCP 增删的直接请求在 BFF 与 Omnigent 两层都返回 403；runner 回调不受影响 | 无 | pass（Omnigent 层 32/32）：补上会话创建请求体检查（只允许 genius、托管沙箱、不得指定主机 / 工作区）；BFF 层归 T057 |
| E7 | 取数限制与配置分层 | 测试环境配置（`testdata/deploy/agent-data/`）能叠加到平台默认的 Toolbox 与网关配置上，且默认配置单独部署时不含测试库工具；Doris 与 MySQL 的超时和 `sql_select_limit` 在 Toolbox 连接上生效；PostgreSQL 的 `statement_timeout` 与只读事务生效，并核实 `postgres-execute-sql` 有无行数上限；DML / DDL 在四个工具上全部失败；网关按角色规则拒绝 | PostgreSQL 无法限行时，在 Toolbox 扩展 / 补丁与只读视图包装之间选择，报负责人 | pass：分层可行（Toolbox `--configs`、网关规则部署时追加）；超时与只读生效；会话变量限行会被查询自带的 LIMIT 绕过，负责人 2026-12-03 接受，不用包装模板工具（contracts/agent-data-tools.md §2） |
| E8 | 审计同步 | 从日志后端取得网关审计行，并按 trace 幂等写入 OM `mcpExecution`；Toolbox 登记为 `mcpServer` | 退为只登记 Toolbox，写入改由网关日志导出（报负责人） | pass：6/6；映射按 OM 实际 schema 修正，日志 `body` 需解析 |

**工期复估（实验后，2026-12-03，负责人 2026-12-03 确认）**：

| 工作项 | 复估 | 与暂估相比 |
| --- | --- | --- |
| 实验 E1–E8 | 已完成（约 1 天） | 少 2–3 天 |
| Omnigent 部署（托管沙箱、NetworkPolicy、两个镜像）、启动模块（含 runner 令牌）、中间件（含会话创建请求体检查、主机回调放行）、提供器与补丁 | 6–7 天 | 多 1 天 |
| BFF 代理（含 Agent 列表过滤、剥离主机令牌头）、助手门面、主体令牌接口（改为 runner 令牌加 `/v1/me` 核验）、审计同步作业 | 5 天 | 持平到多 1 天 |
| Toolbox 分层部署（含 `list_objects` 移入测试环境配置）、网关规则（含 OM 令牌透传）、Keycloak 客户端 | 2–3 天 | 多 0.5 天 |
| 前端：助手、工作台、新建对话、结果组件 | 5–6 天 | 持平 |
| 模型接入实测（有 key 后补 E5） | 1 天 | 新增 |
| 端到端测试与验收文档 | 2–3 天 | 持平 |

合计约 **5 周**（落在原暂估 4.5–5 周的上沿），替代原 1.5 周暂估。限行方式已定（不用包装模板工具）；模型 key 由负责人提供后补测 E5。

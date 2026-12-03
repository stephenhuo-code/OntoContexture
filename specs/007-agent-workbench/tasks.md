---

description: "007 Agent 工作台与页面助手的实施任务清单"
---

# Tasks: Agent 工作台与页面助手（Agent Workbench & Page Assistant）

**Input**：`specs/007-agent-workbench/` 下的 plan.md、spec.md（含 clarify 与 plan 前更正）、research.md（R1–R14、E1–E8）、data-model.md、contracts/（bff-agent.yaml、result-types.schema.json、omnigent-proxy.md、agent-data-tools.md、audit-to-om.md）、quickstart.md

**Tests**：按宪法 I 强制测试先行。每个实现任务之前都有对应的失败测试任务（Red），提交顺序为「测试提交 → 实现提交」，不 squash。

**通用约束**（适用于全部任务）：
- **阶段 2 的定稿前实验（T008–T017）全部完成并经负责人确认之前，不开始任何生产实现**（spec FR-030 / SC-009）。实验失败或需要改设计的，先更新 research.md / plan.md 并报负责人。
- 不新增织境服务、表或持久化状态（宪法 VII）。会话与消息的正本在 Omnigent；MCP 治理与执行记录写入 OM 原生实体。
- 浏览器只调用 BFF；Agent 的取数与模型调用只经 AI 网关；令牌不进浏览器、不落盘。
- 终端、代码执行、定时执行、主机选择、会话分享一律关闭，并在 BFF 与 Omnigent 两层由服务端拒绝。
- Omnigent 的定制按「配置 → 官方扩展点（`extensions/omnigent-plugins`）→ 最小补丁」顺序选择。补丁只加扩展缝隙，登记在 `third_party/omnigent/PATCHES.md`，并先向上游提 issue。
- 不引入 spec / plan 之外的概念、字段或选项。原型中的数值、名称、回答不进入实现与测试断言。
- 集成测试使用真实依赖：Testcontainers 中的 Keycloak / PostgreSQL / Omnigent 镜像，或 `-m cluster` 下的 DOKS 环境（真实网关、Toolbox、OM、Doris、MES / QMS）。
- 新增与修改代码的行覆盖率 ≥ 80%（`make coverage-check DIFF_BASE=main`）。
- 提交身份沿用 `git -c user.name=… -c user.email=…`，不修改 git 配置。

## Format: `[ID] [P?] [Story] Description`

- **[P]**：可并行（文件不同，不依赖未完成的任务）
- **[Story]**：所属用户故事（US1–US7，见 spec.md）
- 每个任务写明文件路径、对应需求编号与完成判定

---

## Phase 1: Setup（脚手架与实验环境）

- [X] T001 新建 Python 包 `extensions/omnigent-plugins/`（`pyproject.toml`，包名 `contexture-omnigent`，模块 `src/contexture_omnigent/__init__.py`，依赖 `omnigent==0.18.0` 仅作开发与测试依赖，运行时由镜像提供），加入 `tools/coverage_gate.py` 的覆盖目录。实测修订：作为独立 uv 项目（自带 `uv.lock`），不加入根 workspace——omnigent 0.18.0 要求 mcp 1.x，并入会把全仓 mcp 从 2.3.0 降到 1.30.0；独立项目 `uv sync` 与根 `uv sync --all-packages` 均通过
- [X] T002 [P] 新建 `third_party/omnigent/build/` 构建脚本：`build-images.sh`（从 `ctx/<版本>` 用上游 `deploy/docker/Dockerfile` 构建 server 与 host 两个镜像，再叠加 `extensions/omnigent-plugins`，标签 `v0.18.0-ctx.0`）与 `build-embed.sh`（`pnpm --dir web build:embed`，产物输出到 `apps/web/vendor/omnigent-embed/`，该目录加入 `.gitignore`）；更新 `third_party/omnigent/build/README.md`
- [X] T003 [P] 新建实验命名空间与记录模板：`specs/007-agent-workbench/evidence/spike.md`（E1–E8 各一节，字段为输入、命令、输出、结论 pass / fail / not_run、责任特性）；实验清单使用的 Kubernetes 清单放在 `specs/007-agent-workbench/evidence/spike/`（命名空间 `agent-spike`，完成后删除）
- [X] T004 [P] 在 `.gitignore` 与 `.dockerignore` 中排除 Omnigent 嵌入产物和实验临时文件；确认 `third_party/omnigent/src` 子模块固定在 `a8676d23`

---

## Phase 2: Foundational（定稿前实验与公共基础）

**⚠️ CRITICAL**：T008–T017 是 FR-030 规定的定稿前实验，必须在 DOKS 上实测（`make cloud-start` 后进行，结束后 `make cloud-stop CONFIRM=yes`）。结论写入 `evidence/spike.md` 与 research.md 的 E# 状态。之后才能开始 T018 及以后的任务。

### 负责人待确认事项（可与实验并行发起）

- [x] T005 向负责人确认网关「角色 → 工具」规则草案（`contracts/agent-data-tools.md` §4：ai-engineer 可用 OM 只读 + MES + Doris，admin 另加 QMS），结论写入 spec Clarifications 与 `contracts/agent-data-tools.md`
- [x] T006 向负责人确认默认 Agent 的名称与系统提示要点（负责人确定名称「Genius」），结论写入 spec「待决事项落地」D2 行
- [x] T007 ~~拟定 MES / QMS 预定义查询清单~~：负责人 2026-12-02 决定不做预定义查询，四个数据源都用只读 SQL（预定义查询归后续 OM 治理）；`contracts/agent-data-tools.md` §2 已更新

### 定稿前隔离实验（结论回写 research.md）

- [X] T008 E3 部署与云端沙箱：在 `agent-spike` 中部署 Omnigent server（PostgreSQL、工件卷）与 `sandbox: {provider: kubernetes}`（独立 `agent-spike-sandboxes` 命名空间、官方 RBAC、受限 Pod 安全级别），预登记一个只有 MCP 工具、没有 `terminals:` 的 Agent；验证：会话自动启动 runner Pod 并回连；Pod 符合 restricted；NetworkPolicy 只放行服务端 / 网关 / Keycloak / BFF 时仍能工作；所选 harness 没有 shell 或代码执行工具；记录冷启动时间、空闲回收行为与单会话资源占用
- [X] T009 E1 身份与授权：在实验 server 上用自有启动模块注入原型版 `KeycloakAuthProvider`（`create_app(auth_provider=…)`）；验证：Keycloak 交换后的令牌（受众 `contexture-omnigent`）识别为正确用户；两个用户的会话互不可见（404 / 403）；无效签名、受众不符、过期令牌返回 401；`OMNIGENT_LOCAL_SINGLE_USER` 未开启；ASGI 中间件对拒绝清单（HTTP + WebSocket）返回 403，runner 回调不受影响
- [X] T010 E2 同会话与恢复：用 httpx 按原始 REST 创建会话、发消息、读 SSE 与 `/items`、发送 interrupt；用 004 的嵌入 spike（`specs/004-web-shell/evidence/embed-spike/`）经代理打开同一会话并继续；验证“先订阅流、再读快照、按条目 ID 去重”的恢复方式；切换用户后缓存清空
- [X] T011 E4 委托凭证：在实验分支实现 MCP 请求头扩展点的最小补丁（`omnigent/tools/mcp.py` 的 `_resolve_http_headers` 按 entry point 加载提供器），提供器从桩接口取主体令牌，以 `contexture-agent-default` 客户端做标准令牌交换；验证：网关 `jwtAuth` 通过且访问日志 `azp` 正确；网关透传到 OM 内置 MCP 时 OM 接受（否则验证网关侧改写或再次交换）；令牌不写入 Agent 包或磁盘；主体令牌接口返回 401 时调用失败
- [X] T012 E5 模型调用（部分通过：无模型 key，真实回答待补测）：网关 llm 路由增加 agentgateway `apiKey` 认证（虚拟 key），Omnigent 执行器以 `auth: {type: api_key, base_url: <网关>/v1}` 调用；验证调用成功且访问日志能区分调用方；失败时按 research R7 方案 b 评估
- [X] T013 E6 执行与分享边界：对 `contracts/omnigent-proxy.md` §3 的每条路径分别直接请求 Omnigent 与经实验版 BFF 代理请求，全部 403；`OMNIGENT_SHARING_MODE=off` 后分享接口被拒；会话创建时传入 `host_id` / `workspace` 被忽略或拒绝
- [X] T014 E7 取数限制：在 Doris 为 `ctx_reader` 与 mock_dw 只读账号设置 `query_timeout=30`、`sql_select_limit=1001`，确认在 Toolbox `mysql` 连接上生效；MySQL `max_execution_time` 与 `sql_select_limit`、PostgreSQL `statement_timeout` 与 `default_transaction_read_only` 生效；核实 `postgres-execute-sql` 有无行数上限（没有则报负责人选择扩展 / 补丁或只读视图）；四个 `*_sql` 工具对 DML / DDL 失败；网关按角色规则拒绝；核实 `mock-qms` 集群内服务名；核实配置分层的叠加方式（Toolbox 多个工具配置文件、网关规则合并），确认只部署平台默认配置时不出现测试库工具（宪法 VIII）
- [X] T015 E8 审计同步：从日志后端（OpenSearch `ctx-logs*`）查到网关审计行；以专用 OM 服务账号 `POST /api/v1/mcpExecutions` 写入一条映射记录并按 `metadata.audit_key` 查重；`PUT /api/v1/services/mcpServices` 与 `PUT /api/v1/mcpServers` 登记 Toolbox 及其工具清单
- [X] T016 汇总实验结论：更新 research.md（E1–E8 状态与偏差）、plan.md（去掉“草案”、写入复估工期）、spec 中受影响的需求（如有），以及 Phase 1 计划文档的 007 工期与后续日期；报负责人确认后才进入 T018
- [X] T017 清理实验资源（删除 `agent-spike*` 命名空间与临时镜像标签），`make cloud-stop CONFIRM=yes` 后确认集群 0 节点

### 契约（Red 先于实现）

- [X] T018 [P] 把 `contracts/bff-agent.yaml` 合并进 `contracts/openapi/bff.yaml`（版本 0.3.0 → 0.4.0，只增不改；错误码写入 info.description），`pnpm --filter @contexture/ts-api generate` 更新 `packages/ts-api/src/bff.d.ts`；oasdiff 无破坏性变更
- [X] T019 [P] 把 `contracts/result-types.schema.json` 移入 `contracts/schemas/result-types.json`，并按 E# 结论修正；在 `contracts/schemas/audit-event.json` 的 `resource.kind` 中复用已有 `mcp_tool`，不新增字段
- [X] T020 [P] 新建共享策略数据文件 `contracts/agent/omnigent-proxy-policy.yaml`（白名单与拒绝清单，内容与 `contracts/omnigent-proxy.md` §2 / §3 一致），BFF 与 Omnigent 中间件都读取它
- [X] T021 [P] 契约测试（Red）：`services/bff/tests/contract/test_assistant_contract.py`（助手接口的请求 / 响应 / 错误码按 bff.yaml 0.4.0 校验）、`services/bff/tests/contract/test_agent_proxy_policy_contract.py`（策略文件结构，且每条拒绝路径都能匹配到 Omnigent `openapi.json` 或 `API.md` 中的真实路由）（策略契约以 v0.24.0 真实路由表 `contracts/agent/omnigent-routes.json` 校验；助手契约 test_assistant_contract.py）

### Keycloak 客户端

- [X] T022 测试（Red）：`deploy/components/keycloak/tests/test_realm.py` 增加断言——客户端 `contexture-omnigent`（bearer-only 受众）存在；`contexture-agent-default`（机密，service account 开启，`standard.token.exchange.enabled`，受众映射 `contexture-ai-gateway` 与 `contexture-bff`）存在；`contexture-bff` 增加受众映射 `aud-contexture-omnigent`；交换后的令牌含 `preferred_username`
- [X] T023 实现：修改 `deploy/components/keycloak/config/contexture.yaml`（新增上述客户端与映射），客户端密钥从 Secret 注入（`tools/keycloak_import.sh` 沿用），云端 values 同步；`make components-check` 通过

### Omnigent 部署与扩展（官方扩展点）

- [X] T024 [P] 测试（Red）：`extensions/omnigent-plugins/tests/test_auth.py`——`KeycloakAuthProvider.get_user_id` 对有效令牌返回 `sub`，对签名无效、受众不是 `contexture-omnigent`、过期、无令牌返回 None；对 HTTP 与 WebSocket 连接都适用；忽略 `X-Forwarded-Email` 等头；E1 / E3 实测：同时校验 runner 令牌（`iss = aud = contexture-omnigent-runner`，HS256，按未验证的 `iss` 选择校验方式，禁止算法混用）
- [X] T025 实现 `extensions/omnigent-plugins/src/contexture_omnigent/auth.py`（复用 `contexture_core.auth.TokenVerifier`，JWKS 来自 Keycloak）；实现 `mint_runner_token`（E3 实测：不实现时 runner 回调全部 401，contracts/omnigent-proxy.md §6）
- [X] T026 [P] 测试（Red）：`extensions/omnigent-plugins/tests/test_guard.py`——按 `contracts/agent/omnigent-proxy-policy.yaml` 的拒绝清单，HTTP 与 WebSocket scope 返回 403 `agent.capability_not_enabled`；`/v1/runners*`、`/v1/sessions/{id}/hooks/*` 放行；支持 base-path 前缀；E3 / E6 实测补充：带 `X-Omnigent-Host-Token` 的 `/v1/hosts/{id}/tunnel`、`/v1/hosts/{id}/credentials/{provider}` 放行；runner 令牌访问 `/v1/sessions/{id}/mcp` 放行；`POST /v1/sessions` 请求体只允许 `genius`、`host_type: managed`，不得带 `host_id`、`workspace(s)`、`git`、`agent_bundle`、`initial_items`；v0.24.0 实测：改为允许清单（contracts/omnigent-proxy.md §3），并补充 runner 隧道、主机 `/v1/me` 等回调的放行测试
- [X] T027 实现 `extensions/omnigent-plugins/src/contexture_omnigent/guard.py`（ASGI 中间件，读取共享策略文件）
- [ ] T028 测试（Red）：`extensions/omnigent-plugins/tests/test_launcher.py`——启动模块用 `create_app(auth_provider=KeycloakAuthProvider, …)` 装配，permission_store 已装配，`admins` 为空，`OMNIGENT_LOCAL_SINGLE_USER` 设置时拒绝启动；集成测试 `extensions/omnigent-plugins/tests/integration/test_launcher_container.py` 用同版本镜像（Testcontainers + Keycloak 26.8.0 + postgres:17）验证 E1 的全部行为（进行中：单元测试已完成；容器集成测试待 T031 镜像就绪后做）
- [X] T029 实现 `extensions/omnigent-plugins/src/contexture_omnigent/launcher.py`（复刻 `deploy/docker/entrypoint.py` 的装配，替换 auth provider 并包裹 guard）
- [X] T030 [P] 默认 Agent 定义 `extensions/omnigent-plugins/agents/genius/agent.yaml`（名称 Genius，提示按 research R14；工具只有网关 MCP，URL 来自环境变量；无 `terminals:`，`os_env` 为空；executor 经网关 llm 入口，使用 T012 的方式），以及 `tests/test_agent_yaml.py`（断言无 terminals、无 shell 类工具、MCP 只指向网关）；E4 / E5 实测：`tools.url`、`executor.model` 不展开 `${VAR}`，部署时渲染；`omnigent-creds` 设置 `OMNIGENT_RUNNER_ENV_PASSTHROUGH` 与 `HARNESS_OPENAI_AGENTS_USE_RESPONSES=false`；v0.24.0 实测：`tool_groups` 的 11 个组全部设为 `false`，测试断言加载后只剩网关 MCP 工具
- [X] T031 新建组件 `deploy/components/omnigent/`：`component.yaml`（版本 v0.24.0-ctx.1、Apache-2.0、customization: extension+patch）、chart（server Deployment 使用自有 launcher、Service、ConfigMap：branding `织境 Agent`、`OMNIGENT_SHARING_MODE=off`、`OMNIGENT_PUBLIC_SHARING=0`、`sandbox: {provider: kubernetes, kubernetes: {namespace: omnigent-sandboxes, secret_name: omnigent-creds, service_account: omnigent-runner, image: <host 镜像>}}`；沙箱命名空间、RBAC、Pod 安全级别 restricted；两个命名空间的 NetworkPolicy（server 只接受 BFF 与 runner；runner 只出站到 server、ai-gateway、keycloak、BFF 内部接口与 DNS））、`values/{base,local,cloud.yaml.gotmpl}`；PostgreSQL 新库 `omnigent` 与账号加入 `deploy/components/postgresql`；在 `deploy/helmfile.yaml.gotmpl` 中注册（needs: postgresql、keycloak、ai-gateway）；E3 实测：runner ServiceAccount 设置 `imagePullSecrets`；NetworkPolicy 放行 server、AI 网关、BFF 主体令牌端口、Keycloak（本期只在云端安装；DOKS 部署与冒烟通过：Genius 已登记，16 个打包内置 Agent 已隐藏）
- [X] T032 [P] 冒烟测试 `deploy/components/omnigent/tests/smoke.sh`：`/v1/info` 品牌为织境 Agent；未带令牌返回 401；拒绝清单抽样 403；以测试用户新建会话后在 `omnigent-sandboxes` 出现 runner Pod 并回连
- [X] T033 [P] CI：`.github/workflows/cloud-images.yml` 增加 omnigent server / host 镜像（`third_party/omnigent/build/build-images.sh`）；`.github/workflows/ci.yml` 增加 `extensions/omnigent-plugins` 的测试与覆盖率、嵌入产物构建（缓存），以及 Syft / Grype / Trivy 扫描覆盖新镜像；`extensions/omnigent-plugins` 是独立 uv 项目（T001 实测），其测试在 `uv sync --project extensions/omnigent-plugins` 的环境中运行，覆盖率报告并入 `make coverage-check`；`make lint` 对 `specs/*/evidence` 不做 ruff 检查（实验证据脚本）（实现：ci.yml 在 Python 任务中以独立环境测试扩展并要求覆盖率 ≥ 80%；cloud-images.yml 以 OMNIGENT_LOCAL_BUILD=1 本机构建两个镜像，参与 SBOM / 许可 / 漏洞扫描后统一推送；render-compare 基线随本特性更新）

### 委托凭证（最小补丁 + 扩展 + BFF 主体令牌接口）

- [ ] T034 向上游 Omnigent 提 issue：请求 MCP HTTP 请求头提供器扩展点（附用例），在 `third_party/omnigent/PATCHES.md` 登记 issue 链接（针对 v0.24.0）
- [X] T035 测试（Red）：在镜像仓库 `ctx/v0.24.0` 分支 `tests/` 中为扩展点补丁写测试——注册 entry point `omnigent.mcp_header_providers` 后，`_resolve_http_headers` 合并提供器返回的头；未注册时行为与上游一致；补丁已在实验中原样应用到 v0.24.0（`24d9228`）
- [X] T036 实现补丁（`omnigent/tools/mcp.py`，只加扩展缝隙），提交到 `stephenhuo-code/contexture-omnigent` 的 `ctx/v0.24.0` 分支；更新子模块指针；`third_party/omnigent/PATCHES.md` 登记（提交、目的、上游 issue、状态、能否随上游升级删除、删除条件）；`make patches-check` 通过（本地 `ctx/v0.24.0`：测试 `5c9ede5531` 先于补丁 `ac4075c7ea`；上游 MCP 测试 119 通过，去掉补丁时新增 3 项失败；推送到镜像仓库待负责人确认）
- [X] T037 [P] 测试（Red）：`services/bff/tests/unit/test_internal_tokens.py` 与 `services/bff/tests/contract/test_internal_tokens_contract.py`——调用方令牌必须是受众 `contexture-bff`、`azp ∈ {contexture-agent-default}` 的 client credentials 令牌；按 `user_sub` 找到有效会话时返回刷新后的访问令牌；无会话或会话已退出时返回 401 `auth.session_expired`；浏览器 Cookie 调用返回 403；每次调用写审计日志且不记录令牌；E4 实测修订：调用方改为 runner 令牌，BFF 经 Omnigent `GET /v1/me` 核验得到会话所有者，不接受调用方指定 `user_sub`（contracts/bff-agent.yaml）
- [X] T038 实现 `services/bff/src/contexture_bff/api/internal_tokens.py`（`POST /bff/internal/v1/agent-subject-token`），在 `adapters/sessions.py` 增加按 `sub` 查找有效会话的查询（不新增表或列）；`deploy/charts/bff` 新增只在集群内可达的 Service 端口，不挂入口路由（按 T037 修订后的认证方式）（实现：同一进程监听 8080 与集群内端口 8081，中间件按端口分流；NetworkPolicy 只允许 omnigent-sandboxes 访问 8081）
- [X] T039 [P] 测试（Red）：`extensions/omnigent-plugins/tests/test_mcp_headers.py`——提供器取主体令牌后以 Agent 客户端交换（受众 `contexture-ai-gateway`），设置 Authorization；按（sub、受众）缓存在内存且不超过 exp；主体令牌接口返回 401 时清缓存并抛出可识别的“登录已过期”错误；不向磁盘或日志写令牌
- [X] T040 实现 `extensions/omnigent-plugins/src/contexture_omnigent/mcp_headers.py`（复用 `contexture_core.mcp.TokenExchanger`），在包的 entry points 中注册

### AI 网关（沿用 001 组件，只改配置）

- [X] T041 测试（Red）：扩展 `deploy/components/ai-gateway/tests/test_policies.py`——OM 后端只放行 `search_metadata`、`semantic_search`、`get_entity_details`、`get_entity_lineage`、`get_user_context`，其余 OM 工具对所有角色拒绝；`azp` 不是已登记 Agent 客户端的令牌被拒；llm 路由接受虚拟 key（按 E5 结论）
- [X] T042 实现：`deploy/components/ai-gateway/config/config.yaml` 增加 OM 内置 MCP 后端（按 E4 结论处理令牌受众）、OM 只读工具规则、`azp` 校验、llm 路由的 apiKey 认证；虚拟 key 放入 Secret（本地 `deploy/components/ai-gateway/values/*.yaml` 引用，云端 `.env.cloud`），`omnigent-creds` 引用同一虚拟 key（实现调整：OM 内置 MCP 走独立路由 `/om-mcp`，避免多后端时工具名加前缀改变 001 的 `list_objects`；模型入口改为虚拟 key（Secret `agent-llm-key`）；集群内验证随 T032）

### BFF 公共部分

- [X] T043 [P] 测试（Red）：`services/bff/tests/unit/test_agent_context.py`——按 data-model「页面上下文前缀」生成 `[页面上下文] <实体类型中文名> <显示名> · <FQN>`；`entity_type` 只接受 006 的 `EntityType`；FQN 超过 1024 字符或含换行返回 422 `agent.invalid_context`；解析只识别首行完全匹配；用户正文里出现同样文字时不误识别
- [X] T044 实现 `services/bff/src/contexture_bff/agent_context.py`
- [X] T045 [P] 测试（Red）：`services/bff/tests/unit/test_omnigent_adapter.py`——原始 REST 客户端的创建会话（固定 `agent_id`，强制 `host_type=managed`、`sandbox_provider=kubernetes`，不传 `host_id` / `workspace`）、列表（`visibility=mine`）、items、事件（message / interrupt）、SSE 透传；令牌由 `TokenExchanger` 按受众 `contexture-omnigent` 交换；Omnigent 5xx 或网络错误映射为 502 `agent.unavailable`，404 映射为 `agent.session_not_found`；v0.24.0 实测：发送消息返回 `pending_id`，条目 ID 取自流事件 `session.input.consumed` 或快照
- [X] T046 实现 `services/bff/src/contexture_bff/adapters/omnigent.py`，在 `main.py` 的 `Services` 与 lifespan 中装配，设置项加入 `settings.py`（`CTX_OMNIGENT_URL`、`CTX_OMNIGENT_AUDIENCE`、`CTX_OMNIGENT_AGENT_ID`）

**Checkpoint**：实验结论已获确认；Omnigent 可部署且身份与拒绝清单生效；委托凭证链路打通；BFF 公共部分就绪。

---

## Phase 3: User Story 1 - 在资产页就选中资产提问，回答注明 OM 来源 (Priority: P1) 🎯 MVP

**Goal**：在数据资产页选中资产 → 打开页面助手 → 附带资产提问 → Agent 经 OM 读取元数据回答并列出来源。

**Independent Test**：spec US1 Independent Test；quickstart 场景 1、2。

### Tests for User Story 1 ⚠️

- [X] T047 [P] [US1] 测试（Red）：`services/bff/tests/unit/test_assistant_api.py`——`POST /bff/v1/assistant/sessions`、`POST …/messages`（带 / 不带 context，按 T044 拼装正文）、`GET …/items`（返回 `page_context` 与 `user_text`）、`GET …/stream`；未登录返回 401；`require_web_context` 生效（FR-004、FR-006、FR-007）
- [X] T048 [P] [US1] 测试（Red）：`apps/web/src/__tests__/agent-assistant.test.tsx`——顶栏「页面助手」开关与摘要面板「就此资产提问」打开侧栏，助手打开时替代摘要面板位置；输入区「发送时附带：〈类型〉〈名称〉〈FQN〉」可移除和恢复；未选中资产时提示不附带；用户消息显示发送时上下文；切换资产后历史消息不变；Enter 发送、Shift+Enter 换行（spec 界面基线第 2–3 条、FR-001、FR-006、FR-007）
- [X] T049 [P] [US1] 测试（Red）：`apps/web/src/__tests__/agent-tool-sources.test.tsx`——工具调用块显示名称、状态（进行中 / 完成 / 失败 / 已取消）、参数与调用身份；来源区按工具调用推导资产名、FQN、读取时间，点击跳转 `/assets` 并选中（FR-008）
- [X] T050 [P] [US1] 集成测试（cluster，Red）：`services/bff/tests/integration/test_assistant_om_cluster.py`——以 engineer1 就一张 OM 表提问，回答中的字段与 OM `GET /api/v1/tables/name/{fqn}` 一致，items 中有 OM MCP `get_entity_details` 调用且参数为该 FQN；修改该表描述后再问，回答随之变化（SC-001）；就一个在 OM 中有血缘的资产提问，items 中有 `get_entity_lineage` 调用，结果适配为血缘子图且节点与 OM `GET /api/v1/lineage/{entity}/name/{fqn}` 一致（SC-007）（DOKS 实测：字段回答与 OM 一致通过；「修改描述后回答随之变化」失败——OM 2.0.3 内置 MCP 修改后 ≥5 分钟仍返回旧值，标为 xfail(strict) 并记入已知限制；环境中无带血缘的表，血缘用例跳过）

### Implementation for User Story 1

- [X] T051 [US1] 实现 `services/bff/src/contexture_bff/api/assistant.py`（会话创建 / 列表 / items / messages / stream），在 `main.py` 注册路由
- [X] T052 [P] [US1] 实现 API 层 `apps/web/src/features/agent/api.ts` 与 `queries.ts`（基于 `packages/ts-api`，SSE 用 `EventSource` 走同源 Cookie）（实现：SSE 事件只用来触发重读快照，按条目 ID 天然去重；生成中以轮询兜底）
- [X] T053 [US1] 实现 `apps/web/src/features/agent/AssistantPanel.tsx`、`ContextAttach.tsx`、`MessageList.tsx`、`ToolCallBlock.tsx`、`SourceList.tsx`、`agent.css`（样式沿用 `@contexture/ui` 与生产外壳，不复用原型代码）
- [X] T054 [US1] 修改资产页：`apps/web/src/features/assets/SummaryPanel.tsx` 增加「就此资产提问」，页头增加「页面助手」开关，`AssetsWorkspace.tsx` 中助手与摘要面板互斥布局
- [X] T055 [US1] 选中项提升：`apps/web/src/features/assets/criteria.tsx` 增加 `selected`（实体类型 + FQN），`ExploreView.tsx` 改用它（为 US2 的返回保留状态打基础）；补充 `assets-criteria.test.tsx` 断言（条件与选中项提升到受保护外壳内，去工作台再返回时保留；已选中且仍在结果中的不重置）
- [ ] T056 [US1] e2e：`tests/e2e/agent-assistant.spec.ts`（engineer1 登录 → 选中表 → 就此资产提问 → 回答出现且来源 FQN 正确；1280 / 768 / 390 视口）（已编写；DOKS 运行受阻：测试会话的 runner Pod 不回收导致集群容量耗尽，新会话沙箱 300 秒内无法启动，待负责人决定清理方式后重跑）

**Checkpoint**：联动演示门槛的前半段（资产 → 带上下文提问 → 真实回答与来源）可独立演示。

---

## Phase 4: User Story 2 - 从助手进入工作台继续同一会话，返回后资产页状态保留 (Priority: P1)

**Goal**：工作台整页嵌入，与助手使用同一会话；返回资产页时保留状态。

**Independent Test**：spec US2；quickstart 场景 3；SC-003。

### Tests for User Story 2 ⚠️

- [X] T057 [P] [US2] 测试（Red）：`services/bff/tests/unit/test_agent_proxy.py`——按 `contracts/agent/omnigent-proxy-policy.yaml` 数据驱动：白名单通过并注入交换后的令牌；拒绝清单与未列出的路径返回 403 `agent.capability_not_enabled`；剥离 `Authorization`、`Cookie`、`X-Forwarded-*` 等头；会话创建请求体只保留 `agent_id` / `title` 并强制托管沙箱；`events` 只允许 message / interrupt；SSE 流式透传与取消；WebSocket 握手校验 Origin 与会话，令牌不进 URL；E3 / E6 实测补充：剥离 `X-Omnigent-Host-Token`；`GET /v1/agents` 响应只保留默认 Agent
- [X] T058 [P] [US2] 测试（Red）：`apps/web/src/__tests__/agent-workbench.test.tsx`——`/agents/workbench` 懒加载挂载 `OmnigentApp`（`basename`、`fetcher` 与 `resolveWebSocketUrl` 指向 `/bff/v1/agent/omnigent`）；织境二级栏收起（D1）；助手「在工作台继续」跳到 `/agents/workbench/c/{id}`；「历史会话」列出自己的会话并切换；「新会话」创建后工作台可见；从工作台点一级导航「资产」返回后搜索词、筛选与选中项保留（FR-002、FR-009、FR-013）
- [X] T059 [P] [US2] 集成测试（cluster，Red）：`services/bff/tests/integration/test_same_session_cluster.py`——助手发送 2 条消息后，经代理读取同一会话 items 条数与内容一致；经代理在工作台追问后，助手 items 包含该消息且无重复（往返 10 次，SC-003）；工作台中用户消息带 `[页面上下文]` 前缀（FR-012）

### Implementation for User Story 2

- [X] T060 [US2] 实现 `services/bff/src/contexture_bff/proxy_policy.py`（读取共享策略文件）与 `services/bff/src/contexture_bff/api/agent_proxy.py`（HTTP / SSE / WebSocket 反向代理、请求体裁剪、头剥离、令牌注入、traceparent），在 `main.py` 注册；`deploy/charts/bff` 的 HTTPRoute 允许 WebSocket 升级
- [X] T061 [US2] 嵌入产物接入：`apps/web/vite.config.ts` 与 `apps/web/src/features/agent/omnigent-embed.ts`（动态 import `vendor/omnigent-embed/`，共享 React 18.3.1 / Router 7.18.2，依据 004 evidence）；`deploy/charts/web` 镜像构建前执行 `third_party/omnigent/build/build-embed.sh`；v0.24.0 的嵌入产物依赖 React Router 7.18.4，宿主由 7.18.2 对齐（实现：Web 镜像 omnigent-embed 阶段从锁定源码构建，含上游 pnpm patches；DOKS 部署后 bundle 含官方嵌入分块，未走缺失替身）
- [X] T062 [US2] 实现 `apps/web/src/pages/WorkbenchPage.tsx` 与路由（`apps/web/src/App.tsx`：`/agents`、`/agents/workbench/*`），`layout/navigation.ts` 中「Agent 工作台」改为开放，工作台页收起二级栏
- [X] T063 [US2] 助手头部「新会话」「历史会话」「在工作台继续」：`apps/web/src/features/agent/AssistantHeader.tsx`、`SessionHistory.tsx`
- [ ] T064 [US2] e2e：`tests/e2e/agent-workbench.spec.ts`（助手 → 在工作台继续 → 追问 → 返回资产页 → 状态保留 → 打开助手看到追问）（已编写；DOKS 运行受阻：测试会话的 runner Pod 不回收导致集群容量耗尽，新会话沙箱 300 秒内无法启动，待负责人决定清理方式后重跑）

**Checkpoint**：联动演示门槛完整可演示（SC-001）。

---

## Phase 5: User Story 3 - 让 Agent 按角色查询源系统库与 Doris 的数据 (Priority: P1)

**Goal**：Agent 经 AI 网关调用 Toolbox，对 MES / QMS / Doris 执行只读 SQL（按角色可用的库、只读账号可见的表）；按角色授权、限时限行、写操作被拒、审计同步到 OM。

**Independent Test**：spec US3；quickstart 场景 4–8；SC-010、SC-011。

### Tests for User Story 3 ⚠️

- [X] T065 [P] [US3] 测试（Red），按 `contracts/agent-data-tools.md` §0 分层（宪法 VIII）：平台工具（`doris_ctx_sql`）在 `deploy/components/mcp-toolbox/tests/test_agent_tools.py`（cluster），并断言默认配置不含测试库的名称、地址或账号；测试环境工具（`list_objects`、`doris_dw_sql`、`mes_sql`、`qms_sql`）在 `testdata/tests/cluster/test_agent_data_tools.py`。每个工具对真实数据库调用成功，结果与只读账号直接执行同一语句一致（SC-010）；四个 `*_sql` 工具执行 INSERT、UPDATE、DELETE、CREATE 均失败且数据无变化（FR-037）；超过 30 秒的查询被取消；返回超过 1000 行时实际返回 1001 行用于截断判定（FR-036）
- [X] T066 [P] [US3] 测试（Red）：`deploy/components/ai-gateway/tests/test_policies.py` 只断言平台工具（OM 只读工具、`list_objects`、`doris_ctx_sql`）的角色规则；T005 确认的完整「角色 × 工具」矩阵（含 `doris_dw_sql`、`mes_sql`、`qms_sql`）放在 `testdata/tests/cluster/test_agent_role_matrix.py`，逐项断言允许 / 拒绝；拒绝也写入访问日志
- [X] T067 [P] [US3] 测试（Red）：`testdata/tests/cluster/test_agent_readonly_accounts.py`——MES / QMS 只读查询账号只有 SELECT，限制设置生效（`max_execution_time`、`statement_timeout`、`default_transaction_read_only`）；Doris 账号 `query_timeout=30`、`sql_select_limit=1001`
- [X] T068 [P] [US3] 测试（Red）：`services/bff/tests/unit/test_audit_sync.py`——按 `contracts/audit-to-om.md` §2 把网关审计行映射为 `mcpExecution`（必填 `server`、`serverId`、`timestamp`、`status`；`executedBy` 格式；SQL 截断到 2000 字符；`metadata.audit_key = <trace_id>:<序号>`）；只同步 toolbox 后端；按 audit_key 幂等；日志后端或 OM 不可用时以非零退出并输出告警日志
- [X] T069 [P] [US3] 测试（Red）：`apps/web/src/__tests__/agent-results-table.test.tsx`——Toolbox 输出（每行一个 JSON 文本块）适配为 `result-types` 的 table；1001 行时只显示前 1000 行并提示「已达行数上限」；来源区显示数据源、表、行数、查询时间与审计编号（trace_id）；查询失败（超时、只读拒绝、无权限）显示真实错误，不显示部分结果（FR-039）
- [X] T070 [US3] 集成测试（cluster，Red）：`services/bff/tests/integration/test_agent_data_cluster.py`——engineer1 与 admin1 各提一个 MES 统计、一个 QMS 问题、一个 Doris 明细；结果与直接查询一致；按规则无权的一方被拒且无数据；2 分钟内在 OM `GET /api/v1/mcpExecutions` 按 trace_id 查到记录（SC-010、SC-011）

### Implementation for User Story 3

- [X] T071 [US3] 数据库账号与限制：`testdata/deploy/mes`、`testdata/deploy/qms` 新建只读查询账号与限制，凭证加入 `testdata/deploy/secrets.sh` 与云端 values；`deploy/components/doris/config/templates/_script.tpl` 为 `ctx_reader` 与 mock_dw 只读账号设置用户属性
- [X] T072 [US3] Toolbox 配置（按 contracts/agent-data-tools.md §0 分层，宪法 VIII）：平台默认 `deploy/components/mcp-toolbox/config/tools.yaml` 只增加 `doris_ctx_sql`，并把 001 的 `list_objects` 工具定义（含 `allowedValues: [equipment]`）移到测试环境配置（负责人 2026-12-03，宪法 VIII；001 的 `test_list_objects.py` 随之移到 `testdata/tests/cluster/`）；测试环境 `testdata/deploy/agent-data/` 新增数据源 `ctx-doris-dw`、`mock-mes`、`mock-qms` 与工具 `doris_dw_sql`、`mes_sql`、`qms_sql`，由 `make mock-data` / `make cloud-mock-data` 按 E7 结论叠加部署（描述均写明只读、30 秒、1000 行、单条语句）；`deploy/components/mcp-toolbox/tests/` 增加断言：默认配置不含测试库的名称、地址或账号；chart 注入新 Secret；`--telemetry-otlp` 指向 otel-collector；更新 `contracts/mcp/` 中的工具契约；E7 实测：限制以数据源 `queryParams` 设置；行数上限不用包装模板工具，按 contracts/agent-data-tools.md §2（负责人 2026-12-03）；QMS 用 `mock-qms-rw`（实现：测试环境层只在模拟源系统已部署时叠加——部署脚本检测 mock-mes 后设置 CTX_AGENT_TESTENV=1；网关规则以占位行替换追加）
- [X] T073 [US3] 网关规则：T005 确认的规则分两层写入——平台工具（OM 只读工具、`list_objects`、`doris_ctx_sql`）的规则写入 `deploy/components/ai-gateway/config/config.yaml`；`doris_dw_sql`、`mes_sql`、`qms_sql` 的规则写入 `testdata/deploy/agent-data/`，「角色 × 工具」完整矩阵测试放在 `testdata/tests/cluster/`；E7 实测：规则用 `mcp.tool.target` 与 `mcp.tool.name` 判断，OM 后端配置 `backendAuth: passthrough`
- [X] T074 [US3] 结果适配：`apps/web/src/features/agent/results/adapters.ts`（工具名 → 结果类型：Toolbox → table，OM `get_entity_details` → table，`get_entity_lineage` → lineage，其他 → unknown）与 `results/ResultTable.tsx`
- [X] T075 [US3] 审计同步作业：`services/bff/src/contexture_bff/jobs/audit_sync.py`（登记 Toolbox 为 `mcpService` / `mcpServer`，网关审计 → `mcpExecution`）；`deploy/charts/bff/templates/audit-sync-cronjob.yaml`（每分钟运行）；OM 专用服务账号及仅含 mcpExecution Create、mcpServer Create / Edit 的角色，配置写入 `deploy/components/openmetadata/`；E8 实测：先解析 OpenSearch 中的 `body`；映射按 contracts/audit-to-om.md §2 修订后的 OM 实际 schema（DOKS 实测：一次 Agent 取数约 90 秒内按 trace 写入 OM 且只有 1 条；偏差：以 OM 机器人令牌写入，专用最小权限账号待后续，记入 acceptance.md）
- [ ] T076 [US3] e2e：`tests/e2e/agent-data.spec.ts`（统计问题出表格、截断提示、无权限提示、写请求被拒）（已编写；DOKS 运行受阻：测试会话的 runner Pod 不回收导致集群容量耗尽，新会话沙箱 300 秒内无法启动，待负责人决定清理方式后重跑）

**Checkpoint**：Agent 可按角色查数，审计在网关与 OM 都能查到。

---

## Phase 6: User Story 4 - 以真实身份使用 Agent，权限和执行边界由服务端保证 (Priority: P1)

**Goal**：跨用户隔离、身份头不被信任、委托身份失效处理、执行与分享能力服务端拒绝、退出后旧请求失效。

**Independent Test**：spec US4；quickstart 场景 9；SC-005、SC-006。

### Tests for User Story 4 ⚠️

- [X] T077 [P] [US4] 集成测试（cluster，Red）：`services/bff/tests/integration/test_agent_security_cluster.py`——engineer1 的会话 ID 由 admin1 经代理与助手接口访问（列表、读取、发送、流）全部拒绝；伪造 `X-Forwarded-Email` 无效；直接请求 Omnigent 的拒绝清单与分享接口返回 403；退出后旧 Cookie 的请求返回 401，进行中的 MCP 调用因主体令牌接口返回 401 而失败；在 Keycloak 中移除 engineer1 的某角色后，新委托令牌生效时网关按新角色拒绝（spec 边界情况「角色变更」）（FR-018、FR-021、FR-022、FR-023）（DOKS 实测 7 项通过；首次运行发现 BFF 镜像缺少策略文件导致代理 500，已修复并加镜像内容测试）
- [X] T078 [P] [US4] 测试（Red）：`apps/web/src/__tests__/agent-auth-states.test.tsx`——收到 `auth.session_expired` 时显示「登录已过期」与「重新登录」，会话与消息保留；切换账号或退出时清空 agent 相关 react-query 缓存与助手状态（FR-015、FR-020）
- [X] T079 [P] [US4] 测试（Red）：`services/bff/tests/integration/test_agent_audit_cluster.py`——每次 OM MCP 与 Toolbox 调用在网关访问日志中可按人、Agent、trace_id 查到（SC-006、FR-024）

### Implementation for User Story 4

- [X] T080 [US4] 助手与工作台的登录过期处理：`apps/web/src/features/agent/AuthExpiredBanner.tsx`，并在 `apps/web/src/auth/` 的会话结束钩子中清理 agent 缓存
- [X] T081 [US4] Omnigent 工具错误映射：`extensions/omnigent-plugins/src/contexture_omnigent/mcp_headers.py` 的“登录已过期”错误以可识别的错误条目返回给会话；BFF `api/assistant.py` 将其映射为 `auth.session_expired`（实现：提供器的 SessionExpired 消息带「织境登录已过期」，工具输出原样经 BFF 透传，前端识别后显示登录过期并保留会话；BFF 不需另做映射）

**Checkpoint**：SC-005 的越权与执行边界测试全部拒绝。

---

## Phase 7: User Story 5 - 中断、停止、错误时如实反馈并能恢复 (Priority: P2)

**Goal**：停止生成、断线重连去重、服务不可用与 OM 读取失败的真实错误显示。

**Independent Test**：spec US5；quickstart 场景 10；SC-004、SC-008。

- [X] T082 [P] [US5] 测试（Red）：`apps/web/src/__tests__/agent-recovery.test.tsx`——停止后保留已生成内容并标注「已停止生成」，进行中工具标为已取消；断线时显示「连接中断，正在重连」并禁止发送；恢复时先订阅流再读快照，按条目 ID 去重，同一消息只显示一次；`agent.unavailable` 显示错误码、请求编号与「重试」；工具失败时不显示基于该资产的回答（FR-010、FR-014、FR-025）
- [X] T083 [P] [US5] 集成测试（cluster，Red）：`services/bff/tests/integration/test_agent_recovery_cluster.py`——生成中 interrupt 后服务端会话停止该轮；在两个连接中对同一会话发送消息后，另一连接经快照恢复且不重复（spec US5 场景 5）；停掉 Omnigent 时助手接口返回 502 `agent.unavailable`
- [X] T084 [US5] 实现 `apps/web/src/features/agent/useSessionStream.ts`（订阅、快照、去重、重连退避）、停止按钮与错误状态组件 `AgentErrorBanner.tsx`；BFF `POST …/interrupt` 在 `api/assistant.py` 中实现（实现在 useAgentSession.ts：流事件触发重读快照，断线显示重连并禁止发送，恢复后补齐；未另建 useSessionStream.ts）
- [ ] T085 [US5] 性能测量：在 `tests/e2e/agent-assistant.spec.ts` 中加入计时断言（发送后 2 秒内出现处理中反馈；单资产元数据提问 30 秒内完成；断网恢复 30 秒内补齐），首个会话的沙箱冷启动按 E3 结论单独记录（SC-002、SC-004）（已编写；DOKS 运行受阻：测试会话的 runner Pod 不回收导致集群容量耗尽，新会话沙箱 300 秒内无法启动，待负责人决定清理方式后重跑）

---

## Phase 8: User Story 6 - 从「新建对话」与「Agent 工作台」入口直接使用 Agent (Priority: P2)

**Goal**：开放两个一级入口；新建对话页发起会话并在工作台打开；最近对话列表。

**Independent Test**：spec US6；quickstart 场景 11。

- [X] T086 [P] [US6] 测试（Red）：`apps/web/src/__tests__/agent-newchat.test.tsx`——「新建对话」页有问题输入、Agent 选择（只有默认 Agent，D2）、「开始对话」；开始后跳转 `/agents/workbench/c/{id}` 且首条消息为输入内容；最近对话按更新时间列出自己的会话；加载中、空状态、失败（错误码、请求编号、重试）（FR-003）
- [X] T087 [P] [US6] 更新 `apps/web/src/__tests__/navigation.test.tsx` 与 `shell-pages.test.tsx`：「新建对话」「Agent 工作台」不再是未开放状态
- [X] T088 [US6] 实现 `apps/web/src/pages/NewChatPage.tsx` 与路由 `/agents/new`；`layout/navigation.ts` 中「新建对话」改为开放
- [ ] T089 [US6] e2e：`tests/e2e/agent-newchat.spec.ts`（发起 → 工作台打开；工作台中新建项目并把会话归入项目）（已编写；DOKS 运行受阻：测试会话的 runner Pod 不回收导致集群容量耗尽，新会话沙箱 300 秒内无法启动，待负责人决定清理方式后重跑）

---

## Phase 9: User Story 7 - 用织境结果组件展示四类结构化结果 (Priority: P3)

**Goal**：表格（US3 已交付）、血缘子图、对象卡片、口径差异，以及空结果与未知类型的退化显示。

**Independent Test**：spec US7；quickstart 场景 12；SC-007。

- [X] T090 [P] [US7] 测试（Red）：`apps/web/src/__tests__/agent-results.test.tsx`——用测试夹具按 `contracts/schemas/result-types.json` 渲染 lineage（以中心实体为中心，节点可跳转资产页）、object_card、metric_diff（差异高亮），以及空结果与 unknown（原文显示且不报错）；夹具渲染时显示「组件样例 · 非实际查询结果」（FR-026～FR-028）
- [X] T091 [P] [US7] 测试（Red）：`packages/ui` 或 `apps/web` 中对 `result-types.json` 的夹具做 schema 校验（vitest + ajv，若已有 schema 校验工具则复用，不新增依赖）（实现：前端没有 schema 校验工具，按“不新增依赖”放在 BFF 契约测试中用已有的 jsonschema 校验夹具）
- [X] T092 [US7] 实现 `apps/web/src/features/agent/results/ResultLineage.tsx`、`ResultObjectCard.tsx`、`ResultMetricDiff.tsx`、`ResultUnknown.tsx`，以及 `results/ResultView.tsx` 分发
- [X] T093 [US7] `/__dev/ui` 样例：`apps/web/src/pages/UiExamplesPage.tsx` 增加结果组件样例区（只用测试夹具，标注样例）；更新 `ui-examples.test.tsx`
- [X] T094 [US7] 可行性记录：在 research.md R12 补充工作台内渲染织境组件的评估结论（官方扩展点与限制，FR-029）

---

## Phase 10: Polish & Cross-Cutting Concerns

- [X] T095 [P] 文档：`docs/architecture/platform-architecture.md`（Omnigent 与云端沙箱、BFF 代理、取数链路、审计同步）、`README.md` 组件清单、`third_party/omnigent/UPSTREAM.yaml`（image_version 与 patches）、ADR-0002 / ADR-0003 补充 007 落地说明
- [X] T096 [P] 原型同步：按实现中确认的 Agent 名称与角色规则更新 `prototype/index.html` 与 `prototype/README.md` 的示例说明（示例仍标注为示例）
- [ ] T097 `make lint`、`make test`、`pnpm --filter @contexture/web test`、`make coverage-check DIFF_BASE=main`（新增与修改代码行覆盖率 ≥ 80%）、`make components-check`、`make patches-check` 全部通过
- [ ] T098 云端全量验证：`make cloud-deploy`（用流水线基于指定提交构建的镜像，宪法部署约束）、`make cloud-test`、`make cloud-e2e`、各组件 `smoke.sh` 通过；结果与失败原因如实记录
- [ ] T099 编写 `specs/007-agent-workbench/acceptance.md`：前置条件与数据准备、预计用时、逐步操作（quickstart 场景 1–12，命令可直接复制）、每步预期、与用户故事和成功标准的对应、开发方自动化验证结果、已知限制（工作台英文界面；上游入口可见但服务端拒绝；工作台内不渲染织境组件；授权只到角色级；Doris 不使用专用资源组；审计同步到 OM 有分钟级延迟；沙箱冷启动时间；对公网开放组件与测试账号的风险）、验收记录表
- [ ] T100 验收前确认集群状态与费用：记录本特性新增的云资源（每个活跃会话一个 runner Pod）；验收结束提醒负责人执行 `make cloud-stop CONFIRM=yes`

---

## Dependencies & Execution Order

- **Phase 1** → **Phase 2**。Phase 2 内部：T005–T007 已完成；T008–T015 按 E3 → E1 → E2 / E4 / E5 / E6 → E7 / E8 的顺序进行（E3 提供实验环境）；T016 汇总并经负责人确认后，才开始 T018 及以后的任务。
- **Phase 2 公共基础**（T018–T046）阻塞所有用户故事；其中 Keycloak（T022–T023）先于 Omnigent 与凭证（T024–T040），网关（T041–T042）依赖 E4 / E5 结论。
- **US1（Phase 3）** 是 MVP，依赖 Phase 2。
- **US2（Phase 4）** 依赖 US1 的助手（T051–T053）。
- **US3（Phase 5）** 只依赖 Phase 2，可与 US1 / US2 并行；T074 的结果适配被 US7 复用。
- **US4（Phase 6）** 依赖 US1、US2（被测接口已存在）。
- **US5、US6** 依赖 US1、US2；**US7** 依赖 US3 的适配器（T074）。
- **Phase 10** 在全部故事完成后进行；T099 之前必须完成 T097、T098。

## Parallel Opportunities

- Phase 1：T002、T003、T004 并行。
- Phase 2：T018–T021 契约并行；T024 / T026 / T030 / T037 / T039 / T043 / T045 测试编写并行。
- US1：T047–T050 测试并行；T052 与 T051 并行。
- US3：T065–T069 测试并行；Toolbox（T072）与网关（T073）可并行。
- US7 与 US5 / US6 可并行（文件不同）。

### Parallel Example: User Story 3

```bash
# 同时编写失败测试：
T065 deploy/components/mcp-toolbox/tests/test_agent_tools.py
T066 deploy/components/ai-gateway/tests/test_policies.py
T067 testdata/tests/test_agent_readonly_accounts.py
T068 services/bff/tests/unit/test_audit_sync.py
T069 apps/web/src/__tests__/agent-results-table.test.tsx
```

## Implementation Strategy

1. **先实验，后实现**：Phase 2 的 E1–E8 决定 plan 能否定稿与工期（FR-030）。任何一项失败，先改设计并报负责人，不带着未验证的假设写生产代码。
2. **MVP = US1**：资产 → 带上下文提问 → 真实回答与来源，可单独演示。
3. **联动演示门槛 = US1 + US2**（SC-001）。
4. **负责人新增的取数需求 = US3**，可与 US1 / US2 并行推进。
5. **安全收口 = US4**，随后是 US5、US6 的体验完善与入口开放，US7 的组件补齐。
6. 每完成一个故事，在 DOKS 上跑对应的 cluster 与 e2e 测试；全部完成后进入 Phase 10，编写 acceptance.md 交负责人验收。

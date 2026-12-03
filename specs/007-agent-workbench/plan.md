# Implementation Plan: Agent 工作台与页面助手（Agent Workbench & Page Assistant）

**Branch**: `007-agent-workbench` | **Date**: 2026-12-02 | **Spec**: [spec.md](spec.md)

**Input**:
- 规格：`specs/007-agent-workbench/spec.md`，含 2026-12-02 的 clarify 与“plan 前更正”
- 原型：`prototype/index.html`（负责人 2026-12-02 确认，D1–D8 = A）
- 调研：[research.md](research.md)，依据 Omnigent v0.18.0（2026-12-03 升级到 v0.24.0 并重跑实验）、OM 2.0.3 源码与仓库现状

**状态**：**定稿（负责人 2026-12-03 确认）**。research §3 的 E1–E8 已在 DOKS 实测：E5 部分通过（无模型 key），其余通过；偏差与处理见 [evidence/spike.md](evidence/spike.md)。复估工期约 5 周（research §3），负责人 2026-12-03 确认，可开始 T018 及以后的生产实现。

## Summary

织境开放「新建对话」与「Agent 工作台」两个入口，并在数据资产页加入自建的页面助手。三者使用同一个 Omnigent 服务端会话。Agent 以用户身份读取 OM 元数据，并经 001 已部署的 AI 网关按角色只读查询 Doris 与模拟 MES / QMS。

技术路线：

1. **Omnigent 部署**（R1、R8）：
   - 新增 `omnigent` 组件，从 `ctx/v0.24.0` 构建镜像，叠加 `extensions/omnigent-plugins`；
   - 自有启动模块用官方 `create_app(auth_provider=…)` 注入 Keycloak JWT 校验，并加上 ASGI 拒绝中间件；
   - Agent 在云端托管沙箱中执行：官方 `kubernetes` 提供方按会话在 `omnigent-sandboxes` 命名空间启动受限 runner Pod，没有终端，NetworkPolicy 只放行服务端、网关、Keycloak 与 BFF 内部接口；
   - 使用 PostgreSQL（复用 CNPG 集群）。
2. **BFF**（R2–R6、R10）：
   - 工作台代理：`/bff/v1/agent/omnigent/*`，覆盖 HTTP、SSE、WebSocket，按白名单放行；
   - 页面助手门面：`/bff/v1/assistant/*`，用原始 REST 调 Omnigent，并拼装页面上下文前缀；
   - 集群内主体令牌接口：供 Agent 凭证提供器取用户令牌；
   - 审计同步作业：CronJob，复用 BFF 镜像。
3. **委托凭证**（R6）：
   - 最小补丁：给 Omnigent 的 MCP 请求头增加扩展点；
   - 提供器以 Agent 自己的 Keycloak 客户端交换令牌（`sub` = 人，`azp` = Agent），令牌只在内存中。
4. **取数**（R9）：
   - Toolbox 增加 MES / QMS 数据源；四个数据源各开一个只读 SQL 工具与只读账号（不做预定义查询）；
   - 网关增加 OM MCP 后端、角色 → 工具规则、OM 写工具拒绝；
   - 30 秒 / 1000 行的限制落在数据库账号与语句上。
5. **模型**（R7）：经网关模型入口，网关为 Omnigent 配一把虚拟 key，服务商 key 只在网关。
6. **Web**（R12、R13）：
   - `features/agent/`：助手、新建对话、工作台挂载 `OmnigentApp`；
   - 结果组件按结果类型契约渲染；
   - 资产页选中项提升到 `AssetsCriteriaProvider`。
7. **治理**（R10）：Toolbox 登记为 OM `mcpServer`；网关审计同步写入 OM `mcpExecution`。

## Technical Context

**Language/Version**：
- Python 3.12：`services/bff`、`packages/py-core`、`extensions/omnigent-plugins`
- TypeScript 5.7 / React 18.3.1 / React Router 7.18.2 / Vite 8.3.4：`apps/web`
- Omnigent v0.24.0：Python 服务端，Web 嵌入产物

**Primary Dependencies**：
- 后端：FastAPI、Pydantic v2、httpx（沿用）；WebSocket 代理用 `websockets`，若 Starlette / httpx 已满足则不新增
- 前端：@tanstack/react-query 5.101.2（沿用）；Omnigent 嵌入产物 `omnigent-embed.js` / `.css`，由 CI 从锁定源码构建，不入库
- 平台：
  - Omnigent v0.24.0（新增）；
  - agentgateway v1.6.0、MCP Toolbox 1.14.0（沿用，改配置）；
  - Keycloak 26.8.0（新增 2 个客户端）；
  - OpenMetadata 2.0.3（沿用；内置 MCP 已由 ADR-0012 批准）；
  - Doris 4.1.5、CNPG PostgreSQL（沿用）

**Storage**：
- 不新增织境表。
- Omnigent 使用自己的 PostgreSQL 库 `omnigent` 与工件存储卷。
- 审计正本在网关日志，同步到 OM 的 `mcpExecution`。

**Testing**：
- pytest：
  - 单元；
  - 契约（jsonschema + `bff.yaml`；代理白名单数据驱动）；
  - 集成：Testcontainers 启 Keycloak 与 PostgreSQL；Omnigent 用同版本镜像起容器，测 AuthProvider 与中间件；
  - cluster：真实网关、Toolbox、OM、Doris、MES / QMS。
- vitest + Testing Library：助手、结果组件、前缀解析、去重。
- Playwright：助手、工作台、新建对话；视口 1280 / 768 / 390。
- 断言只依据测试夹具与真实环境数据，不用原型数值。

**Target Platform**：Kubernetes（DOKS 开发环境；本地 kind 保持可部署）；helmfile 组件。

**Project Type**：Web 应用（`apps/web` + `services/bff`），另有第三方组件集成（Omnigent、网关、Toolbox 的配置与扩展）。

**Performance Goals**（SC-002 / SC-004）：
- 发送后 2 秒内出现处理中反馈；
- 单资产元数据提问 30 秒内答完；
- 断网恢复 30 秒内补齐消息。

**Constraints**：
- 浏览器只调用 BFF；
- Agent 的取数与模型调用只经 AI 网关；
- 只读；30 秒 / 1000 行；
- 终端、代码执行、定时执行、分享关闭，并由服务端拒绝；
- 令牌不进浏览器、不落盘；
- 新增和修改代码的行覆盖率 ≥ 80%。

**Scale/Scope**：
- 单租户；3 个测试账号；1 个默认 Agent；
- 7 个用户故事、41 条功能需求、11 条成功标准。

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*（宪法 v2.5.0）

| 条款 | 结论 | 依据 |
| --- | --- | --- |
| I 测试驱动 | PASS | 每块按“契约 → 契约测试（Red）→ 实现”推进；代理白名单与拒绝清单用数据驱动测试先行；网关的「角色 × 工具」矩阵测试先于规则修改；集成测试使用真实 Keycloak、PostgreSQL、Omnigent 镜像与 cluster 环境，不用 mock 代替被集成的系统；保留测试先行的提交顺序 |
| II 微服务与契约优先 | PASS（说明） | **新增 Omnigent 服务**：ADR-0002 / 0003 已定，属于开源组件以服务方式集成，不是自建服务。织境侧不新增服务：代理、门面、主体令牌接口都放在 BFF 边界内（浏览器会话与外部服务适配），审计同步是 BFF 镜像的 CronJob。契约先行：`bff.yaml` 0.3.0 → 0.4.0（只增不改），新增 `result-types.json`、代理清单、取数工具契约。跨服务只使用公开接口：Omnigent REST、OM REST、MCP |
| III 开源优先与许可 | PASS | 复用 Omnigent（Apache-2.0）、agentgateway / Toolbox（Apache-2.0，已在清单中）、OM AI 治理 REST（Apache-2.0）。OM 内置 MCP 为 CCL，已在 ADR-0012 的批准例外内，不对外提供在线服务。不采用官方 `omnigent-client`（依赖体积），也不采用官方 Doris MCP（R9）。不复制上游 UI |
| IV 最小权限与审计 | PASS（v2.4.1 Phase 1 例外） | Omnigent 的用户识别只信 Keycloak 签名令牌（R1）。Agent 以自己的客户端交换委托令牌（`sub` = 人，`azp` = Agent，受众为网关），令牌不落盘（R6）。取数按 Keycloak 角色授权到工具（宪法 v2.4.0 新增例外条款）。每次取数在网关记审计，并同步到 OM（R10）。OM 写工具在网关拒绝，Phase 1 只读。主体令牌接口只对集群内 Agent 客户端开放，每次调用都记审计 |
| V 可观测性 | PASS | BFF 使用 `traced_client` 并注入 traceparent；网关已有 OTel，Toolbox 以 `--telemetry-otlp` 输出。Omnigent 的 OTel 完整接入属于 012（spec 范围外），007 只要求 Omnigent 日志为 JSON、带请求 trace 头。审计同步作业输出结构化日志 |
| VI 以服务集成、定制分级 | PASS（含一个待批准补丁） | 用户识别、中间件、启动模块都走官方扩展点（`create_app(auth_provider)`、ASGI 包装）。分享、品牌只改配置。**MCP 请求头扩展点需要一个最小补丁**（R6）：只加扩展缝隙，功能实现放在 `extensions/omnigent-plugins`；在 `PATCHES.md` 登记并先向上游提 issue。E4 实测之后再实施 |
| VII 数据模型复用 | PASS | 不新增实体或表。会话与消息的正本在 Omnigent；MCP 治理与执行记录复用 OM 原生实体；页面上下文写在消息正文里（R5）。DTO 与正本的映射见 data-model.md |
| VIII 平台通用 | PASS | 不写针对特定数据的处理逻辑：Agent 自行编写只读 SQL。平台默认配置只含 `ctx-doris` 与 OM 工具；MES、QMS、`mock_dw` 的数据源、工具、账号与角色规则放在 `testdata/deploy/agent-data/`，不进入交付物（contracts/agent-data-tools.md §0）。默认配置不含测试库名称由契约测试断言 |
| 部署约束（Phase 1 单租户 / DOKS） | PASS | 单租户，`tenant_id` 为部署常量；DOKS 环境只放模拟数据；模型 key 与凭证只放在 Secret 与开发机上不入库的配置里；对公网开放的组件只有经 BFF 的入口 |
| 开发流程：原型先行与真实数据 | PASS | 原型已确认，并与 spec 同步（更正后的工具名与预设已更新）。所有回答、数据、会话都来自 Omnigent / OM / 数据库；出错时显示真实错误码，不回退到示例。对象卡片与口径差异只用测试夹具并标注为样例（FR-028） |
| 开发流程：acceptance.md | PASS | tasks 的最后阶段编写，写入已知限制：工作台英文界面、上游入口可见但服务端拒绝、工作台内不渲染织境组件、Phase 1 授权只到角色级、审计同步存在延迟 |

**门禁结论**：PASS，可以进入 Phase 1。上表“待批准补丁”与“实验未执行”两项不算违反条款，但实施前必须完成 E1–E8；补丁需在 PATCHES.md 登记。

**Post-design re-check（Phase 1 后）**：契约只新增接口，数据模型没有新增持久化内容，quickstart 不依赖示例数据。结论不变。

### 开源服务与组件清单（宪法 III）

| 组件 | 版本 | 许可 | 用途 | 部署单元 | 可替换方案 |
| --- | --- | --- | --- | --- | --- |
| Omnigent（server + 托管沙箱 runner + embed） | v0.24.0（`v0.24.0-ctx.1`，含 MCP 请求头扩展点补丁） | Apache-2.0 | Agent 会话、在 Kubernetes 托管沙箱中执行、完整工作台 | `omnigent`、`omnigent-sandboxes`（新增） | LangGraph Platform、自建运行时 |
| agentgateway | v1.6.0 | Apache-2.0 | MCP 网关 + 模型网关、按角色授权、审计 | `ai-gateway` | Agent Router |
| MCP Toolbox for Databases | 1.14.0 | Apache-2.0 | 只读取数工具（Doris、MySQL、PostgreSQL） | `mcp-toolbox` | Apache Doris MCP、厂商 MCP |
| OpenMetadata Server / 内置 MCP | 2.0.3 | Apache-2.0 / CCL 1.0（ADR-0012 例外） | 元数据、MCP 治理与执行记录 / 元数据工具 | `openmetadata` | DataHub |
| Keycloak | 26.8.0 | Apache-2.0 | 身份、令牌交换、Agent 客户端 | `keycloak` | 其他 OIDC IdP |
| Doris / MySQL / PostgreSQL | 4.1.5 / 8.4.13 / 17.6 | Apache-2.0 / GPL-2.0（仅测试数据，不交付） / PostgreSQL | 被查询的数据 | `doris`、`mock-sources` | — |
| FastAPI / httpx / React / react-query | 锁定 | MIT / BSD | BFF / Web | `services/bff`、`apps/web` | — |

## Project Structure

### Documentation (this feature)

```text
specs/007-agent-workbench/
├── spec.md
├── plan.md               # 本文件
├── research.md           # Phase 0：决定 R1–R14、实验 E1–E8
├── data-model.md         # Phase 1：正本位置、页面上下文前缀
├── quickstart.md         # Phase 1：验证指南
├── contracts/
│   ├── bff-agent.yaml               # BFF 新增接口（合并进 contracts/openapi/bff.yaml）
│   ├── （result-types 已移入 contracts/schemas/result-types.json，T019）
│   ├── omnigent-proxy.md            # 代理白名单与服务端拒绝清单
│   ├── agent-data-tools.md          # Toolbox 工具、角色规则、限制
│   └── audit-to-om.md               # 审计同步与 Toolbox 登记
├── evidence/             # 实验 E1–E8 的记录（tasks 第一阶段产出）
├── checklists/requirements.md
├── prototype/
└── tasks.md              # 由 $speckit-tasks 生成
```

### Source Code (repository root)

```text
extensions/omnigent-plugins/            # 新增 Python 包 contexture_omnigent
├── src/contexture_omnigent/
│   ├── launcher.py         # 复刻官方 entrypoint 装配，注入 auth_provider 与中间件
│   ├── auth.py             # KeycloakAuthProvider（复用 contexture_core.auth.TokenVerifier）
│   ├── guard.py            # ASGI 拒绝中间件（读取共享拒绝清单）
│   └── mcp_headers.py      # MCP 请求头提供器：主体令牌 → Agent 客户端交换（R6）
├── agents/genius/agent.yaml
└── tests/

third_party/omnigent/
├── PATCHES.md              # 登记 MCP 请求头扩展点补丁（E4 通过后）
└── build/                  # 镜像与嵌入产物构建脚本

services/bff/src/contexture_bff/
├── api/agent_proxy.py      # /bff/v1/agent/omnigent/*（HTTP / SSE / WS）
├── api/assistant.py        # /bff/v1/assistant/*
├── api/internal_tokens.py  # /bff/internal/v1/agent-subject-token
├── adapters/omnigent.py    # 原始 REST 客户端
├── agent_context.py        # 页面上下文前缀拼装与解析
├── proxy_policy.py         # 白名单 / 拒绝清单（与 guard.py 共用的数据文件）
└── jobs/audit_sync.py      # 网关审计 → OM mcpExecution；Toolbox 登记

apps/web/src/
├── features/agent/         # AssistantPanel、ContextAttach、MessageList、ToolCallBlock、SourceList、results/*
├── pages/NewChatPage.tsx、pages/WorkbenchPage.tsx
├── features/assets/criteria.tsx   # 增加选中项
└── layout/navigation.ts    # 开放 new / agents 入口

contracts/openapi/bff.yaml（0.4.0）、contracts/schemas/result-types.json

deploy/components/
├── omnigent/               # 新增：chart、values、config（branding、sharing off、agents、sandbox: kubernetes）、沙箱命名空间 / RBAC / NetworkPolicy、tests/smoke.sh
├── ai-gateway/config/config.yaml   # 平台默认：OM 后端、平台工具角色规则、llm apiKey
├── mcp-toolbox/config/tools.yaml   # 平台默认：ctx-doris（doris_ctx_sql）；list_objects 移入 testdata/deploy/agent-data/
└── keycloak/config/        # contexture-omnigent、contexture-agent-default 客户端与受众映射
deploy/charts/bff/          # audit-sync CronJob、内部接口 Service（不挂入口路由）
testdata/deploy/            # MES / QMS 只读查询账号与限制
testdata/deploy/agent-data/ # 测试环境：mock_dw / MES / QMS 数据源、工具与角色规则（宪法 VIII，不进入交付物）
.github/workflows/cloud-images.yml  # omnigent 镜像与 embed 产物
```

**Structure Decision**：沿用 Web 应用结构（`apps/web` + `services/bff`）。Omnigent 的定制放在 `extensions/omnigent-plugins`（宪法 VI 第二级）；补丁只加缝隙，登记在 `third_party/omnigent/PATCHES.md`；部署按 `deploy/components/<组件>` 惯例。

## Complexity Tracking

| 偏离或新增 | 为什么需要 | 更简单的方案为何不行 |
| --- | --- | --- |
| 云端托管沙箱（每个会话一个 runner Pod） | Omnigent 会话必须绑定 runner；负责人 2026-12-02 决定使用云端沙箱 | 共享常驻 runner 没有会话间隔离；第三方云沙箱会让数据出集群 |
| Omnigent 自有启动模块 | 官方启动器写死了身份提供器，而签名身份是宪法 IV 的要求 | header 模式不验签；按 HS256 自签会话令牌属于未公开用法 |
| 对 Omnigent 的最小补丁（MCP 请求头扩展点） | 需要按会话动态注入短期委托令牌（FR-019） | 静态请求头会把短期令牌长期写进 Agent 包，计划明确禁止 |
| BFF 主体令牌内部接口 | 只有 BFF 在服务端持有用户令牌，Agent 交换时需要主体令牌 | 由 BFF 代为交换会让 `azp` 变成 BFF，违反宪法 IV |
| 审计同步 CronJob | 负责人要求在 OM 中可查（clarify Q2） | 网关不能直接写 OM；OM 的采集连接器不读审计 |

# Implementation Plan: AI 视图外壳与信息架构（AI Shell）

**Branch**: `042-ai-shell` | **Date**: 2026-12-16 | **Spec**: [spec.md](spec.md)

**Input**:
- 规格：`specs/042-ai-shell/spec.md`（含负责人 2026-12-16 决定：D1–D11、系统默认 Persona 视为未选择、残留默认 Persona 选 P2）
- 原型：`prototype/index.html`，确认基线 `dd839fa`
- 对照登记：[om-parity.md](om-parity.md)（§1.1 源码依据、§3 路由、§5.1 接口核对）

## Summary

用 OM 2.1.1 AI 视图的组织方式替换 004 外壳：左侧模块化侧栏（主栏 / 图标条、二级面板 / 二级图标条），一级模块为首页、探索、连接、治理、上下文中心；
用户卡片与菜单承载当前领域、当前 Persona、设置（Persona 导航）与退出；个人空间入口带待办徽标。同时交付 BFF 调用 OM 的三条公共规则，供后续特性复用。

技术路线：

1. **BFF**（research R3–R9、R12–R13）：
   - 新增 `api/shell.py` 与 `adapters/om_shell.py`：会话初始化、Persona 选择 / 稍后、领域列表与应用、Persona 侧栏定制读写、待办数，共 6 个接口。
   - `adapters/om_client.py` 增加请求作用域（会话中的当前 Persona 与当前领域，经 `contextvars` 传入）、Persona 头、按请求语义的领域过滤、写结果识别 `request_write()`。
     005/006 的现有调用无须改签名即获得规则。
   - 会话行增加 `persona_id`、`persona_state`、`domain_fqn` 三列（迁移 `0002`）。不新增服务与业务表。
2. **契约**：`contracts/openapi/bff.yaml` 0.3.1 → 0.5.0（原计划 0.4.0；044 先合入占用 0.4.0，同步 main 时顺延），只增：6 个 `/bff/v1/shell/*` 接口与公共 `WriteOutcome`；`/bff/v1/me` 保留不变。
3. **Web**（research R10–R11）：
   - 新建 `apps/web/src/shell/`：侧栏、折叠状态、模块声明（取代 `navigation.ts` 的 `RouteEntry`）、用户卡片与菜单、首次选择、领域选择器、Persona 导航编辑器、
     个人空间页、公共反馈组件；删除全局页头。
   - 006 搜索框与面包屑移入探索页页头，浏览树移入探索页左侧栏；005 页面挂在“连接”下；路由按 FR-011。
   - `i18n/zh-CN.ts` 拆为 `i18n/zh-CN/*.ts` + 汇总导出，调用点不变。
4. **联调**：Persona、团队、领域的真实数据来自 044；集成测试与 e2e 经主协调会话使用云端集群。

## Technical Context

**Language/Version**：
- Python 3.12：`services/bff`
- TypeScript 5.7 / React 18.3.1 / React Router 7.18.2 / Vite 8.3.4：`apps/web`、`packages/ts-api`

**Primary Dependencies**：
- 后端：FastAPI、Pydantic v2、httpx、SQLAlchemy + Alembic（BFF，沿用）
- 前端：@tanstack/react-query 5.101.2；`@contexture/ui`（只复用，不修改）
- 契约与类型：openapi-typescript 7.13.0 / openapi-fetch 0.17.0
- 平台组件：OpenMetadata Server 2.1.1（`2.1.1-ctx.1`）、Keycloak（令牌交换）

**不新增任何运行时依赖。**

**Storage**：
- 正本在 OpenMetadata：用户的默认 Persona 与默认领域、Persona 侧栏定制（docStore）、领域、任务。
- BFF 库 `bff.sessions` 增加 3 个可空列（research R6），无新表。
- 折叠状态只在浏览器内存，不写本地存储（FR-003）。

**Testing**：
- Python：pytest 单元测试；契约测试（`services/bff/tests/contract`，`contract_helpers.check` + 扩展的 `om_fake.py`）；`-m cluster` 集成测试（真实 OM 2.1.1 + Keycloak + 044 数据）。
- 前端：vitest + Testing Library。
- 端到端：Playwright，1280 与 768 视口。
- 断言依据夹具与 OM 实际数据，不使用原型示例。

**Target Platform**：Kubernetes（本地 kind；云端 DOKS 开发环境），现有 Chart。

**Project Type**：Web 应用（`apps/web` + `services/bff`）。

**Performance Goals**：会话初始化 1 次请求（SC-002）；切换 Persona 后 2 秒内侧栏更新（SC-004）。

**Constraints**：
- 浏览器只调用 BFF；BFF 只调用 OM 公开 REST，全部以用户委托令牌（FR-059）；
- 不复制 OM UI 代码、样式、文案与图标（FR-006）；不修改 `packages/ui`；
- 新增和修改代码的行覆盖率不低于 80%。

**Scale/Scope**：5 个用户故事、54 条功能需求、12 条成功标准；Persona 与领域为少量岗位级数据（research R13）。

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*（宪法 v2.4.0）

| 条款 | 结论 | 依据 |
| --- | --- | --- |
| I 测试驱动 | PASS | 先合入契约、写契约测试与单元测试（Red）再实现；004/005/006 受影响的 Web 测试先改断言；集成测试用真实 OM / Keycloak（`-m cluster`），`om_fake` 只用于单元与契约测试；不 squash；覆盖率 ≥ 80% |
| II 微服务与契约优先 | PASS | 不新增服务：外壳会话与 OM 适配属于 BFF 既有边界（浏览器会话 API 与外部服务适配）。契约先行，`bff.yaml` 只增不改（0.5.0），`/bff/v1/me` 保留；BFF 只调用 OM 公开 REST |
| III 开源优先与许可 | PASS | 导航、定制、领域、任务全部复用 OM（Apache-2.0 服务端）。OM UI（CCL 1.0）只阅读行为并在 research 中注明出处，不复制代码、样式、文案与图标；模块标识等作为数据使用。不新增依赖。组件清单见下表 |
| IV 最小权限与审计 | PASS（阶段一例外） | 所有接口经 `require_web_context`（admin / ai-engineer，D9 由 044 决定），以 RFC 8693 用户委托令牌调用 OM；Persona 不改变权限，只决定呈现与 AI 上下文（FR-035）；当前 Persona 存于服务端会话，按 OM 最新持有集合核对，浏览器传值不作授权依据（FR-036、宪法“不依据未签名字段授权”）。写默认 Persona、默认领域与 Persona 定制均记结构化审计日志（用户、`tenant_id`、操作、目标、结果、trace_id，FR-062）。管理员写定制由 OM 自身权限判定 |
| V 可观测性 | PASS | 复用 `contexture_core.telemetry`（`traced_client`、JSON 日志含 trace_id 与 tenant_id）；6 个新接口各输出一条结构化日志 |
| VI 以服务集成、定制分级 | PASS | 只用 OM 公开接口与既有数据（docStore、用户字段），不改 OM 配置，不打补丁 |
| VII 数据模型复用 | PASS（含一项最小扩展） | 默认 Persona、默认领域、侧栏定制、领域、任务均用 OM 原生实体与字段（data-model §1）。唯一的持久化变化是在 BFF 自有会话行增加 3 个可空列：对应已确认需求 FR-056（当前 Persona 存于服务端会话、同一会话保留“稍后”）；OM 无“会话内当前 Persona”的服务端状态（OM 前端放在浏览器会话存储）；放在浏览器违反 FR-036 与宪法 IV；随会话生命周期删除，`domain_fqn` 只是 OM `defaultDomain` 的会话内缓存，每次初始化覆盖（research R6）。不新增表、实体或服务 |
| 部署约束（阶段一单租户） | PASS | 不涉及多租户；日志保留 `tenant_id`（部署常量） |
| 开发流程：原型先行 | PASS | 原型 `ed723a7` 与修订版 `dd839fa` 均经负责人确认并登记（om-parity 开头）；spec 已按原型写明界面与交互 |
| 开发流程：原型与真实数据边界 | PASS | 外壳中的 Persona、领域、待办数、计数全部来自 OM；读取失败显示真实错误或按 spec 静默降级（待办数、定制读取），不回退到示例数据 |
| 开发流程：acceptance.md | PASS | tasks 最后阶段编写 acceptance.md：044 数据前置、云端环境说明、领域过滤取舍（research R8 aggregate）、领域选择器规模限制（R13）、非管理员写定制权限实测结论 |

**Post-design re-check（Phase 1 后）**：契约只新增路径与 schema；数据模型只有会话行 3 列，已在 VII 说明；quickstart 无示例数据路径。全部 PASS。

### 开源服务与组件清单（宪法 III）

| 组件 | 版本 | 许可 | 用途 | 部署单元 | 可替换方案 |
| --- | --- | --- | --- | --- | --- |
| OpenMetadata Server | 2.1.1（`2.1.1-ctx.1`） | Apache-2.0 | 用户、Persona、docStore 定制、领域、任务；正本 | `openmetadata` | DataHub、Apache Atlas |
| Keycloak | 平台锁定版本 | Apache-2.0 | 用户身份与令牌交换 | `keycloak` | 其他 OIDC IdP |
| PostgreSQL | 平台锁定版本 | PostgreSQL License | BFF 会话库（新增 3 列） | `postgresql` | — |
| FastAPI / Pydantic / httpx / SQLAlchemy / Alembic | `uv.lock` 锁定 | MIT / BSD | BFF | `services/bff` | — |
| React / React Router / Vite / react-query | 18.3.1 / 7.18.2 / 8.3.4 / 5.101.2 | MIT | Web | `apps/web` | — |
| openapi-typescript / openapi-fetch | 7.13.0 / 0.17.0 | MIT | 契约生成前端类型与客户端 | `packages/ts-api` | — |

本特性不新增组件，与 `docs/architecture/platform-architecture.md` 第 4 节一致。

## Project Structure

### Documentation (this feature)

```text
specs/042-ai-shell/
├── prototype/                 # 确认原型（dd839fa）与说明
├── om-parity.md               # OM 对照登记、确认记录、源码依据
├── spec.md
├── plan.md                    # 本文件
├── research.md                # R1–R14
├── data-model.md              # OM 正本、会话行扩展、判定与投影
├── quickstart.md
├── contracts/
│   ├── openapi.yaml           # BFF 增量契约（合入 contracts/openapi/bff.yaml）
│   └── om-client-rules.md     # 其他特性复用的 OM 调用公共规则
├── checklists/requirements.md
├── tasks.md                   # $speckit-tasks 生成
└── acceptance.md              # 实施收尾
```

### Source Code (repository root)

```text
contracts/openapi/bff.yaml                          # 合入 042 增量，0.5.0；登记 3 个新错误码
packages/ts-api/src/bff.d.ts、index.ts              # 重新生成并导出新类型

services/bff/
├── migrations/versions/0002_shell_state.py          # 新增：sessions 增加 persona_id、persona_state、domain_fqn（可回退）
└── src/contexture_bff/
    ├── adapters/om_client.py        # 修改：OmScope + contextvars；Persona 头；领域规则（om-client-rules §3）；request_write() 与 WriteOutcome
    ├── adapters/om_shell.py         # 新增：loggedInUser 读取与持有判定、默认 Persona / 领域写入与读回、docStore 定制读写与合并、领域层级、待办数
    ├── adapters/sessions.py         # 修改：SessionRecord 与存储读写 3 个新列
    ├── api/shell.py                 # 新增：/bff/v1/shell/*（6 个接口）
    ├── api/deps.py                  # 修改：session_or_bearer 把会话行存入 request.state；新增 shell_scope 依赖设置 OmScope
    ├── audit.py                     # 修改：外壳写入的审计事件
    └── main.py                      # 挂载 shell 路由；Services 注入 ShellService
services/bff/tests/
├── unit/test_shell_persona_resolution.py、test_om_client_rules.py、test_write_outcome.py、test_navigation_merge.py、test_session_shell_columns.py
├── contract/test_shell_contract.py
├── integration/test_shell_cluster.py
└── om_fake.py                       # 扩展：loggedInUser、personas、users PATCH、docStore、domains/hierarchy、tasks/visible、202 与批量信号

apps/web/src/
├── App.tsx                          # 路由按 FR-011；/governance/*、/context-center/*、/inbox*；/approvals 重定向；/agents* 未开放
├── shell/                           # 新增
│   ├── modules.ts                   # 模块声明（FR-020，research R1 标识）与路由归属（FR-011）
│   ├── useCollapse.ts               # 折叠状态（FR-003、FR-015，data-model 3.8）
│   ├── Sidebar.tsx、MainPanel.tsx、Rail.tsx、SubPanel.tsx、SubRail.tsx、MoreMenu.tsx、AgentSlot.tsx
│   ├── UserCard.tsx、UserMenu.tsx、PersonaPicker.tsx（首次选择）、DomainPicker.tsx、PersonaNavEditor.tsx
│   ├── ShellSessionProvider.tsx     # 取代 SessionProvider 中 /me 的读取，改读 /shell/session
│   ├── inbox/InboxPage.tsx、useTaskCount.ts
│   ├── feedback/WriteOutcomeNotice.tsx、ErrorNotice.tsx
│   └── shell.css                    # 沿用 --ctx-nav 等 tokens（FR-005），不改 packages/ui
├── layout/                          # 删除 AppShell、PrimaryNav、SecondaryNav、PageHeader、AccountMenu、navigation.ts（职责移入 shell/）
├── pages/NotFoundPage.tsx、NotOpenPage.tsx   # 补“去探索”、模块名页头；不显示特性编号（FR-014、FR-022）
├── features/assets/AssetsWorkspace.tsx       # 页头（面包屑 + 搜索框）与左侧浏览树移入本页；/assets/sources/* 不显示浏览树
├── i18n/zh-CN.ts + i18n/zh-CN/*.ts           # 拆分（research R11）
└── __tests__/                                # 新增 shell-*.test.tsx、i18n-split.test.ts；改写 navigation、shell-pages、api、session 测试
tests/e2e/shell-navigation.spec.ts            # 重写；回归 assets.spec.ts、sources.spec.ts、shell-auth.spec.ts
```

**Structure Decision**：沿用现有 monorepo，不新增服务或包。外壳代码集中到 `apps/web/src/shell/`，后续特性只在 `shell/modules.ts` 所属模块中追加二级项（Phase 2 计划 §6）；
OM 调用规则集中在 `om_client.py`；外壳的 OM 读写放在 `adapters/om_shell.py`，与 `om_sources.py`、`om_search.py` 并列。

## 契约与先行测试

1. **合入契约**：`contracts/openapi.yaml` 合入 `contracts/openapi/bff.yaml`（追加在 006 段之后，不重排），版本 0.5.0，登记错误码；
   `corepack pnpm --filter @contexture/ts-api generate && corepack pnpm --filter @contexture/ts-api check`。
2. **契约测试**（Red）：6 个接口的 200 形状与 401/403/409/422/502；`PersonaChoice` 两种动作；`WriteOutcome` 三态。已有 `test_contract.py` 自动覆盖新路径。
3. **单元测试**（Red）：
   - 当前 Persona 判定：data-model 3.1 每个分支，含系统默认、残留默认值（P2）、单 Persona 不回写、会话“稍后”保留与失效；
   - 切换：目标失效 409、写入失败与未持久化两种 `savedAsDefault=false`；
   - om-client 规则：om-client-rules 第 2–4 节每行正反用例（父子域、相似前缀、无领域、已有条件、混合索引、GET/POST、aggregate 的 `q`）；
   - 定制合并：未知项原位保留、`more` 内未知项、缺少 `more` 节点、全部隐藏；
   - 会话行新列读写与迁移可回退。
4. **前端测试**（Red）：FR-015 表每行、FR-011 表每行、FR-042 应用规则、首次选择对话框不可被 Esc / 外部点击关闭、文案拆分一致性。

## 004 / 005 / 006 受影响范围（SC-001）

| 类别 | 项 | 改动 |
| --- | --- | --- |
| 外壳组件 | `layout/AppShell.tsx`、`PrimaryNav.tsx`、`SecondaryNav.tsx`、`PageHeader.tsx`、`AccountMenu.tsx`、`navigation.ts` | 由 `shell/` 取代后删除；`ProtectedShell` 中 `secondaryOpen` 状态移除 |
| 会话 | `auth/SessionProvider.tsx`、`api.ts` 的 `loadMe` | 改读 `/bff/v1/shell/session`；登录态判定（401 匿名、403 无权、其他不可用）不变；`/bff/v1/me` 保留 |
| 路由 | `App.tsx` | 新增治理、上下文中心、个人空间路由；`/approvals` 由“未开放”改为重定向 `/inbox/tasks`；`/agents*` 保留未开放 |
| 006 | `features/assets/AssetsWorkspace.tsx`、`SearchBar.tsx`、`TopBreadcrumb.tsx`、`AssetsRail.tsx` | 页头与浏览树移入页面；行为不变（FR-004）；窄屏“目录”抽屉不变 |
| 005 | `features/sources/*` | 不改页面；归属“连接”，不再显示浏览树 |
| 页面 | `pages/NotFoundPage.tsx`、`NotOpenPage.tsx`、`HomePage.tsx` | 404 加“去探索”；未开放页页头为模块名 + 页面名；首页内容不变 |
| 文案 | `i18n/zh-CN.ts` | 拆分，调用点不变 |
| Web 测试 | `navigation.test.tsx`、`shell-pages.test.tsx`、`api.test.ts`、`session.test.tsx`、`assets-routing.test.tsx`、`assets-subviews.test.tsx` | 先改断言（Red），再改实现 |
| e2e | `shell-navigation.spec.ts`（重写）、`assets.spec.ts`、`sources.spec.ts`、`shell-auth.spec.ts` | 按新外壳定位元素；深链回归 |
| BFF | 005/006 适配器经 `OmClient` 的调用 | 自动获得 Persona 头与领域规则；无当前 Persona 与领域时请求与现在相同（回归用例证明） |

## 成功标准 → 验证手段

| SC | 验证 |
| --- | --- |
| SC-001 已有页面不变 | FR-011 路由表 Web 测试；004/005/006 已有单元测试与 e2e 在新外壳下全部通过；按 005/006 acceptance 抽查 |
| SC-002 一次初始化 | 前端测试断言进入工作空间只发 1 次 `/shell/session`；契约 / 单元测试断言一次初始化 docStore 最多读 1 次 |
| SC-003 首次选择出现率 | 单元测试覆盖 data-model 3.1；e2e 三类用户（双 Persona 无默认、单 Persona、已有默认） |
| SC-004 切换效率 | e2e：打开菜单 → 子菜单 → 选择 ≤ 3 次点击，侧栏 2 秒内更新 |
| SC-005 跨会话保持 | 集成测试：写入后新会话（新 Cookie）初始化结果一致 |
| SC-006 Persona 与领域规则 | `test_om_client_rules.py` 逐行；集成测试与直接调用 OM 同条件结果 ID 集合一致 |
| SC-007 待办数 | 集成测试：0、3、>99 三种夹具（经 044 用户与 OM 任务），与 OM `/tasks/visible` 同领域结果一致 |
| SC-008 定制效率 | 手动验收计时；e2e 保存后成员下次进入生效 |
| SC-009 无顶栏、对比度 | 组件测试断言无全局页头；对比度在 acceptance 中按 tokens 计算记录 |
| SC-010 文案拆分 | `i18n-split.test.ts` |
| SC-011 折叠与二级入口 | `shell-collapse.test.tsx`、`shell-routes.test.tsx`；e2e 1280 / 768 |
| SC-012 框架联动表 | e2e 逐行；岗位变化行用集成测试记录 OM 持有来源与外壳选择 |

## 实施阶段与闸门

| 阶段 | 内容 | 完成标志（闸门） |
| --- | --- | --- |
| A 契约 | 合入契约、生成 ts-api；契约测试与 om_fake 扩展（Red） | 契约测试运行并按预期失败 |
| B BFF 公共规则 | `om_client.py` 作用域、Persona 头、领域规则、`request_write()`（先单元测试） | om-client-rules 全部用例通过；005/006 BFF 测试不变通过 |
| C BFF 外壳接口 | 迁移 `0002`、会话列、`om_shell.py`、`api/shell.py`、审计日志 | 契约与单元测试通过；覆盖率 ≥ 80% |
| D Web 外壳 | 文案拆分 → 模块声明与路由 → 折叠 → 侧栏与二级面板 → 用户卡片与菜单 → 首次选择 / 领域选择 → 编辑器 → 个人空间 → 公共反馈 → 006 页头迁移 | Web 测试通过；004/005/006 受影响测试改断言后通过 |
| E 联调 | 与 044 数据联调（经主协调会话预约云端集群）：集成测试、e2e、非管理员写定制权限实测 | `-m cluster` 与 e2e 通过；环境阻塞项如实记录 |
| F 验收 | `make lint`、`make test`（覆盖率）、`make coverage-check`、`make e2e`；编写 acceptance.md | 负责人手动验收 |

## 跨特性与公共文件（经主协调会话）

- `contracts/openapi/bff.yaml`、`packages/ts-api`、`om_client.py`、`apps/web/src/App.tsx`、`i18n/zh-CN.ts`、BFF `main.py` 为公共文件，042 按 Phase 2 计划 §6 交付；
  其他特性在 042 合入后只在 `shell/modules.ts` 所属模块与自己的 i18n 文件中追加。
- 044：联调数据（Persona、岗位团队、领域、资产归属）；P2 下不清理残留默认 Persona；`require_web_context` 的准入角色由 044 决定（D9）。
- 008：调用外壳的 `invalidateTaskCount()`，在 `/inbox/tasks` 内容区挂载待办列表。
- 迁移 `0002` 修改 BFF 会话库，部署时随 BFF 迁移任务执行；如与其他特性的迁移编号冲突，经主协调会话协调顺序。

## 负责人决定记录

- 2026-12-16：D1–D11（om-parity 开头）；系统默认 Persona 视为未选择；残留默认 Persona 选 P2；修订版原型 `dd839fa` 确认。
- 待确认项：无。plan 对 spec 的一处事实修正——FR-060 中“OM 返回 202 并带待审批变更数”改为“202 带变更请求标识；批量作业带待审批变更数”（research R9），已同步 spec。

## Complexity Tracking

没有违反宪法的项。会话行 3 列的最小扩展已在 Constitution Check VII 中说明理由。

| Violation | Why Needed | Simpler Alternative Rejected Because |
| --- | --- | --- |
| 无 | — | — |

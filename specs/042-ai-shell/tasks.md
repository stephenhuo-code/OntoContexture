---
description: "042 AI 视图外壳与信息架构的任务清单"
---

# Tasks: AI 视图外壳与信息架构（AI Shell）

**Input**: `specs/042-ai-shell/` 下的 plan.md、spec.md、research.md、data-model.md、contracts/（openapi.yaml、om-client-rules.md）、quickstart.md

**Prerequisites**: plan.md、spec.md（必需）；确认原型 `dd839fa`

**Tests**: 宪法 I 要求测试先行。每个故事先写测试并确认失败（Red），再实现（Green）；提交顺序保留测试在前，不 squash。

**Organization**: 按 plan 阶段 A–F 映射：A 契约 → Phase 1；B、C 公共规则与会话 → Phase 2；D Web 与各接口 → Phase 3–7（按用户故事）；E 联调、F 验收 → Phase 8。

**环境说明**：开发机无 Docker（Phase 2 计划 §7）。标注 **〔云端·044〕** 的任务需经主协调会话预约云端集群，并依赖 044 建立的 Persona、岗位团队、领域与资产归属；未就绪时如实记为环境阻塞，不用假实现代替。

## Format: `[ID] [P?] [Story] Description`

- **[P]**：可并行（不同文件、无未完成依赖）
- **[Story]**：所属用户故事（US1–US5）
- 路径均为仓库根目录相对路径；命令中的 pnpm 一律用 `corepack pnpm`

---

## Phase 1: Setup（计划阶段 A：契约先行）

**Purpose**: 合入契约、生成类型、准备测试替身

- [X] T001 把 `specs/042-ai-shell/contracts/openapi.yaml` 的 6 个 `/bff/v1/shell/*` 路径与 12 个 schema 追加到 `contracts/openapi/bff.yaml`（006 段之后，不重排已有路径），`info.version` 0.3.1 → 0.4.0，在 `info.description` 登记 `shell.persona_not_held`（409）、`shell.navigation_all_hidden`（422）、`shell.domain_not_found`（404）
- [X] T002 运行 `corepack pnpm --filter @contexture/ts-api generate` 与 `check`，在 `packages/ts-api/src/index.ts` 导出 `ShellSession`、`CurrentPersona`、`PersonaRef`、`DomainRef`、`DomainNode`、`ShellNavigation`、`NavNode`、`NavigationItem`、`PersonaChoice`、`PersonaChoiceResult`、`WriteOutcome` 类型（依赖 T001）
- [X] T003 [P] 扩展 `services/bff/tests/om_fake.py`：`GET /users/loggedInUser`（personas、inheritedPersonas、defaultPersona 含系统默认回落、defaultDomain）、`GET /personas/{id}`（`default` 标志）、`PATCH /users/{id}`（defaultPersona / defaultDomain；原无本人默认值且写系统默认时不保存，对应 OM `UserRepository.java:2238-2264`）、`GET /docStore/name/{fqn}`、`POST /docStore`、`PATCH /docStore/{id}`、`GET /domains/hierarchy`、`GET /tasks/visible`（`paging.total`，接受 `domain`），以及 202 + `X-OpenMetadata-Pending-Change`、批量 `{jobId}` + `X-OpenMetadata-Pending-Change-Count` 两种写信号；记录每次请求的头与参数供断言
- [X] T004 [P] 在 `services/bff/tests/contract/test_shell_contract.py` 写 6 个 shell 接口的契约测试（Red）：200 形状符合契约；`PersonaChoice` 的 select / defer；409 正文含 `details.personas`；422 `shell.navigation_all_hidden`；404 `shell.domain_not_found`；OM 不可用 502；未登录 401、无织境角色 403（使用 `contract_helpers.check` 与 T003）

**Checkpoint**: 契约合入、类型生成，契约测试按预期失败

---

## Phase 2: Foundational（计划阶段 B、C：公共规则、会话行、会话初始化、文案拆分）

**Purpose**: 所有用户故事依赖的 BFF 公共规则、会话状态与前端会话入口

**⚠️ CRITICAL**: 完成前不得开始任何用户故事

### 测试先行（Red）

- [X] T005 [P] 在 `services/bff/tests/unit/test_om_client_rules.py` 按 `contracts/om-client-rules.md` 第 2、3 节逐行写正反用例：有/无当前 Persona 时的 `X-OpenMetadata-Persona`；`persona=False` 的身份读取；豁免第 1–5 行（含调用方带 `domain` 时被移除）；第 6 行 tag/user/team 组合与数组；第 7 行 GET/POST `/search/query`、`/search/entityTypeCounts` 的 `query_filter`、`/search/aggregate` 的 `q` JSON——父域、子域（`D.x`）、同名前缀兄弟域（`D部` 不匹配）、无领域资产不匹配、原有 must/should/must_not 与非 bool 子句保留、非法或空过滤视为空；第 8 行 `knowledge_page_search_index` 允许无领域；第 9 行普通列表与 `/tasks/visible` 追加 `domain`；Bearer 直调（无会话作用域）不带头不过滤；无 Persona 无领域时请求与现状逐字相同
- [X] T006 [P] 在 `services/bff/tests/unit/test_write_outcome.py` 按 om-client-rules 第 4 节写用例：202 + `X-OpenMetadata-Pending-Change` → `pending_approval` + `changeRequestId`；正文含 `jobId` → `in_progress`，有 `X-OpenMetadata-Pending-Change-Count: n` 时附 `pendingChangeCount`；其他 2xx → `completed`；4xx/5xx 沿用现有错误映射
- [X] T007 [P] 在 `services/bff/tests/unit/test_session_shell_columns.py` 写会话行新列读写用例：`persona_id`（text，可空）、`persona_state`（text，可空：`selected` / `deferred`）、`domain_fqn`（text，可空）随 `SessionRecord` 读写；旧会话（三列为空）可正常读取；迁移 `0002` 升级与回退
- [X] T008 [P] 在 `services/bff/tests/unit/test_shell_persona_resolution.py` 按 data-model 3.1 每个分支写用例：持有集合 = personas ∪ inheritedPersonas（按 id 去重，personas 在前）；有效默认值；`defaultPersona.default = true`（系统默认）视为无默认；默认值不在持有集合（离组残留，P2）视为无默认；持有 1 个直接使用且不回写；持有 ≥2 无有效默认 → `unselected` + `needsChoice`；持有 0 → `none`；会话 `selected` 仍持有则保留、失效则清空重算；会话 `deferred` 在仍 ≥2 且无有效默认时保留且 `needsChoice = false`，否则清空重算
- [X] T009 [P] 在 `apps/web/src/__tests__/i18n-split.test.ts` 写拆分一致性测试：拆分后汇总对象 `zh` 的全部叶子路径与值等于拆分前快照（先从当前 `apps/web/src/i18n/zh-CN.ts` 生成快照文件 `apps/web/src/__tests__/fixtures/zh-CN.snapshot.json`）；各模块文件的顶层键互不重名
- [X] T010 [P] 在 `services/bff/tests/unit/test_shell_scope.py` 写测试（Red）：经真实 FastAPI 应用与测试路由验证 `shell_scope` 依赖——有会话 Cookie 时会话行的 `persona_id`、`domain_fqn` 在路由与适配器内的 `OmClient` 调用中生效（Persona 头、领域规则）；Bearer 直调无作用域；会话三列为空时请求与现状逐字相同；两个并发请求（不同会话）的作用域互不串扰；`session_or_bearer` 刷新令牌后 `request.state` 中的会话行为刷新后的记录

### 实现（Green）

- [X] T011 新增迁移 `services/bff/migrations/versions/0002_shell_state.py`：`sessions` 增加 `persona_id`、`persona_state`、`domain_fqn` 三个可空 text 列，`downgrade` 删除三列；修改 `services/bff/src/contexture_bff/adapters/sessions.py` 的 `sessions_table`、`SessionRecord`、`create_session`、`get_session`、`update_session`，新增只更新外壳列的 `update_shell_state(session_id, persona_id, persona_state, domain_fqn)`（T007 转绿）
- [X] T012 修改 `services/bff/src/contexture_bff/adapters/om_client.py`：新增 `OmScope(persona_id, domain_fqn)` 与 `contextvars` 变量 `current_om_scope`；`request()` 增加 `persona: bool = True`、`domain_rule: Literal["auto", "none"] = "auto"` 参数；按 om-client-rules 第 2、3 节实现 Persona 头与领域规则（`_classify()`、`_scope_search_filter()`、`_scope_aggregate_q()`）；不改变现有错误映射（T005 转绿）
- [X] T013 在 `services/bff/src/contexture_bff/adapters/om_client.py` 新增 `request_write()` 返回 `(body, WriteOutcome)`，以及 Pydantic 模型 `WriteOutcome`（`status` 取 `completed` / `pending_approval` / `in_progress`，可选 `changeRequestId`、`pendingChangeCount`、`jobId`、`message`）（T006 转绿）
- [X] T014 修改 `services/bff/src/contexture_bff/api/deps.py`：`session_or_bearer` 把取得的会话 ID 与 `SessionRecord` 存入 `request.state`；新增依赖 `shell_scope(request)`：有会话时以会话行 `persona_id`、`domain_fqn` 设置 `current_om_scope`，无会话时设为空作用域；把 `shell_scope` 加入 `require_web_context` 的依赖链，使 005/006 全部路由自动生效（依赖 T011、T012；T010 转绿）
- [X] T015 新增 `services/bff/src/contexture_bff/adapters/om_shell.py` 的 `ShellService` 基础部分：`load_user(ctx)`（`GET /users/loggedInUser?fields=personas,defaultPersona,defaultDomain,teams,inheritedPersonas`，`persona=False`、`domain_rule="none"`）；`is_system_default(ctx, persona_id)`（`GET /personas/{id}`，读 `default`）；纯函数 `resolve_persona(user, system_default_flag, session_state, new_session)` 按 data-model 3.1 返回 `CurrentPersona` 与应写入会话的列（T008 转绿）
- [X] T016 新增 `services/bff/src/contexture_bff/api/shell.py` 并在 `services/bff/src/contexture_bff/main.py` 挂载路由、在 `Services` 注入 `ShellService`：实现 `GET /bff/v1/shell/session`——读用户、判定当前 Persona、写回会话行（`persona_id`、`persona_state`、`domain_fqn = defaultDomain.fullyQualifiedName`）、返回 `user`、`isAdmin`（Keycloak realm 角色 `admin`）、`personas`、`currentPersona`、`currentDomain`、`permissions: {}`，`navigation` 暂返回默认导航 `{source: "default", items: [home, explore, connections, govern, context-center]}`（定制读取在 T038 接入）；读用户失败 → 502；输出一条结构化日志（含 trace_id、tenant_id）（依赖 T014、T015；契约测试 session 部分转绿）
- [X] T017 [P] 拆分文案：新建 `apps/web/src/i18n/zh-CN/{common,session,nav,home,shell,governance,contextCenter,inbox,examples}.ts`，`apps/web/src/i18n/zh-CN.ts` 改为汇总导出 `export const zh = {...}`，调用点不变（T009 转绿）
- [X] T018 新增 `apps/web/src/shell/api.ts`（外壳接口客户端，`shell-api.test.ts` 先行），`toApiError` 保留错误 `details`。实施调整：`SessionProvider` 保留 `/bff/v1/me` 的身份核验与焦点重新核验（不改 `session.test.tsx`、`api.test.ts` 的断言），避免每次窗口获得焦点都重新执行外壳初始化（FR-013、SC-002）；外壳初始化改由 US1 的 `ShellSessionProvider` 在进入工作空间时读取一次（见 T026）

**Checkpoint**: BFF 规则与会话初始化可用；005/006 现有 BFF 测试全部通过（`uv run pytest services/bff/tests/unit services/bff/tests/contract -q`）

---

## Phase 3: User Story 1 - 在新外壳中进入已有功能，原有深链不变 (Priority: P1) 🎯 MVP

**Goal**: 无全局顶栏的模块化侧栏与二级面板；首页、探索、连接对应 004/006/005；FR-011 路由与选中态；折叠联动；对话位置；404 与未开放页

**Independent Test**: 管理员登录，逐个点击五个一级模块与对话位置，依次打开 FR-011 每个地址，检查页面、选中态、前进后退与折叠（quickstart §4 第 1–4 步）

### Tests for User Story 1（Red）⚠️

- [X] T019 [P] [US1] 在 `apps/web/src/__tests__/shell-routes.test.tsx` 按 FR-011 路由表逐行写测试：页面与侧栏选中态；`/` → `/home`、`/governance` → `/governance/glossary`、`/context-center` → `/context-center/overview`、`/approvals` → `/inbox/tasks` 为替换式重定向（不增加历史记录，FR-012）；`/assets/sources*` 选中“连接”且优先于探索的通用详情；`/assets/<类型>/<FQN>` 选中“探索”；11 个二级入口的直达与高亮；查询参数不改变归属；不存在地址显示带外壳的“页面不存在”及“返回首页”“去探索”（FR-014）；被当前 Persona 定制隐藏的模块，有权限的深链仍可打开且侧栏无一级项选中（FR-011 末段、Edge Cases）；在模块与二级项之间切换不重新请求 `/bff/v1/shell/session`（FR-013），进入工作空间只发 1 次该请求（SC-002 前端部分）；“未开放”二级项名称后标“未开放”、文字为次要色且可点击（FR-021）
- [X] T020 [P] [US1] 在 `apps/web/src/__tests__/shell-collapse.test.tsx` 按 FR-015 表逐行写测试（普通宽度与 ≤850px 窄屏）：无二级导航时主栏展开；进入治理/上下文中心主栏图标条、二级栏展开；窄屏两栏图标条；手动展开主栏收起二级栏、展开二级栏收起主栏；同模块切换子页与点击二级图标保持；跨模块、后退跨模块、刷新、跨越窄屏分界重新初始化；任何时刻不出现两个展开面板；不读写 `localStorage`（FR-003）
- [X] T021 [P] [US1] 在 `apps/web/src/__tests__/shell-layout.test.tsx` 写测试：不存在全局页头（FR-001、SC-009）；主栏自上而下为品牌区、对话位置（“新对话”“最近会话”标“未开放”，点击进入 `/agents/new` 的“对话尚未开放”页，FR-016）、一级导航、用户卡片（FR-002）；图标条中每个图标有悬停提示与无障碍名称（FR-003）；长名称单行省略且可读全名（FR-007）；未开放页显示“模块名 + 页面名”页头、“<页面名>尚未开放”、无特性编号（FR-022）；会话初始化进行中侧栏与内容区显示加载状态、不先渲染默认导航（Edge Cases）；初始化失败显示整页“暂时无法加载工作空间”、错误码与 trace_id、“重试”与“退出”，不进入外壳、不显示示例数据（Edge Cases）
- [X] T022 [P] [US1] 改写 004/006 受影响的 Web 测试断言（先改为新外壳的预期再实现）：`apps/web/src/__tests__/navigation.test.tsx`、`shell-pages.test.tsx`、`assets-routing.test.tsx`、`assets-subviews.test.tsx`（探索页自身页头含搜索框与面包屑、浏览树在探索页左侧、`/assets/sources*` 不显示浏览树、窄屏“目录”抽屉不变，FR-004）

### Implementation for User Story 1

- [X] T023 [US1] 新增 `apps/web/src/shell/modules.ts`：按 data-model 3.7 定义 `ShellModule` / `SubItem`，登记五个模块（标识取 research R1：`home`、`explore`、`connections`、`govern`、`context-center`；默认入口 `/home`、`/assets`、`/assets/sources`、`/governance`、`/context-center`）；治理二级项 `glossary`、`ontology-explorer`、`tags`、`metrics`、`workflows`（路径 `/governance/{glossary,ontology,classifications,metrics,workflows}`），上下文中心 `dashboard`、`ai-context`、`articles`、`documents`、`memories`、`archive`（路径 `/context-center/{overview,ai-context,articles,files,memories,archive}`），首版均 `availability: "not_open"`；每个模块与二级项分别登记“标识”（存入 OM 文档、与 OM 一致）与“路径”（织境路由），二者不得混用（如治理标识 `govern`、路径 `/governance`）；`resolveRoute(path)` 实现 FR-011 最具体匹配
- [X] T024 [US1] 新增 `apps/web/src/shell/useCollapse.ts`：按 data-model 3.8 以 `(模块 id, 是否 ≤850px)` 为上下文键实现 FR-015 表，状态只在内存（T020 转绿）
- [X] T025 [US1] 新增 `apps/web/src/shell/{Sidebar,MainPanel,Rail,SubPanel,SubRail,AgentSlot}.tsx` 与 `apps/web/src/shell/shell.css`：主栏 236px、主图标条 64px、二级栏 224px、二级图标条 56px；导航列表与主内容独立纵向滚动，品牌区与用户卡片固定；沿用 `--ctx-nav: #18243b` 等 tokens，图标 1.5px 细线、间距 4 的倍数、选中指示条 2px（FR-005、FR-007）；不修改 `packages/ui`；图标自绘，不复制 OM 图标（FR-006）；先在 `apps/web/src/__tests__/shell-contrast.test.ts` 写测试，按 `packages/ui/src/tokens.css` 与 `shell.css` 中的侧栏前景、背景色计算 WCAG 对比度，全部 ≥ 4.5:1（SC-009）。实施记录：对比度测试与 shell.css 同一提交内完成，测试发现次要灰 `#a3b1c6` 在悬停背景上为 4.45:1，已改为 `#adbace`（≥ 4.92:1）
- [X] T026 [US1] 新增 `apps/web/src/shell/ShellSessionProvider.tsx`（react-query 读取 `GET /bff/v1/shell/session` 一次，`staleTime` 无限，提供当前会话与更新方法；初始化中与失败的整页状态按 T021），并修改 `apps/web/src/App.tsx`：受保护路由改用 `shell/Sidebar` 布局；新增 `/governance/*`、`/context-center/*`、`/inbox`、`/inbox/tasks` 路由与三个模块根重定向；`/approvals` 改为替换式重定向 `/inbox/tasks`；`/agents`、`/agents/new` 保留“对话尚未开放”；移除 `ProtectedShell` 的 `secondaryOpen` 状态（T019 转绿）。实施记录：外壳会话查询键为 `["session","shell",用户]`（SessionProvider 换用户时只保留 `session` 开头的查询），`gcTime: 0`；`/inbox`、`/inbox/tasks` 先接“个人空间 / 待办尚未开放”页，T048 替换为 `InboxPage`
- [X] T027 [US1] 修改 `apps/web/src/pages/NotFoundPage.tsx`（增加“去探索”按钮）与 `apps/web/src/pages/NotOpenPage.tsx`（页头为模块名 + 页面名，按 `modules.ts` 取名称，不显示特性编号）（T021 部分转绿）
- [X] T028 [US1] 修改 `apps/web/src/features/assets/AssetsWorkspace.tsx`：页面自身页头承载 `TopBreadcrumb` 与 `SearchBar`；`AssetsRail` 作为探索页左侧栏，只在探索与资产详情路由显示，`/assets/sources/*` 不显示；拖宽与窄屏“目录”抽屉不变（FR-004，T022 转绿）
- [X] T029 [US1] 删除 `apps/web/src/layout/{AppShell,PrimaryNav,SecondaryNav,PageHeader,navigation}.ts(x)`，迁移仍被引用的 `NavIcon.tsx` 至 `apps/web/src/shell/icons.tsx`；`uiExamplesEnabled` 移至 `apps/web/src/shell/modules.ts`；确认 `corepack pnpm --filter @contexture/web test` 全部通过。实施记录：`AccountMenu.tsx` 一并删除（由 `shell/UserCard.tsx` 取代，退出移入用户菜单）；旧外壳文案 `nav.*`、`pendingTitle`、`pendingDescription`、`overview` 删除并从拆分快照去掉

**Checkpoint**: 外壳替换完成，004/005/006 页面与深链在新外壳下可用（MVP）

---

## Phase 4: User Story 2 - 选择当前 Persona 与当前领域 (Priority: P1)

**Goal**: 用户菜单中的当前领域与当前 Persona；首次选择（D10 丁）；切换写本人默认值并读回；切换后侧栏按 Persona 定制刷新

**Independent Test**: 用 044 的双 Persona 用户完成首次选择、稍后、切换、应用领域、清除领域，并核对 BFF 发往 OM 的 Persona 头与领域过滤（quickstart §2、§4 第 5–7 步）

### Tests for User Story 2（Red）⚠️

- [X] T030 [P] [US2] 在 `services/bff/tests/unit/test_shell_persona_switch.py` 按 data-model 3.2 写用例：目标不在最新持有集合 → 409 `shell.persona_not_held` 且不写 OM；成功切换写会话行 `persona_state = selected`；`PATCH /users/{id}` 写 `defaultPersona` 后读回一致 → `savedAsDefault = true`；读回不一致（原无本人默认值且所选为系统默认）→ `savedAsDefault = false`、`notSavedReason = not_persisted`；OM 拒绝或不可用 → 仍切换、`notSavedReason = write_failed`；defer → `persona_id = null`、`persona_state = deferred`、不写 OM；每次写入输出审计日志（用户、`tenant_id`、操作、目标、结果、trace_id，FR-062）
- [X] T031 [P] [US2] 在 `services/bff/tests/unit/test_shell_domain.py` 写用例：`PUT /bff/v1/shell/domain` 写 `defaultDomain`（`domainFqn` 为 null 时 `op: remove`）、读回一致后更新会话行 `domain_fqn`；领域不存在 → 404 `shell.domain_not_found`；写入失败不改会话；`GET /bff/v1/shell/domains` 分页取完 `/domains/hierarchy` 且 `domain_rule = "none"`；审计日志
- [X] T032 [P] [US2] 在 `services/bff/tests/unit/test_navigation_apply.py` 按 FR-042 与 research R2 写侧栏定制应用用例：按保存顺序；`more` 为可排序节点；隐藏项不显示；隐藏的 `more` 整组不显示；`more` 无可见子项不显示；缺少 `more` 节点但有组内子项时视为位于末尾；未知 id 忽略；从未出现的织境模块按默认顺序追加末尾，已隐藏或已在 `more` 内的不重复追加；文档 404 → `source = default`；其他错误 → `source = fallback_error` 附错误码
- [X] T033 [P] [US2] 在 `apps/web/src/__tests__/shell-persona.test.tsx` 写测试：`needsChoice` 时弹出“选择你的 Persona”，列出全部持有 Persona，未选时“确定”不可用，Esc 与点击外部不关闭（FR-032）；“稍后”后菜单显示“未选择（使用默认导航）”（FR-034）；单 Persona 不弹框；无 Persona 菜单显示“未设置”且不可点（US2-7）；子菜单切换后侧栏显示加载状态再刷新、页面不跳转、按 `savedAsDefault` 分别提示“已保存为默认 Persona”或只提示“已切换”（FR-033、FR-035）；409 时提示并刷新可选列表（FR-036）；打开菜单到完成切换不超过 3 次点击（SC-004）
- [X] T034 [P] [US2] 在 `apps/web/src/__tests__/shell-domain.test.tsx` 写测试：领域选择器含搜索框、“全部领域（不按领域过滤）”、可展开层级树，当前领域预选，未改变时“应用”不可用，说明文案（FR-037）；应用成功后整页重新加载并去掉地址中的分页参数（FR-038）；失败时不重新加载并提示原因；领域列表为空或失败时显示空状态或真实错误，“全部领域”始终可选；用户卡片显示当前领域或“全部领域”（FR-027）
- [X] T035 [P] [US2] 在 `apps/web/src/__tests__/shell-usermenu.test.tsx` 写测试：用户菜单依次为资料区（显示名、角色、用户 ID、租户）、当前领域、当前 Persona、设置（仅 `isAdmin`）、退出；无 Classic/AI 切换、我的数据、帮助、语言、外观（FR-028）；键盘可操作，Esc 逐级关闭，点击外部关闭；打开“更多”弹出层时点击用户卡片直接打开用户菜单（FR-029）

### Implementation for User Story 2

- [X] T036 [US2] 在 `services/bff/src/contexture_bff/adapters/om_shell.py` 实现 `switch_persona()`（核对持有 → 写会话行 → `PATCH /users/{id}` `/defaultPersona` → 读回）与 `defer_persona()`，在 `services/bff/src/contexture_bff/audit.py` 增加外壳写入审计事件（T030 转绿）。实施记录：审计沿用 `audit_write`（`resource.ref = "PATCH openmetadata:/users/<id>"`，audit-event schema 无结果字段），操作、目标、结果记入 `contexture_bff.shell` 结构化日志；所选为系统默认 Persona 时一律 `not_persisted`（读回无法区分是否保存，且按 FR-036 视为无默认）；新增错误码 `shell.persona_not_current`、`shell.admin_required`（403）已写入契约错误码列表
- [X] T037 [US2] 在 `services/bff/src/contexture_bff/adapters/om_shell.py` 实现 `list_domains()`（`/domains/hierarchy` 分页取完，投影为 `DomainNode`）与 `apply_domain()`（写读回、更新会话行）（T031 转绿）
- [X] T038 [US2] 在 `services/bff/src/contexture_bff/adapters/om_shell.py` 实现 `read_navigation(ctx, persona)`（`GET /docStore/name/persona.<fqn>` 取 `data.askCollateSidebar`）与纯函数 `apply_navigation(items)`，在 `GET /bff/v1/shell/session` 中对当前 Persona 读取一次（SC-002），替换 T016 的默认导航（T032 转绿）
- [X] T039 [US2] 在 `services/bff/src/contexture_bff/api/shell.py` 实现 `PUT /bff/v1/shell/persona`（返回 `PersonaChoiceResult`，含新 Persona 的 `navigation`）、`GET /bff/v1/shell/domains`、`PUT /bff/v1/shell/domain`、`GET /bff/v1/shell/navigation/{personaId}`（非管理员只能读当前 Persona，管理员附 `raw`）（契约测试对应部分转绿）
- [X] T040 [US2] 新增 `apps/web/src/shell/{UserCard,UserMenu,PersonaPicker,DomainPicker}.tsx`：用户卡片（头像、显示名、当前领域，图标条中头像与个人空间按钮纵向排列）、用户菜单与 Persona 子菜单、首次选择对话框、领域选择器；侧栏按 `navigation.items` 渲染，含 `more` 弹出菜单（两态可打开、激活态、Esc 与外部关闭、选中后关闭并导航）；定制读取失败时内容区顶部显示可关闭提示与“重试”（Edge Cases）（T033–T035 转绿）。实施记录：另增 `NavNotice.tsx`、`browser.ts`、`UserMenu.tsx`；“设置”入口在 US3 接入编辑器；分页参数见 research R5a

**Checkpoint**: Persona 与领域可选、可切换，侧栏按 Persona 定制显示；BFF 对 OM 的请求带当前 Persona 与领域规则

---

## Phase 5: User Story 3 - 管理员按 Persona 定制侧栏 (Priority: P2)

**Goal**: “设置 → Persona 导航”编辑与保存，与 OM 共用同一份 docStore 定制

**Independent Test**: 管理员为测试 Persona 隐藏“连接”、把“治理”移入“更多”、移动“更多”并保存；持有该 Persona 的用户下次进入看到结果；再恢复默认（quickstart §4 第 8 步）

### Tests for User Story 3（Red）⚠️

- [X] T041 [P] [US3] 在 `services/bff/tests/unit/test_navigation_merge.py` 按 data-model 3.4 写用例：编辑器输出与原文档未知项合并且保持原位置（含 `more` 内未知项）；`data` 其他键不动；已存在文档 PATCH 只改 `/data/askCollateSidebar`、不存在 POST（`name = <persona.name>-<personaFqn>`、`fullyQualifiedName = persona.<personaFqn>`、`entityType = "page"`）；所有已知模块都不可见 → 422 `shell.navigation_all_hidden`（空组、隐藏组、未知项不计）；`items` `maxItems: 50`、`id` `maxLength: 100`；非管理员 403；OM 拒绝 → 403 `auth.om_forbidden` 带 OM 原文；返回 `outcome`（`WriteOutcome`）与新 `navigation`；审计日志
- [X] T042 [P] [US3] 在 `apps/web/src/__tests__/shell-nav-editor.test.tsx` 写测试：仅管理员看到“设置”；编辑器含 Persona 选择、“一级导航”“更多”两组、每项上移/下移/移入或移回/隐藏或显示、“更多”上移/下移/隐藏（不能嵌套）、恢复默认（仅编辑器内）、取消、保存；未定制的 Persona 显示“使用默认导航”，编辑草稿与“恢复默认”均在一级列表末尾补上“更多”节点（FR-042 首次创建时位于末尾）；全部不可见时保存禁用并提示“至少保留一个可见的导航项”（FR-044，D7 乙）；保存成功提示，正在使用该 Persona 时侧栏立即刷新（FR-045）；403 时显示“没有执行此操作的权限”且保留编辑内容

### Implementation for User Story 3

- [X] T043 [US3] 在 `services/bff/src/contexture_bff/adapters/om_shell.py` 实现 `save_navigation()`（读原文档 → 合并 → 校验 → PATCH 或 POST，经 `request_write()` 取 `WriteOutcome`），在 `services/bff/src/contexture_bff/api/shell.py` 实现 `PUT /bff/v1/shell/navigation/{personaId}`（仅 `isAdmin`）（T041 转绿）
- [X] T044 [US3] 新增 `apps/web/src/shell/PersonaNavEditor.tsx`（设置模态框，只有“Persona 导航”一个分区；草稿缺少 `more` 节点时补在一级列表末尾），保存后若当前 Persona 即被编辑者则用返回的 `navigation` 刷新侧栏（T042 转绿）。实施记录：Persona 选择列表取 OM 中的全部 Persona（新增契约接口 `GET /bff/v1/shell/personas`，仅管理员；依据 spec US3“为每个 Persona”与 OM 设置 → Personas；首版曾误按原型 `personasNow()` 取本人持有列表，经主协调会话复核于 189c4b5/后续 Green 修正）；待审批、异步结果的提示文案按 FR-061，US5 统一为公共反馈组件；Green 提交中修正了测试的两处选择器与类型（“设置”菜单项改为精确匹配，避免匹配“未设置”）

**Checkpoint**: 管理员可定制侧栏；OM 自身界面读取同一文档能识别织境保存的项

---

## Phase 6: User Story 4 - 从用户卡片进入个人空间并看到待办数 (Priority: P2)

**Goal**: 个人空间按钮与待办徽标；`/inbox`、`/inbox/tasks` 页面框架

**Independent Test**: 测试用户分别有 0、3、超过 99 项未结任务时检查徽标与点击去向（quickstart §4 第 9 步）

### Tests for User Story 4（Red）⚠️

- [X] T045 [P] [US4] 在 `services/bff/tests/unit/test_shell_task_count.py` 写用例：`GET /bff/v1/shell/task-count` 调用 `GET /tasks/visible?statusGroup=open&limit=1` 并返回 `paging.total`；有当前领域时自动带 `domain`；OM 失败时返回 502（前端按 0 处理）
- [X] T046 [P] [US4] 在 `apps/web/src/__tests__/shell-inbox.test.tsx` 写测试：徽标 0 不显示、3 显示“3”、128 显示“99+”，无障碍名称含数量；有待办点击进入 `/inbox/tasks`，否则 `/inbox`；个人空间页面时按钮为选中态；同一领域 30 秒内不重复请求、不轮询、切换领域重新取数；读取失败不显示徽标与错误；`/inbox` 与 `/inbox/tasks` 同一页面，页头“个人空间”，只有“待办”标签且数量与徽标同源；内容区“待办尚未开放”并说明当前未结待办数；`?taskId=` 保留（FR-050–052）

### Implementation for User Story 4

- [X] T047 [US4] 在 `services/bff/src/contexture_bff/adapters/om_shell.py` 与 `services/bff/src/contexture_bff/api/shell.py` 实现 `GET /bff/v1/shell/task-count`（T045 转绿）
- [X] T048 [US4] 新增 `apps/web/src/shell/inbox/useTaskCount.ts`（react-query，键含当前领域，`staleTime` 30 秒，不轮询，失败按 0，导出 `invalidateTaskCount()` 供 008 调用）与 `apps/web/src/shell/inbox/InboxPage.tsx`，在 `UserCard` 中接入个人空间按钮（T046 转绿）。实施记录：`invalidateTaskCount(queryClient)` 接收 QueryClient；“切换领域重新取数”由查询键含领域保证（应用领域后整页重新加载），未单独写界面测试；004/006 中断言外壳请求列表的测试补入 `task-count`

**Checkpoint**: 待办入口与徽标可用，008 可在 `/inbox/tasks` 内容区接入

---

## Phase 7: User Story 5 - 治理与上下文中心的骨架与公共状态 (Priority: P3)

**Goal**: 治理与上下文中心二级面板骨架、上下文中心区块、模块接入方式；写结果与错误的公共反馈组件

**Independent Test**: 进入两个模块的每个二级项检查面板、联动与未开放页；用契约测试检查 WriteOutcome 三态与界面反馈（quickstart §4 第 3 步）

### Tests for User Story 5（Red）⚠️

- [X] T049 [P] [US5] 在 `apps/web/src/__tests__/shell-modules.test.tsx` 写测试：治理二级面板依次为术语库、本体浏览器、分类、指标、工作流，无动态区块（FR-017）；上下文中心依次为概览、AI Context、文章、文件、记忆、归档，下方“快捷操作”（上传文件、新建文章、添加快速链接，标“未开放”，点击提示尚未开放）、“最近查看”“收藏”标题与“尚未开放”说明（FR-018、FR-024）；未接入时不显示快速链接组、不发计数请求（FR-019、FR-025）；二级图标条只显示有图标的静态项、展开入口与当前项指示（FR-015）；未开放项名称后标“未开放”、次要色、可点击进入未开放页（FR-021）；在测试配置中把一个二级项声明为已开放、接入计数与两组快速链接后：同一路径显示真实页面、计数失败不显示徽标、每组默认最多 4 项且“查看更多 / 收起”互不影响、撤回后恢复未开放且无遗留请求（FR-020、FR-025，框架联动验收表 US5 行）
- [X] T050 [P] [US5] 在 `apps/web/src/__tests__/shell-feedback.test.tsx` 写测试：`WriteOutcomeNotice` 对 `pending_approval` 显示“修改已提交，等待审批”、说明审批通过后生效且当前显示审批前内容、提供“查看待办”，不显示“已保存”；`in_progress` 显示“正在后台处理”；`ErrorNotice` 对 403 显示“没有执行此操作的权限”及后端错误，对读取失败显示“暂时无法读取数据”、错误码与重试；任何分支不渲染示例数据（FR-061）

### Implementation for User Story 5

- [X] T051 [US5] 在 `apps/web/src/shell/modules.ts` 与 `apps/web/src/shell/SubPanel.tsx` 实现上下文中心区块位置（快捷操作、最近查看、收藏、按标签分组的快速链接）与模块接入点（`subItems` 的 `availability`、`countKey`、`requiredPermission` 声明，`blocks` 由模块提供），未接入不取数（T049 转绿）。实施记录：接入点为 `shell/integrations.ts` 的 `registerSubPage(模块, 二级项, {element, count})` 与 `registerModuleBlocks(模块, {quickActions, recent, favorites, linkGroups})`，返回撤回函数；开放状态由是否注册决定，`NotOpenPage` 对已注册项渲染真实页面；区块渲染在 `SubBlocks.tsx`
- [X] T052 [US5] 新增 `apps/web/src/shell/feedback/{WriteOutcomeNotice,ErrorNotice}.tsx` 并从 `apps/web/src/shell/index.ts` 导出供各特性复用（T050 转绿）
- [X] T053 [US5] 在 `services/bff/tests/contract/test_shell_contract.py` 补充 `WriteOutcome` 三态的 schema 用例，并在 `contracts/openapi/bff.yaml` 的 `WriteOutcome` 描述中引用 `specs/042-ai-shell/contracts/om-client-rules.md` 第 4 节

**Checkpoint**: 全部用户故事可独立运行；后续特性可按 modules.ts 与 WriteOutcome 接入

---

## Phase 8: Polish、联调与验收（计划阶段 E、F）

**Purpose**: 真实环境联调、全部自动化验证，最后编写 acceptance.md

- [ ] T054 [P] **〔本轮延后，待验收执行，2026-12-16 主协调会话决定〕前置：044 两页登录适配完成、F1–F6 夹具落地、主协调会话排定集群窗口；见 acceptance.md 第 6 节**。在 `services/bff/tests/integration/test_shell_cluster.py` 写 `-m cluster` 集成测试 **〔云端·044〕**：双 Persona 无默认 → `needsChoice`；select 后读 OM `loggedInUser` 默认值一致、新会话（新 Cookie）结果一致（SC-005）；单 Persona、无 Persona、已有默认三类用户的首次选择出现率（SC-003）；移出团队后按 FR-031 重算且 OM `defaultPersona` 仍在（P2），分别记录 OM 返回的直接分配、继承与默认值（SC-012）；系统默认 Persona 场景（如 044 未设置系统默认则记为不适用）；领域过滤与直接调用 OM 同条件结果 ID 集合一致（父域、子域、同名前缀兄弟域、无领域资产，SC-006）；`task-count` 与 OM `/tasks/visible` 同领域结果一致（0、3、>99，SC-007）；管理员保存定制后 OM 界面读取同一文档；选定领域后逐行核对 spec FR-058 补充表中 005 各接口的实际结果（连接页列表、计数、治理选项，含 Bearer 直调），作为 005 回归项（服务本身无领域、只在表级设领域的 ctx031-mes 与 devtest-* 不出现在连接页列表，为预期表现）；无领域资产（044 夹具 F6）分两条断言：列表路径由 OM 服务端排除、搜索路径由 om-client-rules 第 3 节第 7 行排除；非管理员写定制的实际结果记入 acceptance
- [X] T055 [P] **〔2026-12-17 集群窗口完成：负责人决定合入前修好 e2e；044 的 F1–F6 未落地，改用 `tests/e2e/shell_fixtures.py` 自建夹具；框架联动表中需要真实 OM 夹具或测试配置的四行归 T054；见 acceptance.md 第 6 节“集群窗口”〕**。重写 `tests/e2e/shell-navigation.spec.ts` 并回归 `tests/e2e/assets.spec.ts`、`tests/e2e/sources.spec.ts`、`tests/e2e/shell-auth.spec.ts` **〔云端·044〕**：1280 与 768 视口；框架联动验收表每一行（SC-012）；FR-011 深链与前进后退；首次选择、切换（≤3 次点击、2 秒内更新，SC-004）、领域应用；定制保存后成员生效（SC-008 计时）；无横向溢出
- [X] T056 在 `specs/042-ai-shell/om-parity.md` 第 2 节逐行回填“对应需求与测试”的测试文件与“验收结果”占位，补记 research R8（aggregate、entityTypeCounts 领域并入）与 R13（领域选择器规模）的取舍
- [X] T057 〔2026-12-17 集群窗口完成：`make cloud-test` 与 `make cloud-e2e` 均通过，见 acceptance.md 第 6 节〕运行全部自动化验证并记录结果：`make lint`、`make test`（含覆盖率）、`make coverage-check`（新增与修改代码行覆盖率 ≥ 80%）、`corepack pnpm --filter @contexture/web test`、`corepack pnpm --filter @contexture/ts-api check`、`make e2e` **〔云端·044〕**；因环境（非缺陷）未通过的项记录原因与处理方式
- [X] T058 〔草稿；云端项完成后回填第 6、7、9 节〕编写 `specs/042-ai-shell/acceptance.md`（依赖 T054–T057 全部完成）：前置条件与 044 数据准备、云端环境与测试账号风险、预计用时、按 quickstart §4 的逐步操作（命令可直接复制）与每步预期、与 US1–US5 和 SC-001–SC-012 的对应、开发方自动化验证结论、005 回归项（FR-058 补充表：选定领域后连接页只列该领域数据源等，OM 服务端行为；ctx031-mes、devtest-* 服务级无领域而不显示为已知表现）、已知限制（领域并入 aggregate/entityTypeCounts 的取舍、领域选择器 500 个以上改服务端搜索、系统默认 Persona 的已知代价、非管理员写定制权限实测结论、P2 残留默认值在 OM 自身界面仍可能生效）、侧栏文字对比度计算结果（SC-009）、验收记录表

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 Setup**：无依赖；T002 依赖 T001
- **Phase 2 Foundational**：依赖 Phase 1；阻塞全部用户故事。T010、T011、T012 → T014；T014、T015 → T016；T017、T018 可与 BFF 并行
- **Phase 3 US1**：依赖 Phase 2（T018 会话入口）
- **Phase 4 US2**：依赖 Phase 2；前端 T040 依赖 US1 的侧栏组件（T025）
- **Phase 5 US3**：依赖 US2 的定制读取与应用（T038）
- **Phase 6 US4**：依赖 Phase 2；前端依赖 US1 的用户卡片位置（T025）与 US2 的 `UserCard`（T040）
- **Phase 7 US5**：依赖 US1 的 `modules.ts` 与 `SubPanel`
- **Phase 8**：依赖全部用户故事；T058 必须在 T054–T057 之后

### Within Each User Story

- 测试先写并确认失败 → 实现 → 转绿；提交顺序保留测试在前
- BFF：adapter → api 路由；前端：组件 → 接入路由与外壳

---

## Parallel Opportunities

- Phase 1：T003、T004 并行
- Phase 2：T005–T010 测试并行；T017（文案）与 BFF 实现并行
- US1：T019–T022 测试并行
- US2：T030–T035 测试并行；BFF（T036–T039）与前端（T040）在契约基础上并行
- US3、US4、US5 的测试与 BFF 部分可在 US2 完成后并行推进
- Phase 8：T054、T055 并行（共用一次云端集群预约）

### Parallel Example: User Story 2

```bash
# 同时编写（Red）：
T030 services/bff/tests/unit/test_shell_persona_switch.py
T031 services/bff/tests/unit/test_shell_domain.py
T032 services/bff/tests/unit/test_navigation_apply.py
T033 apps/web/src/__tests__/shell-persona.test.tsx
T034 apps/web/src/__tests__/shell-domain.test.tsx
T035 apps/web/src/__tests__/shell-usermenu.test.tsx
```

---

## Implementation Strategy

### MVP First（US1）

1. Phase 1 → Phase 2 → Phase 3（US1）
2. 验证：004/005/006 页面与深链在新外壳下不变（SC-001），折叠与路由表全部通过
3. 此时外壳可演示；Persona 与领域未接入时导航为默认，BFF 规则在无作用域时与现状一致

### Incremental Delivery

1. US1（外壳与深链）→ US2（Persona 与领域，公共规则生效）→ US3（定制）→ US4（个人空间）→ US5（骨架与公共反馈）
2. 每个故事结束运行本地单元、契约与 Web 测试；云端联调集中在 Phase 8 一次预约完成
3. 042 作为一个 PR 合入 `main`（宪法：独立评审 + 负责人验收），合入后首批特性在 `shell/modules.ts` 中开放各自二级项

### Notes

- [P] = 不同文件、无未完成依赖
- 原型代码不得复用为实现；测试不断言原型中的示例数值
- 公共文件（`bff.yaml`、`ts-api`、`om_client.py`、`App.tsx`、`zh-CN.ts`、`main.py`、迁移编号）的合并顺序经主协调会话

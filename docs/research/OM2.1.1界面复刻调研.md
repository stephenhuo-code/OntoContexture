# OpenMetadata 2.1.1 界面复刻调研（升级后复核）

2026-12-16 · 依据 OpenMetadata tag `2.1.1-release`（commit `69b4f4211cb35ae92d48a50c3f1d3da073520db7`，即
`third_party/openmetadata/src` 子模块），只读源码。031 已把织境的 OM 升级到 2.1.1 并通过负责人验收（2026-12-16）。
本次没有在运行中的 2.1.1 实例上逐页核对，实测项列在第 6 节。

**旧调研**：原《OM治理与上下文中心复刻调研》（2.0.3 写成，后加 2.1.1 批注）已于 2026-12-16 按负责人要求删除，历史版本见 Git 提交 `773dd81`。
其中仍有效的负责人决定与安全注意已迁入第 8 节；页面事实以本文为准，未在本文出现的旧文结论不再作为依据。

**许可**：`openmetadata-ui/LICENSE` 为 Collate Community License 1.0。2.1.1 的 UI 文件头和仓库 `AGENTS.md` 写的是 Apache-2.0，
但以模块 LICENSE 为准，UI 按 CCL 处理。本文只给 UI 的路径、行号和行为描述，不含代码。复刻时不复制 OM 前端代码、样式、文案和图标，
只复用 Apache 许可的 REST 接口与 JSON Schema。文中的英文界面文案只用于定位，不作为织境文案来源。

**标注**：未标注 = 源码核实；【推断】= 由源码推理；【未核实】= 未找到依据。

**路径缩写**：`ui/src` = `openmetadata-ui/src/main/resources/ui/src`；`pw` = `openmetadata-ui/src/main/resources/ui/playwright`；
`svc` = `openmetadata-service/src/main/java/org/openmetadata/service`；`spec` = `openmetadata-spec/src/main/resources/json/schema`；
`mcp` = `openmetadata-mcp/src/main`；`adr` = OM 仓库根目录 `docs/decisions`。

## 1. 结论摘要

1. **2.1.1 有两套应用外壳：Classic 与 AI 模式。** Classic 已标记弃用，界面提示“Classic 将在后续版本移除，届时 AI 模式成为唯一界面”。
   开源版不需要任何插件即可进入 AI 模式（`ui/src/components/AppRouter/AppRouter.tsx:110-115`）。复刻应以 AI 模式的信息架构为目标，见第 2 节。
2. **AI 模式按“模块 + 二级面板”组织导航。** 开源版默认 8 个一级模块：首页、探索、连接、可观测性、治理、数据市场、上下文中心、血缘；
   治理与上下文中心在 AI 模式下仍复用 Classic 的同一批页面和 URL，变化在于导航组织、二级面板和外壳（第 2.3 节）。
3. **导航可按 Persona 定制**：管理员可调整一级项顺序、隐藏、移入“更多”。默认模式按“会话 > 用户偏好 > Persona > 组织默认 > Classic”解析（第 2.1、2.4 节）。
4. **AI 外壳中没有开源的对话助手。** 对话、最近会话、横幅等位置只留扩展插槽，由 Collate 插件填充（第 2.2 节）。
5. **AI 相关页面中，开源版可用的是**：上下文中心的 **AI Context**（按 Persona 编译 AI 上下文文档，不依赖 LLM）、
   文件与文章的**记忆抽取**（需配置 LLM）、术语库的 **AI 提案审阅**（审阅界面开源，提案产生方不在开源版）、**SPARQL Playground**（需 RDF）。
   **仅 Collate 提供**：AI Settings 页、本体 AI 提案审阅与 Ontology Studio、“Used By AI”“AI activity”组件、对话助手（第 3 节）。
6. **AI Context 是 AI 视图的核心新增页**，旧调研将其列为“建议暂缓”。负责人已要求复刻 AI 视图，这一页需要纳入范围，并决定织境中“Persona”对应什么（第 5 节）。
7. **AI 模式的实现与接口**（第 9 节）：治理、首页、探索、实体详情、血缘、数据市场在 AI 模式下复用 Classic 页面，接口调用与 Classic 相同；AI 模式独有的是外壳、侧栏、个人空间（Inbox）、上下文中心布局、连接页、可观测性的部分页面。
   2.1.1 已删除 `/v1/feed`，待办改用 `/v1/tasks`。所有请求带当前 Persona 请求头，选了领域时自动追加领域过滤；织境 BFF 需复现。
8. 治理与上下文中心复核的主要变化：文章、记忆删除改为硬删；记忆可见性默认私有；术语库新增“评审”标签页；指标新增资产标签页与健康度；
   本体浏览器删除了过滤工具栏；列批量操作标为弃用；工作流新增审批模式与变更请求；新增 Intake Form（第 4 节）。

## 2. AI 应用模式

### 2.1 模式与解析顺序

- 运行时只有两个取值：`default`（Classic）与 `ai`（`ui/src/constants/appMode.constants.ts:59,68`）；Classic 标记弃用（`:70-72`）。
- 解析优先级从高到低（`pw/e2e/Features/AppMode/AppModePrecedence.spec.ts:19-24` 与实现一致）：
  1. 当前标签页的会话记录（`sessionStorage`），用户手动切换后写入（`ui/src/hooks/useAppMode.ts:57-63`；`ui/src/components/Auth/AuthProviders/AuthProvider.tsx:198-201`）；
  2. 60 秒内的跨标签页提示，使新开的标签页继承模式（`appMode.constants.ts:50,57`；`AuthProvider.tsx:182-205`）；
  3. 用户偏好（“登录时以此模式打开”）；
  4. Persona 偏好；
  5. 组织默认值；
  6. Classic。
  第 3–6 级的合并见 `useAppMode.ts:586-590`。登录后，AI 模式落到 `/`，Classic 落到 `/my-data`（`useAppMode.ts:527-556`）。

| 层级 | 谁设置 | 存储与接口（Apache） | 依据 |
| --- | --- | --- | --- |
| 组织默认 | 仅管理员 | 系统设置 `appConfiguration.defaultAppMode`（`ai` / `classic` / 空），`GET`、`PATCH /v1/system/settings/appConfiguration`；也可由部署配置 `APP_DEFAULT_MODE` 管理 | `spec/api/configuration/appConfiguration.json:9-14`；`conf/openmetadata.yaml:453-456`；页面 `ui/src/pages/Settings/DefaultAppModePage/DefaultAppModePage.tsx:57-61,107` |
| Persona | 管理员 | docStore 文档 `persona.<personaFqn>` 的 `data.personaPreferences[].appMode`，`/v1/docStore` | `spec/type/personaPreferences.json:39-44`；`spec/system/ui/uiCustomization.json:32-39`；`svc/resources/docstore/DocStoreResource.java:229-266` |
| 用户 | 本人或管理员 | `GET /v1/users/{id}/preferences`，`PUT`、`DELETE /v1/users/{id}/preferences/appMode` | `spec/api/teams/preferences/appModePreference.json`；`svc/resources/teams/UserResource.java:1590-1593,1715` |
| 会话 | 任意用户 | 浏览器本地存储 | `useAppMode.ts:323-343` |

- 用户菜单（侧栏底部用户卡片）提供两项切换：**当前领域**（选中后持久化为用户的默认领域，所有查询按该领域过滤）与**当前 Persona**（在用户拥有的 Persona 间切换视角）（`ui/src/components/discovery/personal-space/AIUserMenu/AIUserMenu.tsx:450-496`；`ui/src/components/common/DomainScopeControl/DomainScopeControl.tsx:59`）。
- 门控：已登录且解析结果为 `ai` 时渲染 AI 外壳，否则渲染 Classic 路由（`AppRouter.tsx:110-115`）。
  语言文件中“仅在安装 AI 插件时可用”的提示（`ui/src/locale/languages/en-us.json:4453`）在代码中没有引用，属遗留文案；
  `appMode.constants.ts:17-21` 明确说明没有插件注册步骤。

### 2.2 外壳布局

外壳组件 `ui/src/components/platform/ai-shell/AppShell.tsx:50-137`，没有顶栏。

| 区域 | 内容 | 依据 |
| --- | --- | --- |
| 主侧栏（展开） | 品牌区与折叠按钮、导航列表（可含“更多”弹出）、“最近”插槽（开源版为空）、底部用户卡片（用户菜单、Inbox 入口、模式切换） | `Sidebar/MainPanel.tsx:41-128` |
| 图标条（折叠） | 主侧栏折叠后的图标列 | `Sidebar/Rail.tsx`；折叠状态存于本地 `aiShell.sidebar.mainCollapsed` |
| 二级面板 | 当前模块带子导航时出现，可折叠；上下文中心的二级面板另有快捷操作（上传文件、新建文章、添加快速链接）、最近查看、收藏 | `Sidebar.tsx:57-65,115-117,206-220` |
| 主区域 | 横幅插槽 + 路由页面；后台路由保持挂载（KeepAlive） | `AppShell.tsx:114-122`；`KeepAliveRoutes.tsx:49-57` |
| 覆盖层 | 个人空间与设置以模态框打开（URL hash 驱动），不是独立页面 | `AppShell.tsx:123-130` |
| 对话助手 | **开源版无实现**，只有插槽：侧栏头部、最近、页脚、横幅、覆盖层、兜底路由 | `ui/src/utils/extensionPoints.ts:66-77`；Collate 默认首项为对话（`pw/constant/sidebar.ts:97-108`） |

### 2.3 导航组织（开源版默认）

模块按 `navOrder` 排序，带图标的进入侧栏，前 10 项为一级项，其余进入“更多”；开源版只有 8 项，默认不显示“更多”
（`ui/src/utils/LeftSidebarClassBase.ts:36-47`；`Sidebar/navConfig.ts:95-96`；`sidebarCustomization.ts:61-72`；e2e `pw/e2e/Features/AIMode/AppModeSidebarPersonaCustomization.spec.ts:214-241`）。

| 序 | 模块 | 默认路径 | 二级面板 | 与 Classic 的关系 |
| --- | --- | --- | --- | --- |
| 1 | 首页 | `/`（也匹配 `/my-data`） | 无 | 共享页面 |
| 2 | 探索 | `/explore` | 无 | 共享页面 |
| 3 | 连接 | `/connections` | 无 | **仅 AI 模式**；Classic 的服务管理在设置下，`/service/...` 在 AI 模式重写到 `/connections/...` |
| 4 | 可观测性 | `/observability` | 数据质量、事件、告警、测试库；“快捷操作”区：添加测试用例、添加测试套件（意图型按钮） | **仅 AI 模式有完整页面**，Classic 下重定向 |
| 5 | 治理 | `/glossary` | 术语库、本体浏览器、分类、指标、工作流 | 复用 Classic 页面与 URL；**不含列批量操作** |
| 6 | 数据市场 | `/data-marketplace` | 概览、领域、数据产品 | Classic 是三个独立菜单项，AI 模式合为一项 |
| 7 | 上下文中心 | `/context-center` | 概览、AI Context、文章、文件、记忆、归档，带计数徽标，另有快捷操作、最近查看、收藏 | 页面与 URL 共享，AI 模式以二级面板呈现 |
| 8 | 血缘 | `/lineage` | 无 | 共享页面 |
| — | 实体详情 | `/entity/:type/:fqn…` | 不在侧栏 | **仅 AI 模式** |
| — | 个人空间（Inbox） | `/inbox`、`/inbox/activity`、`/inbox/tasks` | 不在侧栏，由用户卡片进入 | **仅 AI 模式**；待办任务在此处理 |

模块定义：`ui/src/components/` 下 `discovery/home/home.module.tsx`、`discovery/explore/explore.module.tsx`、`integration/connections.module.tsx:326-355`、
`observability/ObservabilityModule/observability.module.tsx:74-321`、`governance/govern/govern.module.tsx:37-97`、`governance/marketplace/marketplace.module.tsx:56-125`、
`discovery/context-center/contextCenter.module.tsx:114-290`、`discovery/lineage/lineage.module.tsx`；实体与个人空间见 `discovery/entity/entity.module.tsx:38-43`、`personalSpace.module.tsx:55-63`。
AI 模式没有数据洞察项。

### 2.4 按 Persona 定制侧栏

- 可调整一级项顺序、把项目移入或移出“更多”、逐项隐藏；模块可声明不允许隐藏；“更多”本身可隐藏。只有“更多”能有子项，且子项必须是叶子
  （`ui/src/pages/CustomizeAppModeSidebarPage/CustomizeAppModeSidebarPage.tsx:252-321`；`CustomizeAppModeSidebarPage.utils.ts:59-67,212-216`）。
- 数据存于 docStore 文档 `persona.<fqn>` 的 `data.askCollateSidebar`，结构为 `spec/system/ui/navigationItem.json`（`id`、`pageId`、`title`、`isHidden`、`children`）。
  没有定制时使用默认切分；已删除模块的项被丢弃；新增模块追加到一级末尾（`sidebarCustomization.ts:35-59,104-159`）。
- 读取 `GET /v1/docStore/name/persona.<fqn>`；写入 `POST /v1/docStore` 或 `PATCH /v1/docStore/{id}`。运行时按当前用户所选 Persona 加载，404 时使用默认值。
- 入口：Classic 下为 `/customize-page/<persona>/askCollateSidebar`（仅管理员，`AuthenticatedAppRouter.tsx:776-783`）；AI 模式下为设置模态框 → Personas → Navigation。
  写权限为 Document 编辑权限，实际为管理员【推断】。

### 2.5 模式切换

- AI 侧栏底部的切换器：Classic 选项带“弃用”标记；可勾选“登录时以此模式打开”，勾选写入用户偏好，取消则删除
  （`ui/src/components/AppModeSwitcher/AppModeSwitcher.tsx:128-317`）。Classic 顶栏头像菜单中也有切换项，但没有“记住”选项。
- 手动切换只作用于当前标签页；管理员修改 Persona 默认后，用户刷新即生效。
- 行为由 `pw/e2e/Features/AppMode/` 下 10 个 e2e 覆盖（解析顺序、偏好读写、权限、跨设备、URL 处理、KeepAlive 隔离等）。

## 3. AI 相关功能页

### 3.1 AI Context（上下文中心，开源可用）

- **路由**：列表 `/context-center/ai-context`，详情 `/context-center/ai-context/:personaFqn`（`ui/src/constants/constants.ts:179-180`；
  `ContextCenterRouter.tsx:130-145`）。路由不限管理员，编辑能力在页面内按是否管理员控制。
- **概念**：每个 Persona 有一份 `contextDefinition`（`spec/type/personaContextDefinition.json`）：启用开关、给 AI 的提示词（不超过 8000 字符，不进入文档）、
  最多 25 条规则、字符预算（默认 400000）、缓存有效期（默认 30 分钟），以及只读的生成时间、缓存状态（FRESH / STALE / GENERATING / FAILED）、最近错误。
  规则在生成时执行，把选中的元数据编译成一份 Markdown 文档，供该 Persona 的成员共享。
- **规则字段**：名称（Persona 内唯一）、描述、实体类型、过滤条件（搜索 DSL，空表示该类型全部）、渲染内容（描述、结构、标签、术语、血缘、质量等 20 种）、
  最大资产数（默认 200）、完整渲染、始终注入、搜索过滤、启用，只读命中数。
  - 两种投递方式：**预加载**（按渲染内容写入文档；“始终注入”排在相关性规则之前；“完整渲染”忽略渲染内容选择）；
    **搜索过滤**（不预加载，作为该 Persona 的 AI 搜索默认过滤，多条规则之间为“或”）。
  - 允许的实体类型：表、主题、图表、仪表板、数据模型、管道、模型、容器、库、模式、存储过程、搜索索引、API 集合与端点、数据产品；
    知识类型：术语、文章、指标，知识类型只能预加载（`svc/aicontext/PersonaContextBuilder.java:86-104`）。
- **接口**（`svc/resources/teams/PersonaResource.java`）：

| 方法与路径 | 权限 | 行号 |
| --- | --- | --- |
| `GET /v1/personas/{id}/aiContext` | VIEW_BASIC；管理员和机器人另得派生状态 | 307-329 |
| `PUT /v1/personas/{id}/aiContext` | 管理员 | 331-355 |
| `POST`、`PUT`、`DELETE /v1/personas/{id}/aiContext/rules[/{ruleId}]` | 管理员 | 357-432 |
| `POST /v1/personas/{id}/aiContext/rules/preview`（命中数与样例） | 管理员 | 434-447 |
| `GET /v1/personas/{id}/aiContext/document`；`POST …/document:refresh` | 管理员 | 449-476 |
| `GET /v1/personas/aiContext/status`（各 Persona 生成状态，分页） | 管理员 | 478-521 |
| `GET /v1/personas/{id}/context`、`/name/{fqn}/context`、`/me/context`（`format=markdown` 或 `json`） | 成员、管理员、机器人 | 523-606 |

  每次写操作后异步重新编译；规则过滤条件由搜索引擎校验（非法 400，搜索不可用 503）。版本历史走通用的 `GET /v1/personas/{id}/versions`。
- **权限要点**：普通成员获取文档时按本人身份重新物化，逐个检查资产查看权限，结果不进共享缓存
  （`adr/2026-11-09-persona-context-keeps-access-preloading-and-search-independent.md`）。管理员预览的文档不按成员权限过滤。
- **Agent 如何使用**：OM MCP 工具 `get_persona_context` 分段返回文档（第一段带提示词，`mcp/resources/json/data/mcp/tools.json:355-389`）；
  `search_metadata` 和 `semantic_search` 自动叠加当前 Persona 的搜索过滤（`mcp/java/org/openmetadata/mcp/tools/PersonaSearchScope.java`）；
  当前 Persona 取自请求头 `X-OpenMetadata-Persona`，缺省用用户的默认 Persona（`svc/security/JwtFilter.java:111,424`；`svc/aicontext/PersonaContextAccess.java:68-80`）。
- **页面结构**：
  - 列表页：Persona、用户数、规则数、实体数、上下文预算使用（进度条）、新鲜度徽标（未配置、新鲜、过期、未生成、生成中、失败）、启用开关（非管理员禁用）；游标分页；没有 Persona 时显示空状态。
  - 详情页：版本标记（打开版本历史抽屉，管理员可恢复）、预览上下文、添加规则；设置卡（启用、字符预算、缓存有效期，失焦保存，显示最近生成时间、缓存状态和错误）；
    提示词卡；规则卡片列表与空状态；规则编辑抽屉（复用探索页的查询构建器，实时显示命中数与样例）；预览弹窗（渲染与原文两种视图、复制、刷新，显示实体数、估算 token、大小、生成时间、截断数）。
    生成中时每秒轮询。
  - 页面文件：`ui/src/pages/ContextCenterPage/ContextCenterAIContextPage/`、`ui/src/components/ContextCenter/PersonaAIContext/`；e2e `pw/e2e/Features/PersonaAIContext*.spec.ts`（5 个）。
- **依赖**：搜索引擎；不依赖 LLM。

### 3.2 记忆抽取（开源可用，需配置 LLM）

- 文件状态：Uploaded → Analyzing → ExtractingContext → Processed，另有 Failed、Unsupported（`spec/entity/data/contextFile.json:28-39`）；
  文章状态：Queued、Processing、Processed、Failed，另有错误信息、记忆数和“从未抽取”（`spec/entity/data/page.json:17-25,163-185`）。
  抽取统计含分块进度、生成记忆数、内容哈希（内容不变时跳过）。
- 产出为来源 `FileExtraction` / `PageExtraction` 的记忆，以待审状态进入审阅。
- 接口：`GET /v1/contextCenter/memories/extractionAvailability`（任何登录用户，返回是否可用及原因）；
  `POST /v1/contextCenter/drive/files/{id}/extract`、`POST /v1/contextCenter/pages/{id}/extract`（文件或文章的所有者、所属团队成员或管理员）；
  `GET`、`PUT /v1/contextCenter/memories/extractedApproval`（预览与批量批准某文档抽出的记忆）；`GET /v1/contextCenter/memories/derivations`（AI 派生证据，只返回调用者可见的记忆）
  （`svc/resources/context/ContextMemoryResource.java:985-1120`；`svc/resources/drive/ContextFileResource.java:854-897`；`svc/resources/knowledge/KnowledgePageResource.java:824`）。
- 页面呈现：文件列表的状态徽标与“抽取 / 重试”菜单、文件预览中的“已抽取记忆”卡片（含“批准已抽取记忆”）、文章详情右栏的抽取状态与按钮；
  不可用时按原因提示“抽取未开启”“AI 平台未开启”“AI 服务不可用”（`ui/src/constants/ContextCenter.constants.ts:49-53`）。
- 配置：`llmConfiguration.enabled` 与 `memoryExtractionEnabled` 同时开启，并配置模型提供方（noop、openai、azureOpenAI、bedrock、google、anthropic）
  （`conf/openmetadata.yaml:668-725`）。OSS 使用内置 LLM 抽取；“记忆代理”和由记忆派生术语只在 Collate 实现（`svc/context/center/AiProvider.java`；
  `adr/2026-10-19-memories-become-draft-glossary-terms-through-the-ai-provider.md`）。

### 3.3 术语库 AI 提案审阅（界面开源，提案产生方不在开源版）

- 术语库审阅卡片：提出方（Agent 名称）、置信度、建议理由、“来自记忆”的派生证据、批准与驳回（驳回需填写理由），无决定权者看到等待提示；
  提示“AI 提案不会自动发布，需要一次人工批准”（`ui/src/components/governance/glossary/GlossaryReview/ProposalCard.tsx:240-260`）。
- 判定：`provider` 为 automation 且状态为草稿或审阅中（`ui/src/utils/GlossaryPureUtils.ts:378-382`）。
- 审批机制：机器人创建的术语触发术语审批工作流，审批人依次为评审人、所有者、管理员；只能通过审批任务决定，机器人不能直接批准
  （`adr/2026-10-22-agent-glossary-proposals-are-decided-through-the-approval-workflow.md`）。
- 开源版中提案只能由外部机器人产生【推断】。这与织境数字员工“提出、人审批”的定位一致，可作为 008 与 033 的衔接点。

### 3.4 本体 AI 与 SPARQL

- 本体 AI 接口 `/v1/ontology/ai/{relationships/suggestions, mappings/suggestions, sparql, drafts}` 存在于开源后端（`svc/resources/ontology/OntologyAiResource.java:96-153`），
  需同时开启 RDF、`rdf.aiEnabled` 与 LLM。生成的草稿不会自动落库，需走变更集接口提交与应用。**审阅界面和 Ontology Studio 只在 Collate**
  （`adr/2026-10-16-ontology-ai-proposal-review-is-a-collate-extension.md`、`adr/2026-11-15-ontology-studio-ui-ships-only-in-collate.md`）；开源版的本体浏览器只读。
- SPARQL Playground `/governance/sparql`（不在菜单中，Beta）：只允许只读查询，支持多种输出格式与推理选项、个人保存的查询和模板。
  执行接口 `GET`、`POST /v1/rdf/sparql` 仅管理员（`svc/resources/rdf/RdfResource.java:1249-1325`）；面向 Agent 的 `POST /v1/rdf/sparql/agent` 按策略授权，结果不按资产权限过滤（`:1331-1400`）。
  依赖 RDF 与 Fuseki，不依赖 LLM。

### 3.5 仅 Collate 提供或开源版无数据的部分

| 项目 | 开源版现状 | 依据 |
| --- | --- | --- |
| AI Settings 页（记忆抽取、记忆代理、系统提示词） | 无页面，只有语言键；开源版改用部署配置 `llmConfiguration` | 语言键无引用；`svc/context/center/AiProvider.java` 注释 |
| 对话助手、最近会话、MCP Chat | 无实现，只有插槽和语言键 | `ui/src/utils/extensionPoints.ts:66-77` |
| 本体 AI 提案审阅、Ontology Studio | 无界面，只有后端接口 | 见第 3.4 节 |
| 上下文中心“Most Cited” | 组件存在，按记忆的引用计数排序；计数只能由管理员或机器人通过 `PUT /v1/contextCenter/memories/{id}/outcomes` 写入，开源版没有写入方，通常为空【推断】 | `ContextCenterDashboardPage.tsx:255-268,675-735`；`ContextMemoryResource.java:944-984` |
| “Used By AI”“AI activity”、24 小时引用统计 | 只有语言键，无组件【推断】 | 语言键无引用 |

另有不带页面的 AI 接口：实体级 AI 上下文 `GET /v1/{entity}/{id}/context`（`svc/resources/EntityResource.java:2363-2447`）、
知识检索 `/v1/ai/context/find`（需向量嵌入，未开启返回 503）、AI 治理实体（`/v1/aiApplications`、`/v1/llmModels`、`/v1/promptTemplates` 等，`svc/resources/ai/`，开源版未找到专门页面【未核实】）。

## 4. 治理与上下文中心各页复核

下表列出相对 2.0.3 **已变化**和**新增**的事实（路径相对 `ui/src` 或 `svc`）。各页完整的结构与接口调用见第 9 节及其明细附录。

### 4.1 治理

| 页面 | 2.1.1 的变化 | 依据 |
| --- | --- | --- |
| 术语库 | 新建术语库与术语改为抽屉，字段由 Intake Form 决定，`/glossary/add` 重定向、`/:fqn/add-term` 路由移除 | `components/AppRouter/GlossaryRouter/GlossaryRouter.tsx:41-46`；`components/Glossary/GlossaryV1.component.tsx:50,555` |
| 术语库 | 术语库标签页为术语、**评审（新增）**、关系图、动态；评审页嵌入限定于本术语库的待办任务列表，角标为未结任务数 | `components/Glossary/GlossaryDetails/GlossaryDetails.component.tsx:131-200`；`utils/GlossaryUtils.tsx:62-96` |
| 术语库 | 术语的“添加”菜单（术语、资产）仅在术语已批准时出现；术语表新增“批量编辑” | `GlossaryHeader.component.tsx:713-800`；`GlossaryTermTab.component.tsx:106` |
| 术语库 | 审批人：任务有指派人时仅指派人可审批，无指派人时指派人或评审人可审批 | `utils/GlossaryPureUtils.ts:324-348` |
| 术语库（后端） | 资产增删按 PATCH 授权并经审批门；移动按对应 PATCH 授权；新增 `/byIds`、`/createMany`、`/name/{fqn}/assets`、`/{id}/pendingAssets` | `svc/resources/glossary/GlossaryTermResource.java:664,889,1051-1145,1146,1243,1292-1330` |
| 本体浏览器 | 过滤工具栏已删除，全局页只保留概念搜索与模型、数据两种视图；数据视图为新组件；全局页无导出与布局设置，术语库与术语范围内保留 | `components/OntologyExplorer/OntologyExplorer.tsx:398-404,752-842,892-905` |
| 本体浏览器 | 导出新增 JSON-LD（需开启 RDF）；新增只读的概念检查器、边详情与推断语义边图例，开源版固定不可编辑 | `ExportGraphPanel.tsx:41-54`；`OntologyExplorer.tsx:728-741,974,994` |
| 分类 | 互斥改为标题旁标记，只能在抽屉中修改；版本页加管理员限制；更多菜单改为通用管理按钮（删除、导入、导出） | `components/Classifications/ClassificationDetails/ClassificationDetails.tsx:634-671`；`components/AppRouter/ClassificationRouter.tsx:66-70` |
| 分类 | 标签表新增使用次数列（搜索聚合）；标签详情头部新增“添加资产” | `ClassificationDetails/useTagUsageCounts.ts`；`utils/ClassificationUtils.tsx:50-173` |
| 指标 | 详情标签页为概览、血缘、**资产（新增）**、动态、自定义属性；表达式标签页移除，改在概览展示，并新增层级卡片 | `utils/MetricEntityUtils/MetricUtils.tsx:128-230` |
| 指标 | 列表新增健康度列、卡片与表格视图切换、批量编辑；批量删除改为逐条递归**软删** | `pages/MetricsPage/MetricListPage/MetricListPage.tsx:162-216,592-626,1021-1103` |
| 列批量操作 | 标记为 **Deprecated**（功能完整）；可写类型扩大到主题、容器、模型、管道、搜索索引、API 端点；`/grid`、`/search` 已按权限与域过滤 | `pages/ColumnBulkOperations/ColumnBulkOperations.component.tsx:34-36`；`svc/util/ChildFieldResolver.java:60-130`；`svc/jdbi3/ColumnRepository.java:126-133,506-521` |
| 工作流 | 暂停与恢复已接入界面，头部显示“已暂停” | `WorkflowHeader.tsx:47-93`；`pages/WorkflowDefinitions/WorkflowBuilder/WorkflowBuilder.tsx:404-418` |
| 工作流 | 事件触发器可按实体类型配置 JSON Logic 过滤条件（`filter`）及 `include`、`exclude` 字段，可用于把测试流程限定到特定实体，能否按名称前缀匹配需实测【推断】 | `spec/governance/workflows/elements/triggers/eventBasedEntityTrigger.json:47-80` |
| 工作流 | 事件触发器新增审批模式（Default / Enforce）：Enforce 下人对受监控字段的修改整体转为变更请求（`/v1/changeRequests`），审批后才发布；种子工作流均未启用 | `spec/governance/workflows/elements/triggers/eventBasedEntityTrigger.json:55-64`；`svc/governance/approval/ApprovalGate.java:18-22` |

### 4.2 上下文中心

| 页面 | 2.1.1 的变化 | 依据 |
| --- | --- | --- |
| 概览 | “最常被引用”按 `appliedCount` 排序（见第 3.5 节）；添加快捷链接弹窗不再判断权限 | `pages/ContextCenterPage/ContextCenterDashboardPage/ContextCenterDashboardPage.tsx:255-260,758-764` |
| 文章 | **删除改为递归硬删**（2.0.3 为软删）；详情右栏新增记忆抽取（见第 3.2 节） | `components/ContextCenter/ArticleDetailHeader/ArticleDetailHeader.component.tsx:197`；`KnowledgePageDetailRightPanel.tsx:150-180` |
| 文件 | 预览面板与文件行显示处理状态、记忆数，可发起抽取；文件可设置可见性（shareConfig）；文件夹新增 `GET /{id}/contents`、`/name/{fqn}`。文件删除仍为软删 | `DocumentPreviewPanel.component.tsx:127-168`；`DocumentsView.component.tsx:213-238,714-721`；`svc/resources/drive/FolderResource.java:146,203` |
| 记忆 | **删除改为硬删**；可见性为公开、共享、实体、私有四种，**默认私有**；页面有全部、我创建的、需要评审三张计数卡，状态多选默认已批准、待处理、草稿；冲突评审仅管理员 | `ContextCenterMemoriesPage.tsx:718,850-870`；`constants/ContextCenter.constants.ts:144-187`；`CreateMemoryModal.component.tsx:139` |
| 归档 | 仍只列已删除的文件；文章与记忆已改为硬删，不再存在“软删后无恢复入口”；文件夹删除仍为软删 | `ContextCenterArchivePage.tsx:75-76,134,218,300-302`；`DocumentFolderView.component.tsx:571` |

### 4.3 新增的治理基础能力

- **Intake Form**（`/v1/governance/intakeForms`，`svc/resources/governance/IntakeFormResource.java:62`，`spec/governance/intakeForm.json`）：
  为数据产品、领域、术语库、术语、指标声明额外必填字段并启停，新建抽屉按其渲染。
- **审批门与变更请求**：见第 4.1 节工作流一行，术语资产增删也经过这道门。

### 4.4 AI 模式下的页面差异

治理与上下文中心各页在 AI 模式下复用同一页面和权限包裹，变化只在外观与导航：头部改为渐变样式的页头、面包屑并入页头（首项为“治理”）、
标签详情的标签页移入页头；上下文中心各页外包统一布局（上传与快捷链接弹窗、实时刷新）并保持挂载。
设置类页面（如 `/settings/glossary-term-relations` 关系类型设置、`/settings/column-bulk-operations`）在 AI 模式下不可达；
列批量操作页仍可直接访问，但不在侧栏（`components/platform/ai-shell/AppModeRoutes/AppModeRoutes.constants.ts`；`ColumnBulkOperations.component.tsx:28-70`）。

### 4.5 仍无法核实

归档页每页条数；本体检查器中资产关联在开源版是否可写；工作流实例状态是否显示“已取消”；各前端接口函数的具体行号。

## 5. 对复刻范围的影响（待负责人决定）

负责人已要求复刻 OM 2.1.1 的 AI 视图及其组织方式。以下事项会改变原型和特性拆分，需在导航原型前确定：

| 事项 | 调研事实 | 待决定 |
| --- | --- | --- |
| 复刻的外壳 | Classic 已弃用，AI 模式是 OM 的目标界面 | **已决定**：只按 AI 模式的信息架构复刻，不提供 Classic 与模式切换 |
| 一级模块范围 | AI 模式默认 8 个模块；原定范围只有治理与上下文中心 | **已决定（2026-12-16）**：数据市场、血缘、可观测性本轮不做；首页、探索、连接在外壳中对应到织境已有的 004 首页、006 资产搜索与详情、005 数据源管理，页面内容本轮不按 OM 重做 |
| 与织境外壳的关系 | 004 的导航为首页、数据资产、Agent 三个模块，含“新对话”入口；OM AI 外壳无顶栏、模块加二级面板、设置为模态框，对话位置留给插件 | **已决定（2026-12-16）**：按 AI 视图统一重做织境外壳，优先实施；侧栏顶部的对话位置留给织境 Agent（“新对话”与最近会话），007 恢复前显示为未开放 |
| Persona | AI Context、侧栏定制、默认模式都以 OM Persona 为单位；织境身份由 Keycloak 承载 | **已决定（2026-12-16）**：组织层级由 Keycloak 组承载，BFF 同步为 OM 团队；角色以 Keycloak 为准（采用团队默认角色同步，还是 OM 按身份提供方令牌同步角色，实测后在 044 中确定，044 为 2026-12-16 从 042 拆出的身份与组织对齐特性）；Persona 按岗位划分并绑定到团队，成员自动继承，允许多 Persona 用户在界面切换视角。Persona 只决定呈现与 AI 上下文范围，不承载权限（`svc/security/policyevaluator/SubjectContext.java:58-74`；`spec/entity/teams/team.json:151`） |
| AI Context | 开源可用，不依赖 LLM，写操作仅管理员；Agent 经 OM MCP 读取 | **已决定**：纳入复刻（043）；与 017 上下文交付、009 MCP 的关系在 043 spec 中说明 |
| 当前领域 | AI 模式用户菜单可切换当前领域，选中后所有查询按领域过滤（第 2.1 节） | **已决定（2026-12-16）**：042 复刻领域切换界面；044 在 OM 中建立领域，领域清单与资产归属由负责人在 044 spec 中确定 |
| 待办入口 | AI 模式下待办任务在个人空间 `/inbox/tasks`，不在侧栏 | 008 审批中心按此组织，还是沿用 004 首页下的“审批”入口 |
| 记忆抽取 | 需配置 LLM；织境的模型调用经 AI 网关（ADR-0013） | **已决定（2026-12-16）**：本轮不做，只做手工记忆；界面如实显示 OM 返回的抽取不可用状态，待 AI 网关接入大模型（009）后再议 |
| 侧栏定制 | 管理员按 Persona 定制 | **已决定（2026-12-16）**：纳入 042 首版，数据存于 OM docStore 的 Persona 文档 |
| 仅 Collate 的部分 | 见第 3.5 节 | 确认不复刻；对话助手由织境自己的 Agent 能力承担 |

## 6. 未能核实与实测待办

1. 本次未在运行中的 2.1.1 实例上逐页查看 AI 模式；原型前应以普通用户和管理员分别进入 AI 模式核对第 2、3 节（云端环境当前状态需先确认）。
2. docStore 中 `persona.*` 文档的写权限确切规则【未核实】。
3. AI Context 规则的“搜索过滤”默认值：schema 描述称创建时省略则写入 true，后端未找到对应代码【未核实】。
4. 普通成员调用 `GET /v1/personas/me/context` 的实际结果与耗时，需用织境的委托令牌实测。
5. AI 治理实体（`/v1/aiApplications` 等）在开源界面中是否有入口【未核实】。

## 7. 来源

- 外壳与导航：`ui/src/constants/appMode.constants.ts`、`ui/src/hooks/useAppMode.ts`、`ui/src/components/Auth/AuthProviders/AuthProvider.tsx`、
  `ui/src/components/AppRouter/AppRouter.tsx`、`ui/src/components/platform/ai-shell/`（AppShell、Sidebar、AppModeRoutes、KeepAliveRoutes、sharedAppModules、appModeExtensions）、
  `ui/src/utils/LeftSidebarClassBase.ts`、`ui/src/utils/extensionPoints.ts`、各模块 `*.module.tsx`、`ui/src/pages/CustomizeAppModeSidebarPage/`、
  `ui/src/pages/Settings/DefaultAppModePage/`、`ui/src/pages/platform/persona/PersonaAppLayoutPage/`、`ui/src/components/AppModeSwitcher/`。
- AI 页面：`ui/src/pages/ContextCenterPage/`、`ui/src/components/ContextCenter/`、`ui/src/components/governance/glossary/GlossaryReview/`、
  `ui/src/pages/SparqlPlayground/`、`ui/src/rest/`（PersonaAPI、rdfAPI、ontologyAPI、DocStoreAPI、settingConfigAPI、userAPI）。
- 后端与契约：`svc/resources/teams/PersonaResource.java`、`UserResource.java`、`svc/resources/docstore/DocStoreResource.java`、`svc/aicontext/`、
  `svc/resources/context/ContextMemoryResource.java`、`svc/resources/drive/ContextFileResource.java`、`svc/resources/knowledge/KnowledgePageResource.java`、
  `svc/context/center/`、`svc/resources/ontology/`、`svc/resources/rdf/RdfResource.java`、`svc/resources/ai/`、`svc/security/JwtFilter.java`；
  `spec/api/configuration/appConfiguration.json`、`spec/type/personaPreferences.json`、`spec/type/personaContextDefinition.json`、`spec/type/personaContext.json`、
  `spec/system/ui/navigationItem.json`、`spec/system/ui/uiCustomization.json`、`spec/entity/data/contextFile.json`、`page.json`、`spec/entity/context/contextMemory.json`；
  `conf/openmetadata.yaml`；`mcp/resources/json/data/mcp/tools.json`、`mcp/java/org/openmetadata/mcp/tools/`。
- OM 设计记录：`adr/` 下 2026-10-16、2026-10-19、2026-10-22、2026-11-09、2026-11-15 各篇。
- e2e：`pw/e2e/Features/AppMode/`、`pw/e2e/Features/AIMode/`、`pw/e2e/Features/PersonaAIContext*.spec.ts`、`pw/constant/sidebar.ts`。

## 8. 负责人决定与安全注意（自旧调研迁入）

**负责人决定（2026-12-15）**

| 事项 | 决定 |
| --- | --- |
| 复刻范围 | 治理（术语库、本体浏览器、分类、指标、工作流）与上下文中心（概览、文章、文件、记忆、归档）一并复刻，不含列批量操作。本体页面最终承载工业语义（ADR-0008），可先只复刻一部分 |
| 工作流 | 做完整的流程编辑器（新建、删除、修改流程图），不只做 OM 开源界面开放的部分；原型前先用接口实测新建、修改、校验、触发一个自定义流程 |
| OM 版本 | 先升级到 2.1.1 再复刻（031，已于 2026-12-16 验收） |
| 尚未决定 | 文件功能的对象存储选型；BFF 访问 OM 的身份；特性编号与拆分 |

2026-12-16 负责人追加：复刻 OM 2.1.1 的 AI 视图，包括其导航组织方式（见第 5 节待决事项）。

**安全注意**

- **BFF 身份**：BFF 现有两种 OM 调用方式：经 Keycloak 令牌交换以用户身份调用（`OmClient`），以及使用静态令牌调用（`OntologyClient`）（`services/bff/src/contexture_bff/main.py`）。
  复刻页面若用静态令牌（机器人或管理员），OM 的实体级授权、记忆可见性、AI Context 的成员物化都会按该令牌身份计算，用户看到的数据会超出本人权限。
  建议复刻页面一律按当前用户身份访问 OM。
- **仅管理员的接口**：AI Context 写接口、`/v1/rdf/sparql`、关系类型旧设置接口的写操作、工作流页面（界面层）等；非管理员调用会得到 403，原型须设计对应状态。
- **不按资产权限过滤的接口**：`POST /v1/rdf/sparql/agent` 的结果不按资产权限过滤；管理员预览的 AI Context 文档不按成员权限过滤。BFF 不应把这类接口直接暴露给浏览器。
- **界面权限与后端不一致**：OM 界面对文件、归档按 page 资源判断权限，后端按 contextFile、folder 授权；复刻时按后端资源类型取权限（`GET /v1/permissions/{resource}/{id}` 等，`svc/resources/permissions/PermissionsResource.java`）。
- **全局配置**：关系类型、工作流定义、分类、Persona 是全局的；RDF 不按领域过滤。

## 9. AI 模式的实现与接口调用

逐页的路由、权限、结构、接口调用（时机、方法与路径、关键参数、后端授权、出处）见附录目录 [OM2.1.1-AI模式接口明细](OM2.1.1-AI模式接口明细/)，共约 700 条接口调用记录：

| 附录 | 范围 | 深度 |
| --- | --- | --- |
| [A-外壳](OM2.1.1-AI模式接口明细/A-外壳.md) | 启动请求链、侧栏与二级面板、用户卡片与模式切换、设置与个人空间模态框、KeepAlive、外壳级接口总表 | 细 |
| [B1-术语库与本体浏览器](OM2.1.1-AI模式接口明细/B1-术语库与本体浏览器.md) | 术语库、术语、评审、导入导出、本体浏览器、SPARQL Playground | 细 |
| [B2-分类指标工作流](OM2.1.1-AI模式接口明细/B2-分类指标工作流.md) | 分类与标签、指标与指标组、工作流构建器与执行历史，含开源界面未用的工作流接口 | 细 |
| [C-上下文中心](OM2.1.1-AI模式接口明细/C-上下文中心.md) | 布局、概览、AI Context、文章、文件、记忆、归档 | 细 |
| [D1-首页探索实体与个人空间](OM2.1.1-AI模式接口明细/D1-首页探索实体与个人空间.md) | 首页、探索、实体详情（以表为例）、血缘、Inbox 活动与任务（含术语审批完整接口链） | 细（任务）／中 |
| [D2-连接可观测性数据市场](OM2.1.1-AI模式接口明细/D2-连接可观测性数据市场.md) | 连接、可观测性、数据市场 | 页面级 |

附录由源码逐条追踪写成，关键接口已抽查（后端 `@Path` 与授权调用存在）；附录中【推断】【未核实】标注照原样保留。

### 9.1 跨页面的实现要点

| 要点 | 事实 | 对织境的含义 |
| --- | --- | --- |
| 页面复用 | 治理、首页、探索、实体详情、血缘、数据市场在 AI 模式下与 Classic 是同一组件，只在外观上分支；实体链接仍生成 Classic 路径（如 `/table/<fqn>`），`/entity/*` 为预留路由 | 复刻 AI 视图的主要工作在外壳与信息架构，页面内容与接口按单页复刻 |
| 启动请求链 | 免鉴权配置 → 认证配置 → `GET /v1/users/loggedInUser` → 并行用户偏好与 `appConfiguration` → Persona 文档 `persona.<fqn>` → `GET /v1/permissions?limit=100` → `GET /v1/apps/installed`，最后一步返回前外壳一直为加载态 | 织境由 BFF 聚合为一次会话初始化接口，Persona 文档只读一次（OM 最多读 3 次） |
| Persona 请求头 | 所有请求带 `X-OpenMetadata-Persona`，后端据此构造授权上下文、AI Context 与 MCP 搜索范围（`ui/src/hoc/withActivePersonaHeader.ts`；`svc/security/JwtFilter.java:424`） | BFF 以用户委托令牌调用 OM 时须带当前 Persona |
| 领域过滤 | 选了当前领域时，每个 GET 追加 `domain=<fqn>`，搜索改写 `query_filter`；切换领域会写用户默认领域并整页刷新（`ui/src/hoc/withDomainFilter.tsx:256-290`） | 织境是否提供“当前领域”需决定；提供则由 BFF 统一注入 |
| 待办与活动 | 已删除 `/v1/feed`；任务为独立实体 `/v1/tasks`（含 `availableTransitions`），活动 `/v1/activity`，讨论 `/v1/conversations` | 008 以 `/v1/tasks` 为准 |
| 术语审批接口链 | `GET /v1/tasks/visible?statusGroup=open` → `GET /v1/tasks/{id}?fields=…,availableTransitions` → `GET /v1/permissions/task/{id}`（`ResolveTask`）→ `POST /v1/tasks/{id}/resolve`（`transitionId`、`resolutionType`、`comment`）；只有被指派人（术语评审人）能决定，提交者不能批准自己的任务；默认工作流生成的任务类型为 RequestApproval（附录 D1 依据集成测试，未在运行环境验证） | 008 首版的接口基线；术语库“评审”标签页用同一组任务接口（`GET /v1/tasks?aboutEntity=<fqn>`） |
| 搜索依赖 | 探索、标签使用次数、指标状态过滤、文章列表与树、文件搜索、记忆过滤都走搜索索引；`/v1/search/query` 后端不做授权，行级可见性取决于搜索设置 `enableAccessControl` | 部署须确认该开关开启；OpenSearch 是这些页面的硬依赖 |
| 两层授权 | 文件、记忆在策略授权之外还按可见性（私有、共享、实体、公开）与所有者过滤；AI Context 写操作、SPARQL 执行、RDF 导出仅管理员 | BFF 必须以真实用户身份调用，不能用服务账号代取 |
| 界面与后端权限错位 | 文件、归档按 page 资源显隐按钮，后端按 contextFile 授权；RDF 导出按钮对非管理员可见但点击 403；AI Context 只看是否管理员 | 复刻按后端资源取权限，原型标出 403 状态 |
| 实时更新 | AI 外壳不订阅 WebSocket；`LiveRefreshBoundary` 依赖的 `markRouteDirty` 在开源版无调用方；CSV 导出在推送静默 10 秒后轮询 `/v1/csvAsyncJobs/{id}`；异步删除完成推送在 AI 模式下无人接收【推断】 | 织境按轮询或操作后刷新设计，不依赖 OM 推送 |
| 异步与审批门 | 写操作受审批门约束时可能返回 202 并带 `X-OpenMetadata-Pending-Change-Count`；资产增删、移动、删除、导入导出为异步作业 | BFF 契约需表达“已提交待审批”与“异步进行中”两种结果 |
| 数据不一致处 | 记忆在列表行删除为硬删，在编辑弹窗删除为软删；拖拽移动术语用 `PATCH /parent`，菜单“修改父级”用 `moveAsync` | **记忆删除统一为硬删（负责人决定 2026-12-16）**；术语移动两种接口均为 OM 正常用法，按实现需要选用 |

### 9.2 各模块要点

- **外壳**（附录 A）：外壳常驻请求只有 Inbox 徽标两个（`/v1/tasks/visible?statusGroup=open&limit=1`、`/v1/conversations?filterType=MENTIONS&limit=1`，30 秒缓存，无轮询）；每次路由变化上报一次页面访问埋点；无全局搜索框与公告横幅；
  进入上下文中心时读 4 个计数及书签、快捷链接（按标签逐个查询）。设置在模态框中，系统设置写操作仅管理员。
- **术语库与本体浏览器**（附录 B1）：术语树按层懒加载（`directChildrenOf`）；关系类型来自 `GET /v1/relationshipTypes?limit=1000`；新建抽屉每次读 Intake Form（`GET /v1/governance/intakeForms/entityType/{type}`，404 视为无表单）；
  本体浏览器模型视图逐术语库读术语（每页 300），数据视图 `GET /v1/glossaryTerms/ontology/data`（偏移上限 48）与统计均要求 glossaryTerm 的 VIEW_ALL；RDF 导出仅管理员，后端另有只需 VIEW_ALL 的 `/v1/glossaries/{id}/exportOntology` 未被界面使用。
- **分类、指标、工作流**（附录 B2）：标签使用次数为 `POST /v1/search/aggregate`；指标列表无过滤时走 `GET /v1/metrics/hierarchy`，健康度逐行 `GET /v1/metrics/{id}/observability`；指标组写接口无界面使用；
  工作流开源界面可校验（`POST …/validate`）、整体保存、暂停恢复、手动运行、看执行历史，新建、删除、结构编辑由界面能力位关闭，后端接口齐全。
- **上下文中心**（附录 C）：五组资源（pages、drive/files、drive/folders、memories、personas aiContext）；文章编辑器防抖自动保存（3 秒，新建 10 秒）；文件 multipart 上传默认 5 MiB、并发 3，未配置对象存储返回 503；
  AI Context 规则编辑器复用高级搜索的查询构建器，依赖 `/v1/metadata/types/customProperties` 与 `/v1/search/aggregate`；生成中每秒轮询配置。
- **首页、探索、实体、Inbox**（附录 D1）：首页 8 个小组件各有独立接口，布局读 Persona 文档；探索只依赖三个搜索接口；未读数用浏览器本地时间戳计算，无服务端已读状态。
- **连接、可观测性、数据市场**（附录 D2）：连接列表用 2.1.1 新增的 `GET /v1/services/overview`；连接测试为异步自动化工作流并依赖 Airflow；**开源版 AI 模式服务详情没有采集管道标签页**（由 Collate 插件注入），而织境 005 已交付采集管理；
  可观测性独有事件分组与 AI 告警表单；数据市场为 Classic 页面换页头，其自然语言搜索接口开源后端不存在。


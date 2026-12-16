# Research：042 AI 视图外壳与信息架构

2026-12-16 · 输入：[spec.md](spec.md)、[om-parity.md](om-parity.md)（§1.1、§3、§5.1）、确认原型 `dd839fa`。
OM 源码均为锁定版本 `2.1.1-release`（`69b4f421`，部署镜像 `2.1.1-ctx.1`，`deploy/components/openmetadata/values/base.yaml:3`），
路径缩写：`$UI` = `openmetadata-ui/src/main/resources/ui/src`，`$SVC` = `openmetadata-service/src/main/java/org/openmetadata/service`，
`$SPEC` = `openmetadata-spec/src/main/resources/json/schema`。只阅读 OM 源码理解行为，不复制界面代码（宪法 III）。

## R1 侧栏导航项标识与 OM 模块标识的对应

- **Decision**：织境侧栏一级模块的稳定标识直接使用 OM AI 模式的模块 `id`，“更多”节点用 `more`：

  | 织境模块 | 标识（存入 OM 文档） | OM 出处 | navOrder |
  | --- | --- | --- | --- |
  | 首页 | `home` | `$UI/components/discovery/home/home.module.tsx:27` | 0 |
  | 探索 | `explore` | `$UI/components/discovery/explore/explore.module.tsx:25` | 10 |
  | 连接 | `connections` | `$UI/components/integration/connections.module.tsx:329` | 20 |
  | 治理 | `govern` | `$UI/components/governance/govern/govern.module.tsx:38` | 65 |
  | 上下文中心 | `context-center` | `$UI/components/discovery/context-center/contextCenter.module.tsx:115` | 80 |
  | 更多 | `more` | `$UI/components/platform/ai-shell/Sidebar/navConfig.ts:37` | — |

  二级项标识同样取 OM 的 `subNav` key，供 FR-020 的模块声明与后续特性使用，但不进入 Persona 文档（OM 文档只存一级与“更多”）：
  治理 `glossary`、`ontology-explorer`、`tags`、`metrics`、`workflows`（`govern.module.tsx:60-87`）；
  上下文中心 `dashboard`、`ai-context`、`articles`、`documents`、`memories`、`archive`（`contextCenter.module.tsx:245-280`）。
  织境路由段与 OM key 不同的（`ontology`、`classifications`、`overview`、`files`）在模块声明中分别登记“标识”与“路径”两字段。
- **Rationale**：FR-040 要求织境与 OM 读同一份定制。用 OM 的 id，OM 自身界面能识别织境保存的项，织境也能识别 OM 保存的项；
  织境不认识的 OM 模块（`observability`、`marketplace`、`lineage` 等）按 FR-042/044 忽略显示、保存时原样保留。
- **Alternatives**：织境自有标识 + 映射表（多一层转换，OM 界面会把织境的项当作未知项丢弃）；否决。

## R2 Persona 侧栏定制文档的格式与读写

- **Decision**：
  - 读：`GET /v1/docStore/name/persona.<personaFqn>`，取 `data.askCollateSidebar`（`$UI/.../Sidebar/useCustomizedMainNav.ts:55-85`、
    `appModeSidebar.constants.ts:20`）。404 → 默认导航（不提示）；其他错误 → 默认导航 + 可重试提示（FR-041）。
  - 格式：`NavigationItem[]`，每项 `{id, pageId, title, isHidden, children?}`，只有 `more` 有 `children`；
    `more` 在数组中的位置即显示位置（`sidebarCustomization.ts:19-28`）。
  - 应用规则按 `applySidebarCustomization`（`sidebarCustomization.ts:107-156`）：隐藏项丢弃、隐藏的 `more` 丢弃整组、
    未知 id 丢弃、从未出现的模块追加到末尾；FR-042 另加“无可见子项不显示更多”“缺少 more 节点时组内子项视为位于末尾”。
  - 写（管理员）：文档已存在 → `PATCH /v1/docStore/{id}`（JSON Patch，只改 `/data/askCollateSidebar`）；不存在 → `POST /v1/docStore`，
    `name = <persona.name>-<personaFqn>`、`fullyQualifiedName = persona.<personaFqn>`、`entityType = "page"`、`data = {askCollateSidebar}`
    （`$UI/pages/CustomizeAppModeSidebarPage/CustomizeAppModeSidebarPage.tsx:137-215`）。保存时把编辑器中的已知项与原文档中的未知项合并，
    未知项保持原位置（FR-044）；`data` 中其他键（OM 的页面布局等）不动。
  - 读权限：持有该 Persona 的用户按名读取不做文档策略检查（OM ADR `docs/decisions/2026-11-02-persona-layouts-are-readable-through-persona-assignment.md`）。
    写仍需文档编辑权限，非管理员写权限待 044 建好 Persona 后实测（spec Assumptions）。
- **Rationale**：与 OM 同一正本（宪法 VII），OM 界面与织境互认。
- **Alternatives**：织境自建表存定制（违反 VII 与 FR-040）；否决。

## R3 会话初始化（FR-055）读取哪些 OM 接口

- **Decision**：BFF 新增 `GET /bff/v1/shell/session`，服务端按顺序调用（全部用用户委托令牌、不带 Persona 头与领域过滤）：
  1. `GET /v1/users/loggedInUser?fields=personas,defaultPersona,defaultDomain,teams,inheritedPersonas`
     （`$SVC/resources/teams/UserResource.java:613`；`inheritedPersonas` 为可取字段，`$SVC/jdbi3/UserRepository.java:177`）。
  2. 若 `defaultPersona` 属于持有集合（R4），`GET /v1/personas/{id}?fields=` 读 `default` 标志（`$SPEC/entity/teams/persona.json:80`），
     判断是否为系统默认（R4）。
  3. 确定当前 Persona 后，读其侧栏定制（R2），每次初始化最多 1 次（SC-002）。
  4. 当前领域取 `defaultDomain`（只需 FQN 与显示名，无须另读领域）。
  不读 `appConfiguration`、偏好、`/apps/installed`（om-parity 2.5）。
- **权限摘要**：042 首版没有按 OM 权限隐藏的导航项（FR-023），因此会话初始化只返回织境角色与“是否织境管理员”（Keycloak realm 角色 `admin`），
  不调用 OM `/permissions`。契约中 `permissions` 对象必有（首版为空对象），其中字段按需追加，供后续特性声明 `requiredPermission` 时扩展（只增不改）。
- **Rationale**：一次请求取齐外壳所需（FR-055）；不为没有消费者的数据多发请求。
- **Alternatives**：浏览器直接按 OM 的启动请求链逐个调用（违反“浏览器只调用 BFF”与 SC-002）；否决。

## R4 持有集合、系统默认与当前 Persona 的判定（FR-030–036）

- **Decision**：
  - 持有集合 = `personas ∪ inheritedPersonas`（FR-030）。不采用 OM `SubjectContext.hasPersona` 把默认值算作持有的定义
    （`$SVC/security/policyevaluator/SubjectContext.java:77-82`），因为离组不清理默认值（`$SVC/jdbi3/TeamRepository.java:1854-1880`）、
    写入只校验存在（`UserRepository.java:340-346`）。负责人 2026-12-16 选 P2：残留默认值只视为未选择，不在 OM 中清理。
  - 有效默认值 = `defaultPersona` 存在、属于持有集合、且不是系统默认 Persona（`persona.default != true`）。OM 只在读取单个用户时回落到系统默认
    （`UserRepository.java:553-554,838-848`），批量列出不回落（`:1413-1441`），所以判断只基于 `loggedInUser`。
  - 当前 Persona（新登录会话）：有效默认值 → 用它；否则持有 1 个 → 用它（不回写）；持有 ≥2 → `unselected` 且需要首次选择；持有 0 → `none`。
  - 同一会话内：会话中保存的选择（`selected`）或“稍后”（`deferred`）若仍有效则保留（FR-036）；失效则清除并重算。
- **Rationale**：负责人决定（系统默认视为未选择、P2）与 044 源码核对一致。
- **Alternatives**：沿用 OM 持有定义（残留默认值长期有效）；044 登录时清理（P1，负责人未选）。

## R5 写默认 Persona 与默认领域，以及读回

- **Decision**：
  - 默认 Persona：`PATCH /v1/users/{id}`，JSON Patch `[{op: add|replace, path: /defaultPersona, value: {id, type: "persona"}}]`，以用户本人身份
    （OM ADR 2026-11-03，用户可把默认值设为已持有的 Persona）。随后再读 `loggedInUser` 读回：读回的本人默认值不等于所选时
    （典型：原无默认值且所选为系统默认，`UserRepository.java:2238-2264` 不保存），结果为 `savedAsDefault=false`，界面只提示“已切换”（FR-033）。
  - 默认领域：同一接口 `path: /defaultDomain`；选“全部领域”时 `op: remove`。读回确认后才返回成功，浏览器随后整页重新加载（FR-038）。
  - 写入失败：Persona 仍在本会话中切换（Edge Cases），返回 `savedAsDefault=false` 与失败原因；领域写入失败则不切换、不重新加载。
  - 每次写入记录结构化审计日志（FR-062）。
- **Rationale**：以 OM 返回值为准，不猜测是否保存成功。

## R5a 应用领域后去掉的“分页参数”（FR-038，2026-12-16 实施时核对）

- **核对**：织境现有地址的查询参数只有 005 的 `tab`、`task`（`SourceDetailView.tsx`、`SourceTasks.tsx`）与登录失败页参数；
  006 的资产搜索条件不写入地址（006 FR-015）。因此截至 042 没有需要去掉的分页参数。
- **Decision**：`apps/web/src/shell/browser.ts` 的 `PAGING_PARAMS` 首版为空表，应用领域后以当前地址（含其余查询参数）整页重新加载；
  后续特性在地址中引入分页参数时登记于该表。不凭 OM 或常识补造参数名。

## R6 当前 Persona 存放位置（FR-056）与会话表

- **Decision**：在 BFF 自有库 `bff.sessions` 增加 3 个可空列：`persona_id`（当前 Persona ID）、`persona_state`（`selected` | `deferred` | 空）、
  `domain_fqn`（会话初始化时取自 OM 的当前领域缓存）。迁移 `0002_shell_state.py`，可回退（删除三列）。会话删除时随行删除。
  - `persona_id` 只在会话初始化或切换时、经 R4 核对后写入；浏览器不传 Persona 用于授权。
  - `domain_fqn` 在每次会话初始化与应用领域时以 OM `defaultDomain` 覆盖，OM 仍是正本；会话内 OM 侧被改动时，下次页面加载生效。
- **Rationale**：spec FR-056 要求服务端会话保存当前 Persona，且同一会话内刷新保留“稍后”；这是现有会话记录的属性，不是新实体（宪法 VII 见 plan）。
  每个 OM 请求都需要 Persona 与领域，缓存在会话行里避免每次请求读 OM 用户。
- **Alternatives**：浏览器 Cookie/本地存储（会被当作未签名输入，违反宪法 IV 与 FR-036）；每个请求读 `loggedInUser`（请求翻倍）；独立表（过度）。

## R7 公共客户端规则的落点（om_client.py）

- **Decision**：
  - 新增请求作用域 `OmScope(persona_id, domain_fqn)`，由 BFF 依赖 `shell_scope` 在每个浏览器会话请求开始时从会话行读取（复用
    `session_or_bearer` 已取得的记录，存入 `request.state`），通过 `contextvars` 传给 `OmClient`；既有 005/006 适配器无需改签名。
    Bearer 直调（无会话）没有作用域：不带 Persona、不过滤领域。
  - `OmClient.request(..., domain_rule=...)` 新增可选参数，显式声明规则时优先；未声明时按 R8 的请求语义分类自动处理。
  - Persona 头：有 `persona_id` 时带 `X-OpenMetadata-Persona: <id>`（OM 按 FQN、名称或 ID 匹配，`SubjectContext.java:124-130`；
    头常量 `$SVC/security/JwtFilter.java:111`）。会话初始化与持有核对的身份读取显式 `persona=False`（FR-057）。
  - 写结果：新增 `request_write()`，返回 `WriteOutcome`（R9）；既有 `request()` 行为不变。
- **Rationale**：Phase 2 计划 §6 要求规则在 `om_client.py` 统一实现、其他特性只复用；ContextVar 让 005/006 现有调用自动获得规则，无须逐个改动。
- **Alternatives**：在每个适配器里显式传作用域（改动 005/006 大量调用点，新特性容易漏）；改 py-core `RequestContext`（公共包，跨特性）；否决。

## R8 领域过滤注入规则（FR-058）

- **Decision**：按 OM `$UI/hoc/withDomainFilter.tsx:30-290` 的语义实现，先豁免、再搜索、再列表：

  | 分类 | 判定（BFF 侧 method + path + 参数） | 处理 |
  | --- | --- | --- |
  | 豁免 | 非 GET 且非搜索 POST；单实体读取（`/{type}/name/{fqn}`、`/{type}/{uuid}` 及其子路径）；`/users/loggedInUser`、`/personas*`、`/docStore*`、`/domains*`；`/tasks*` 带 `aboutEntity`/`aboutEntityIds`/`dataset`；`/activity/entity/*`；显式 `domain_rule=NONE` | 不附加；若调用方带了 `domain` 参数则移除（与 OM `withoutDomain` 一致） |
  | 搜索 | `GET/POST /search/query`、`GET /search/entityTypeCounts`（`query_filter`）；`GET /search/aggregate`（过滤在 `q` 的 JSON 中） | 索引全为 `tag`/`user`/`team` → 不附加；否则把 `bool.should[term = 所选, prefix = 所选 + "."]` 并入 `must`，保留原条件；`domain_search_index` 用 `fullyQualifiedName` 字段，其他用 `domains.fullyQualifiedName`；含 `knowledge_page_search_index` 时另加“字段不存在” |
  | 领域选择器搜索 | 外壳领域列表接口 | 显式 `NONE`（OM `DomainSelect.tsx:122-135`） |
  | 列表 | 其余 GET（含 `/tasks/visible`，`$SVC/resources/tasks/TaskResource.java:747` 接受 `domain`） | 追加 `domain=<fqn>` |

  `aggregate` 与 `entityTypeCounts` 也按搜索处理，使 006 的筛选计数、类型计数与结果在同一领域范围内一致；OM 界面对这两个 GET 只追加
  `domain` 参数（服务端无此参数，`SearchResource.java:883-1060`），这是织境的取舍，记入 om-parity 与 acceptance。
- **Rationale**：FR-058 表逐行对应；规则集中在一处，契约测试逐行覆盖（SC-006）。
- **Alternatives**：调用方各自加过滤（违反计划 §6）。

## R8a OM 服务端按已保存领域缩小列表（2026-12-16 应主协调会话核对补充）

- **事实**（OM 2.1.1 `69b4f421`）：
  - 认证过滤器为每个请求解析“当前领域”= 用户已保存的 `defaultDomain`（`$SVC/security/JwtFilter.java:440-463`、
    `ActiveDomainContext.resolve`）；bot 与个人访问令牌除外。织境 BFF 经令牌交换得到的是用户令牌，因此**会话请求与 Bearer 直调都受影响**。
  - 通用列表入口 `EntityResource` 调 `EntityUtil.addDomainQueryParam`（`$SVC/resources/EntityResource.java:797,824,846`），
    经 `DomainNavFilter.apply` 把列表缩小到该领域及子域（`$SVC/jdbi3/DomainNavFilter.java`），与请求是否带 `domain` 无关；
    请求带的 `domain` 与已保存领域相同时按同一规则处理（`echoesSelection`）。
  - 适用范围：实体有 `domains` 字段且其搜索索引属于 `all` 别名（`EntityUtil.isUserFacingData`），并且不在排除表
    （`DomainFilterExclusions`：user、team、testCase、testSuite、query、task）。`classification`、`tag`、`page` 等保留无领域项，
    分类与标签另保留系统提供项。
  - 限定在父实体下的列表（如 `/databases?service=`）：父实体属于该领域时，没有自身领域的子项随父保留；父实体不属于该领域时只列自身属于该领域的子项
    （`DomainNavFilter.ParentScope`，`EntityUtil.java:1314-1334`）。
  - 单实体读取不缩小（“never blocks a direct read”）；`/search/*` 不在服务端缩小，由 OM 界面在请求中注入（R8）。
- **对 005 的影响**（`ingestionPipeline` 的索引不属于 `all`，不缩小）：见 spec FR-058 补充表。选定领域后，没有领域的数据源（当前 mock-mes、mock-qms、mock-dw 均无领域）
  不出现在连接页列表；按地址打开其详情仍可用，但表数与字段数只计属于该领域的库和表。这是 OM 自身行为，织境不另加豁免；
  织境无法在保留“写入默认领域”（R5、FR-038）的同时让 OM 不缩小这些列表。列入 acceptance 的 005 回归项。
- **对 R7 的修正**：om-client-rules 第 1 节“Bearer 直调不过滤”只指 BFF 不注入；OM 服务端仍按该用户已保存的领域缩小列表。

## R9 写操作三种结果的契约表达（FR-060）

- **Decision**：契约新增 `WriteOutcome`：`{status: "completed" | "pending_approval" | "in_progress", changeRequestId?, pendingChangeCount?, jobId?, message?}`。
  OM 的实际信号（核对后修正 spec FR-060 的措辞）：
  - 单实体 PUT/PATCH 被审批门拦截：HTTP **202**，头 `X-OpenMetadata-Pending-Change: <变更请求 ID>`，正文为修改前的实体
    （`$SVC/util/RestUtil.java:53,150-190`；`$SVC/jdbi3/EntityRepository.java:5017,5519`）→ `pending_approval` + `changeRequestId`。
  - 批量资产操作：200，正文 `{jobId, message}`，部分被拦截时头 `X-OpenMetadata-Pending-Change-Count: n`（`$SVC/resources/EntityResource.java:1819-1858`）
    → `in_progress` + `jobId`，`pendingChangeCount = n`（有则带）。
  - 其余 2xx → `completed`。
  `OmClient.request_write()` 统一识别以上信号；各特性写接口在响应中内嵌 `outcome: WriteOutcome`。042 自身的写接口（Persona 定制保存）也返回它。
- **Rationale**：202 与计数来自不同场景，契约需同时承载；以 OM 实际响应为准。

## R10 外壳前端结构与 004/005/006 改动面

- **Decision**：
  - 新建 `apps/web/src/shell/`（外壳：侧栏、二级面板、用户卡片与菜单、Persona 首次选择、领域选择器、Persona 导航编辑器、个人空间页、公共反馈），
    取代 `layout/` 中的 `AppShell`、`PrimaryNav`、`SecondaryNav`、`PageHeader`（全局页头）、`AccountMenu`；`navigation.ts` 改为模块声明（FR-020）。
  - 模块声明：`{id, label, icon, entry, owns(path), subItems: [{id, omKey, label, icon, path, availability, requiredPermission?, countKey?}], blocks?}`；
    `RouteEntry.module` 的联合类型取消，改为模块 id。
  - 006 的 `SearchBar`、`TopBreadcrumb` 由全局页头移入 `AssetsWorkspace` 自身页头（FR-004）；`AssetsRail` 由全局二级栏移入探索页左侧栏，
    只在探索与资产详情路由显示（`/assets/sources/*` 归“连接”，不显示浏览树）；窄屏抽屉不变。
  - 折叠状态按 `$UI/.../Sidebar/useSidebarState.ts:20-150` 的语义实现：一个 hook 以“当前模块 + 是否窄屏”为上下文键，变化时重新初始化；不写本地存储（FR-003、FR-015）。
  - 404 与“未开放”页沿用 `pages/NotFoundPage.tsx`、`pages/NotOpenPage.tsx`，补“去探索”按钮、模块名页头。
- **Rationale**：Phase 2 计划 §6 指定外壳与 `navigation.ts` 由 042 交付；新目录便于后续特性只在模块声明中追加二级项。
- **Alternatives**：在 `layout/` 原地改（文件职责混杂、与 004 测试纠缠更深）。

## R11 zh-CN 拆分方式（FR-065）

- **Decision**：`apps/web/src/i18n/zh-CN.ts` 保留为汇总出口（`export const zh = {...common, nav, session, ...}`，调用方 `zh.xxx` 不变）；
  各模块文件 `i18n/zh-CN/{common,session,nav,home,shell,governance,contextCenter,inbox,examples}.ts`，后续特性新增 `i18n/zh-CN/<模块>.ts` 并在汇总处加一行。
  单元测试：汇总对象的键在各文件间不重复（拆分时逐个对比旧对象的所有叶子路径与值，保证界面文案不变）；features 内已有就近文案（如 `features/assets/labels.ts`）不迁移。
- **Rationale**：调用点零改动，冲突点从一个文件变为一行汇总；SC-010。

## R12 待办数（FR-051）

- **Decision**：BFF `GET /bff/v1/shell/task-count` → OM `GET /v1/tasks/visible?statusGroup=open&limit=1`，取 `paging.total`；领域按 R8 列表规则自动附加
  （OM 前端同样附加，`withDomainFilter.tsx` 中 `/tasks/visible` 不属于“关于指定资产”的豁免）。浏览器 react-query `staleTime=30s`，键含当前领域；不轮询；失败按 0。
  008 处理任务后调用外壳暴露的 `invalidateTaskCount()`。
- **Rationale**：与 OM 行为一致（om-parity 2.4）。

## R13 领域选择器数据（FR-037）

- **Decision**：BFF `GET /bff/v1/shell/domains` 返回当前用户可见的全部领域层级（OM `GET /v1/domains/hierarchy` 分页取完，`$SVC/resources/domains/DomainResource.java:694`），
  显式跳过领域过滤；浏览器按名称在已加载的树上过滤搜索。
- **Rationale**：044 建立的领域为少量岗位领域（om-parity §5.1 当前 2 个），一次取完足够；不为搜索单独调用 OM 搜索。
  领域数量超过 500 时改为服务端搜索（记入 acceptance 已知限制）。
- **Alternatives**：照搬 OM 的 `search/query?index=domain` 搜索（多一个接口与转义处理，当前规模不需要）。

## R14 测试策略与环境

- 单元：BFF 判定逻辑（R4）、领域规则（R8，逐行 + 父子域、相似前缀、无领域、已有条件、混合索引、GET/POST）、写结果识别（R9）、定制合并（R2）；
  前端折叠状态表（FR-015 每行）、模块声明与路由匹配（FR-011 每行）、定制应用规则（FR-042）、文案拆分一致性。
- 契约：`services/bff/tests/contract/` 新增 shell 接口契约测试，扩展 `om_fake.py`（loggedInUser、personas、docStore、users PATCH、domains/hierarchy、tasks/visible，以及 202/批量信号）。
- 集成（`-m cluster`，真实 OM 2.1.1 + Keycloak）：依赖 044 建立的 Persona、团队与领域；开发机无 Docker（计划 §7），集成与 e2e 经主协调会话排队使用云端集群。
- e2e：Playwright，1280 与 768（窄屏 ≤850）两种视口；改写 `shell-navigation.spec.ts`，回归 `assets.spec.ts`、`sources.spec.ts`。

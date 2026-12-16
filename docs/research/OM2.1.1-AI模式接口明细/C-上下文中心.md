# C 组：AI 模式上下文中心（Context Center）页面与接口

> 源码基准：OpenMetadata 2.1.1-release（69b4f421）。路径缩写：`ui/src` = openmetadata-ui/src/main/resources/ui/src；`svc` = openmetadata-service/src/main/java/org/openmetadata/service。
> 本文件只描述行为与接口，不含任何 UI 代码/样式/文案摘录。未标注 = 源码核实；【推断】；【未核实】。

## 本组结论摘要

1. 上下文中心共用 5 组后端资源：`/v1/contextCenter/pages`（文章/快捷链接，实体类型 `page`）、`/v1/contextCenter/drive/files`（文件，`contextFile`）、`/v1/contextCenter/drive/folders`（文件夹，`folder`）、`/v1/contextCenter/memories`（记忆，`contextMemory`）、`/v1/personas/{id}/aiContext*`（AI Context，挂在 Persona 上，写操作一律 `authorizeAdmin`）。另用到 `/v1/search/query`、`/v1/tasks`（冲突评审）、`/v1/permissions/{resource}`。
2. 授权是“策略 + 可见性”两层：文件与记忆在策略授权（VIEW_BASIC/EDIT_ALL/DELETE/CREATE）之外，还有按 `shareConfig`（Private/Shared/Entity/Public）和 owner/admin 判定的可见性过滤（`ContextFileVisibility`、`ContextMemoryVisibility`），列表数量也按可见性重算；抽取（extract）与抽取审批（extractedApproval）只允许文档 owner（含 owning team 成员）或 admin。复刻时 BFF 必须原样透传用户身份，不能用服务账号代取。
3. 前端权限显隐有错位：文件页、归档页都取 `GET /permissions/page`（文章资源）来决定文件的新建/编辑/删除/恢复按钮，而后端按 `contextFile` 授权；AI Context 只看 `isAdminUser`；记忆页取 `GET /permissions/contextMemory`。
4. 列表取数分两条路：文章列表在“有搜索词或快速过滤”或“排序项无 REST 字段”时走 `GET /search/query?index=page`，否则走 `GET /contextCenter/pages?sortBy&offset`（后端本身在带 sortBy 时也改走搜索索引）；文章层级树走 `GET /contextCenter/pages/search/hierarchy`（基于搜索）；文件搜索走 `index=contextFile`；记忆只要带 `statuses/q/assets/author/pinned/sortBy/offset` 之一就由后端改走搜索索引。复刻需要 OM 搜索索引可用。
5. 实时刷新：ContextCenterLayout 用 LiveRefreshBoundary 包页面，设计为 WebSocket 推送 → `markRouteDirty` → 重挂载页面；但 2.1.1 全仓没有任何地方调用 `markRouteDirty`，LiveRefreshBoundary 也未传 `maxAgeMs`，实际不存在 WebSocket 驱动的刷新。上下文中心唯一的轮询是 AI Context 在 `cacheState=GENERATING` 时每 1 秒重读配置，以及归档硬删后最多 5 次、每次间隔 1 秒的计数核对。
6. 复刻难点：文章块编辑器 + 防抖自动保存（3s/新建 10s）+ 本地草稿合并；文章树拖拽移动（JSON Patch 改 `parent`）；文件 multipart 上传（默认 5 MiB 上限，前端同值校验，并发 3）与 Blob 下载/zip；记忆的状态机（`entityStatus` + `test /updatedAt` 乐观锁）与冲突评审（Task 系统）；AI Context 规则编辑器复用 OM 高级搜索 QueryBuilder（依赖 `/metadata/types/customProperties`、`/search/aggregate`）。
7. 源码里有但 AI 模式页面没用到的接口：`restoreKnowledgePage`（文章不进归档页）、`getPageHierarchy`（非搜索版树）、`getMemoryDerivations`（只在治理/词汇表提案里用）、`unpin/pin` 的按钮（行组件接收回调但不渲染，“置顶”标签和计数也被注释掉）、`/contextCenter/drive/folders/restore`。

---

### ContextCenterLayout（所有上下文中心路由的外壳）
- 路由与入口：`contextCenterModule`（`ui/src/components/discovery/context-center/contextCenter.module.tsx:114-290`，navOrder 80，prefix `/context-center`）为每个子路由各包一层 `ContextCenterLayout`（`ui/src/components/ContextCenter/ContextCenterLayout/ContextCenterLayout.tsx:52-161`）。二级面板 6 项：概览、AI Context、文章、文件、记忆、归档（`contextCenter.module.tsx:237-289`）。`/context-center` 重定向到 `/context-center/overview`（`:123-127`）。
- 权限：外壳本身不取权限；快捷链接弹窗传入写死的“全可编辑”权限对象（`ContextCenterLayout.tsx:45-50`）。
- 页面结构：只渲染 LiveRefreshBoundary 包裹的子页面 + 两个弹窗：上传文件弹窗（`UploadDocumentModal`）、快捷链接表单弹窗（`QuickLinkFormModal`）。三个“意图”（Intent）监听：UploadFile、CreateArticle、AddQuickLink（`:73-91`），这些意图由 AI 外壳侧栏的上下文中心子面板按钮发出（`ui/src/components/platform/ai-shell/Sidebar/Sidebar.tsx:92-98`）。
- 二级面板徽标（侧栏，非外壳本身，但只在上下文中心子面板激活时启用）：`useContextCenterBadges`（`ui/src/components/platform/ai-shell/Sidebar/useContextCenterBadges.ts:39-84`，在 `Sidebar.tsx:88` 以 `isContextCenter` 为 enabled）。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 侧栏子面板激活（react-query） | GET /v1/contextCenter/pages | limit=0 | 文章徽标数（取 paging.total） | 列表 VIEW_BASIC（page） | useContextCenterBadges.ts:40-47；svc/resources/knowledge/KnowledgePageResource.java:122 起 |
| 同上 | GET /v1/contextCenter/drive/files | limit=0, fields=owners,folder,memoryCount,neverExtracted, orderBy=DESC | 文件徽标数 | VIEW（按 fields 计算的 view 操作）+ 可见性重算 total | useContextCenterBadges.ts:49-54；ui/src/rest/assetAPI.ts:121-137；svc/resources/drive/ContextFileResource.java:170-305 |
| 同上 | GET /v1/contextCenter/drive/files | limit=0, include=deleted | 归档徽标数 | 同上 | useContextCenterBadges.ts:56-63 |
| 同上 | GET /v1/contextCenter/memories | limit=0, statuses=Approved,Unprocessed | 记忆徽标数（statuses 触发搜索型列表） | VIEW_BASIC（contextMemory）+ shareConfig 可见性在搜索查询里过滤 | useContextCenterBadges.ts:65-73；svc/resources/context/ContextMemoryResource.java:169-260,536-540 |
| Intent.CreateArticle | POST /v1/contextCenter/pages | body: name=`Article_<8位随机>`, displayName='', description='', pageType=Article, owners=[当前用户], page={publicationDate, relatedArticles:[]} | 新建空文章后跳转详情（hash=创建标记，详情页用长防抖） | CREATE（page） | ui/src/utils/ContextCenterPureUtils.ts:123-153；KnowledgePageResource.java:602-624 |
| 快捷链接弹窗保存 | POST /v1/contextCenter/pages | name=`QuickLink_<8位随机>`, pageType=QuickLink, page={url}, displayName, description, owners, tags（标签+术语合并）, relatedEntities | 新建快捷链接，并失效文章计数缓存 | CREATE（page） | ContextCenterLayout.tsx:93-128 |
| 快捷链接弹窗：关联资产下拉打开/输入 | GET /v1/search/query | index=dataAsset, q=`*文本*`, from/size=PAGE_SIZE | 资产候选 | 搜索接口（结果按 RBAC 过滤）【推断：授权细节不在本组范围】 | ui/src/components/KnowledgeCenter/QuickLinkFormModal/QuickLinkFormModal.tsx:203-226 |
| 快捷链接弹窗：标签选择器 | GET /v1/tags 等（TagSelector 内部） | 分类过滤器在弹窗打开期间设为 KnowledgeCenter 分类之外的范围【推断】 | 标签候选 | — | QuickLinkFormModal.tsx:190-201 |
| 上传弹窗（见“文件”节） | POST /v1/contextCenter/drive/files/upload | multipart | 上传 | CREATE（contextFile） | ContextCenterLayout.tsx:141-152 |

- 状态：新建失败用错误 toast；无专门空/错误态。
- 实时更新：`LiveRefreshBoundary`（`ui/src/components/platform/ai-shell/LiveRefreshBoundary/LiveRefreshBoundary.tsx:26-38`）在 `useRouteActivation` 回调原因为 `dirty` 或 `maxAge` 时把子树 key +1 强制重挂载；`dirty` 只能由 `RouteActivationStore.markRouteDirty`（`ui/src/components/platform/ai-shell/context/RouteActivationContext.tsx:88-91`）产生，而全仓无调用方；`maxAge` 需要 `maxAgeMs` 选项，LiveRefreshBoundary 未传。结论：2.1.1 无实际 WebSocket 刷新频道作用于上下文中心；注释中提及的“contextMemory/page 变更”频道【未核实：服务端是否推送，UI 未订阅】。外壳 keep-alive：切回路由不重载（`revalidateOnFocus:false`）。
- 未核实：侧栏子面板里三个按钮的显隐条件（Sidebar.tsx 未细看）。

### 概览 /context-center/overview
- 路由与入口：二级面板“概览”；`ui/src/pages/ContextCenterPage/ContextCenterDashboardPage/ContextCenterDashboardPage.tsx`。
- 权限：加载时 `GET /permissions/page`（文章资源级），`Create` 决定头部“新建”与“新建文件夹”是否可用（`:143-146,271-280`，文件夹卡片 `:667-673` 区段）。新建按钮外包 `LimitWrapper resource=knowledgeCenter`（`:446-471` 区段），会调用限额接口（仅当限额配置启用时，`ui/src/hoc/LimitWrapper.tsx:40-60`，`/v1/limits/features/knowledgeCenter`【推断：路径见 limitsAPI 测试】）。
- 页面结构：头部（上传文件按钮、新建下拉：文章/快捷链接）；全空时显示功能占位（新建文章、上传文件两个动作 + 三步说明）；否则：3 张“知识支柱”计数卡（文章：总数 + 最近 3 篇；文件：总数 + 文件夹数 + 最近 3 个；记忆：总数 + 最近 3 条带引用次数）、最近浏览卡（来自本地偏好 `recentlyViewedQuickLinks`，无接口）、文件夹卡（可展开看前 5 个文件）、Most Cited 卡（引用次数前 10）。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 页面加载 | GET /v1/contextCenter/pages | fields=tags,page, limit=3, sortBy=updatedAt, sortOrder=desc | 最近文章 + 总数（带 sortBy → 后端走搜索索引） | VIEW_BASIC（page） | Dashboard:191-207；KnowledgePageResource.java:211-224 |
| 页面加载 | GET /v1/contextCenter/drive/files | limit=3, fields=owners,folder,memoryCount,neverExtracted, orderBy=DESC | 最近文件 + 总数 | VIEW + 可见性 | Dashboard:209-222；assetAPI.ts:121-137 |
| 页面加载 | GET /v1/contextCenter/drive/folders | fields=childrenCount, limit=25 | 文件夹列表 + 总数（childrenCount 按可见文件重算） | VIEW_BASIC（folder） | Dashboard:224-235；assetAPI.ts:96-106；svc/resources/drive/FolderResource.java:99-130 |
| 页面加载 | GET /v1/contextCenter/memories | limit=3, sortBy=updatedAt, sortOrder=desc, statuses=Approved,Unprocessed | 最近记忆 + 总数 | VIEW_BASIC + 可见性（搜索查询内） | Dashboard:237-253 |
| 页面加载 | GET /v1/contextCenter/memories | limit=10, sortBy=appliedCount, sortOrder=desc（无 statuses） | Most Cited；后端对 appliedCount 追加 usageCount 次级排序 | 同上 | Dashboard:255-269；ContextMemoryResource.java:536-541 |
| 页面加载 | GET /v1/permissions/page | — | 资源级权限 | 任何已登录用户（返回自身权限） | Dashboard:271-280；ui/src/rest/permissionAPI.ts:57-63 |
| 文件夹卡展开某文件夹（首次） | GET /v1/contextCenter/drive/files | folderId, limit=5 | 文件夹内前 5 个文件（缓存到 Map） | VIEW + 可见性 | ui/src/components/ContextCenter/DashboardFoldersCard/DashboardFoldersCard.component.tsx:52-66 |
| 新建文件夹弹窗提交 | POST /v1/contextCenter/drive/folders | name, displayName | 新建后重拉文件夹列表 | CREATE（folder） | ui/src/components/ContextCenter/CreateFolderModal/CreateFolderModal.component.tsx:59；FolderResource.java:230-236 |
| 新建 → 文章 | POST /v1/contextCenter/pages | 同外壳 CreateArticle | 新建并跳转 | CREATE | Dashboard:149-151 |
| 新建 → 快捷链接保存 | POST /v1/contextCenter/pages | 同外壳快捷链接 | 新建并插入最近列表 | CREATE | Dashboard:153-189 |
| 上传文件 | POST /v1/contextCenter/drive/files/upload | 见文件节 | 上传后本地插入最近文件 | CREATE | Dashboard:298-304 |

- 点击行为：文章 → 文章详情路由；快捷链接 → 新窗口打开安全 URL（不请求）；文件 → `/context-center/documents?document=<id>`；记忆 → `/context-center/memories?memory=<name>`（`Dashboard:311-341`）。
- 状态：每卡独立 loading（骨架）；任一请求失败 toast；四类计数都为 0 且非加载时显示整页空占位（`:129-141`）。无权限态无专门处理。
- 实时更新：无（见外壳）。
- 未核实：限额接口的确切路径与 OSS 是否启用。

### AI Context 列表 /context-center/ai-context
- 路由与入口：二级面板“AI Context”；`ui/src/pages/ContextCenterPage/ContextCenterAIContextPage/ContextCenterAIContextPage.tsx`。
- 权限：仅用 `useAuth().isAdminUser`；非 admin 不请求状态接口、启用开关禁用（`:94-97,287`）。路由无 AdminProtectedRoute。
- 页面结构：Persona 表格，列：Persona（显示名/名称）、用户数（userCount）、规则数、包含实体数、预算占用（token 进度条，字符预算/4 估算）、新鲜度徽标（含生成时间）、启用开关。行点击进入详情 `/context-center/ai-context/<personaFqn>`。游标分页，URL 持有游标与页码，只支持相邻页跳转（`:122-133`）。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 加载/翻页 | GET /v1/personas | fields=userCount,contextDefinition, limit=pageSize, before/after | Persona 列表 | VIEW_BASIC（persona） | AIContextPage:88-113；svc/resources/teams/PersonaResource.java:153-198 |
| 加载/翻页（仅 admin，并行） | GET /v1/personas/aiContext/status | limit, before/after（与上同游标） | 每个 persona 的缓存状态、entitiesIncluded、tokensEst、lastGeneratedAt | authorizeAdmin | AIContextPage:95-97；PersonaResource.java:478-522 |
| 启用开关切换（乐观更新，失败回滚） | PUT /v1/personas/{id}/aiContext | body: enabled, cacheTtlMinutes, characterBudget（后两者原值带上，因接口整体覆盖） | 启停 | authorizeAdmin | AIContextPage:149-168；PersonaResource.java:331-356 |

- 状态：loading 遮罩；无 persona 时空占位；失败 toast 且清空列表；非 admin 只见配置列（状态列为空/占位）。
- 实时更新：无。

### AI Context 详情 /context-center/ai-context/:fqn（PersonaAIContext）
- 路由与入口：列表行点击；`ContextCenterAIContextDetailPage.tsx`（加载 persona）+ `ui/src/components/ContextCenter/PersonaAIContext/PersonaAIContext.component.tsx`。
- 权限：`canEdit = isAdminUser`（DetailPage:105-106）；非 admin 只读（设置卡禁用、无“添加规则/预览/恢复”按钮）。注意：预览文档 GET 也是 admin-only，非 admin 打开预览会 403【推断：按钮对非 admin 是否隐藏需看 Header `:157` 区段，`canEdit &&` 包裹了动作按钮】。
- 页面结构：头部（名称、版本号徽标→版本历史抽屉、预览上下文按钮、添加规则按钮）；设置卡（启用开关、字符预算输入、缓存 TTL 分钟输入、缓存状态徽标、上次生成时间；无规则时设置禁用）；提示词卡（多行文本，保存）；规则区（规则卡列表：编辑、删除）；规则编辑抽屉；预览模态；版本历史抽屉。
- 规则编辑字段：名称（唯一性前端校验）、启用、描述、实体类型（`PERSONA_CONTEXT_ASSET_TYPES`，含 knowledge 分组）、过滤条件（QueryBuilder → `queryFilter`，可“在 Explore 中查看”）、filteredInSearch、alwaysInContext、fullyRendered、上下文分节（sections，标注 heavy）、maxAssets（`ContextRuleEditor.component.tsx:426-860` 区段）。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 详情页加载 | GET /v1/personas/name/{fqn} | fields=users,contextDefinition（默认） | persona 基本信息 | VIEW_BASIC（persona） | ContextCenterAIContextDetailPage.tsx:52；ui/src/rest/PersonaAPI.ts getPersonaByName；PersonaResource.java:270-305 |
| 组件挂载 | GET /v1/personas/{id}/aiContext | — | 读取 contextDefinition（rules、prompt、enabled、characterBudget、cacheTtlMinutes、cacheState、lastGeneratedAt） | VIEW_BASIC（persona） | PersonaAIContext:462-486；PersonaResource.java:307-329 |
| 轮询：cacheState=GENERATING 时每 1 秒 | GET /v1/personas/{id}/aiContext | — | 静默刷新直到非 GENERATING | 同上 | PersonaAIContext:487-494 |
| 设置卡开关变化 / 输入框失焦 | PUT /v1/personas/{id}/aiContext | enabled, characterBudget, cacheTtlMinutes（值未变不发） | 保存设置（乐观，失败回滚） | authorizeAdmin | PersonaAIContext:496-531（失焦 `:257,294`） |
| 提示词卡保存 | PUT /v1/personas/{id}/aiContext | 上述三项 + prompt | 保存提示词 | authorizeAdmin | PersonaAIContext:532-564；ContextPromptCard.component.tsx:60 |
| 规则编辑器打开 | GET /v1/metadata/types/customProperties | — | QueryBuilder 字段（全部实体类型的自定义属性，挂载时取一次） | 【未核实】（metadata types 读接口） | ContextRuleEditor/RuleQueryBuilderField.component.tsx:59-69；ui/src/rest/metadataTypeAPI.ts:62-67 |
| QueryBuilder 值下拉输入 | GET /v1/search/aggregate（NLP 启用时 /v1/hybrid/nlq/search/aggregate） | index, field, value=`.*文本.*`, q | 字段值候选 | 搜索接口 | ui/src/utils/AdvancedSearchClassBase.ts:231-250；ui/src/rest/miscAPI.ts:216-244 |
| 编辑器打开且任一字段变化（300ms 防抖） | POST /v1/personas/{id}/aiContext/rules/preview | body=ContextRule（名称空时用占位名） | 预览命中数 matchedCount 与 sampleNames | authorizeAdmin | ContextRuleEditor.component.tsx:258-300；PersonaResource.java:434-447 |
| 提交前（过滤器变更或重新启用时） | POST /v1/personas/{id}/aiContext/rules/preview | 同上 | 校验 queryFilter 合法，错误写回表单 | authorizeAdmin | ContextRuleEditor.component.tsx:306-340 |
| 规则保存（新增） | POST /v1/personas/{id}/aiContext/rules | ContextRule | 新增规则（乐观插入临时 id） | authorizeAdmin | PersonaAIContext:566-603；PersonaResource.java:357-378 |
| 规则保存（编辑） | PUT /v1/personas/{id}/aiContext/rules/{ruleId} | ContextRule | 更新规则 | authorizeAdmin | 同上；PersonaResource.java:380-411 |
| 规则卡删除 | DELETE /v1/personas/{id}/aiContext/rules/{ruleId} | — | 删除（乐观移除，失败回滚） | authorizeAdmin | PersonaAIContext:605-627；PersonaResource.java:413-432 |
| 预览模态打开 | GET /v1/personas/{id}/aiContext/document | — | 编译后的 markdown（含 front matter）、bytes、tokensEst、entitiesIncluded、truncated/truncatedCount、cacheState、generatedAt；回写设置卡状态 | authorizeAdmin | ContextPreviewModal.component.tsx:259-299；PersonaResource.java:449-462 |
| 预览模态“刷新” | POST /v1/personas/{id}/aiContext/document:refresh | — | 强制重新生成 | authorizeAdmin | ContextPreviewModal.component.tsx:267-268；PersonaResource.java:464-476 |
| 预览模态“复制” | 无（剪贴板） | — | 复制 markdown | — | ContextPreviewModal.component.tsx:561 |
| 版本历史抽屉打开 | GET /v1/personas/{id}/versions | — | Persona 版本列表，前端只抽取 contextDefinition 变化构造历史 | VIEW_BASIC（persona） | VersionHistoryDrawer.component.tsx:91-113；PersonaResource.java:200-222 |
| 版本恢复确认 | PATCH /v1/personas/{id} | JSON Patch：add /contextDefinition=旧版（去派生字段），或 remove /contextDefinition | 恢复定义 | authorizeAdmin | VersionHistoryDrawer.component.tsx:115-150；PersonaResource.java:826-854 |
| 恢复成功后 | POST /v1/personas/{id}/aiContext/document:refresh → GET /v1/personas/{id}/aiContext → GET /v1/personas/{id}/versions | — | 重新生成、重读配置、重读历史 | authorizeAdmin / VIEW_BASIC | VersionHistoryDrawer.component.tsx:135-142；PersonaAIContext:729-737 |

- 状态：首次加载整块 Loader；预览模态有加载、加载失败（toast + 错误态）；规则编辑器预览区有加载中/错误/结果三态；无规则时显示空规则占位与“添加规则”入口（仅 admin）。
- 实时更新：仅上表 1 秒轮询（GENERATING）。
- 未核实：PUT aiContext 的请求体是否允许单独更新 prompt（UI 总是带全三项）；`PERSONA_CONTEXT_ASSET_TYPES` 全量取值（`ui/src/constants/PersonaAIContext.constants`）。

### 文章列表 /context-center/articles
- 路由与入口：二级面板“文章”；`ui/src/pages/ContextCenterPage/ContextCenterArticlesPage/ContextCenterArticlesPage.tsx`（无 fqn 时渲染 `KnowledgePageListComponent`）。左侧文章树 `KnowledgePagesHierarchy`，右侧面板 `KnowledgePageListRightPanel`（`isEmbeddedMode()` 在 OSS 恒为 false，故显示）。
- 权限：加载时 `GET /permissions/page`（`ArticlesPage:246-258`）；`Create` 控制头部新建；`ViewAll/ViewBasic` 决定是否取列表（`KnowledgePageListComponent.tsx:642-660`）；树的拖拽需 `EditAll`、删除按钮需 `Delete`（`KnowledgePagesHierarchy.tsx:199-201,656,755`）；快捷链接卡片的编辑/删除按实体权限 `GET /permissions/page/name/{fqn}`（仅快捷链接卡片请求，`KnowledgeCard.tsx:200-210`）。
- 页面结构：头部（标题、搜索框 300ms 防抖、新建下拉：文章/快捷链接，外包 LimitWrapper）；工具栏：快速过滤（domains、owners、tags、tier，基于 `page` 索引聚合）+ 排序（最近更新、字母序、发布日期、热度）（`ui/src/constants/ContextCenter.constants.ts:66-112`）；卡片列表无限滚动（每页 25）；左侧树（展开/全部展开、拖拽移动、删除）；右侧按 KnowledgeCenter 分类标签分组的快捷链接与最近浏览。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 页面加载 | GET /v1/permissions/page | — | 资源级权限 | 已登录 | ArticlesPage:246-258 |
| 列表加载/滚动到底（无搜索、无过滤、排序为“最近更新”或“字母序”） | GET /v1/contextCenter/pages | fields=owners,votes,followers,tags,domains,relatedEntities,dataProducts,reviewers, limit=25, offset, sortBy=updatedAt\|displayName, sortOrder | 文章+快捷链接列表（带 sortBy → 后端走搜索、offset 分页） | VIEW_BASIC（page） | KnowledgePageListComponent.tsx:418-445；ui/src/constants/KnowledgeCenter.constant.ts:55-72；KnowledgePageResource.java:211-224 |
| 有搜索词/快速过滤，或排序为“发布日期/热度” | GET /v1/search/query | index=page, q=搜索词, from=(页-1)*25, size=25, query_filter=快速过滤 ES 查询, sort_field=updatedAt\|displayName.keyword\|page.publicationDate\|totalVotes, sort_order | 搜索型列表，total 取 hits.total | 搜索接口 | KnowledgePageListComponent.tsx:385-416；ui/src/rest/searchAPI.ts:120-180 |
| 快速过滤下拉打开/输入 | GET /v1/search/aggregate | index=page, field=对应字段 | 过滤候选 | 搜索接口 | ArticlesPage:183-195（ExploreQuickFilters）【推断：聚合调用在 ExploreQuickFilters 内部】 |
| 左侧树首次渲染 | GET /v1/contextCenter/pages | limit=0 | 文章总数（react-query 去重） | VIEW_BASIC | KnowledgePagesHierarchy.tsx:160-174 |
| 左侧树加载根/分页 | GET /v1/contextCenter/pages/search/hierarchy | offset, limit=100, activeFqn（详情页时让当前页可见） | 根节点（基于搜索索引） | VIEW_BASIC（ANY 逻辑） | KnowledgePagesHierarchy.tsx:395-410；KnowledgePageResource.java:383-444 |
| 展开节点 / 全部展开（逐层并发） | GET /v1/contextCenter/pages/search/hierarchy | parent=父 FQN, offset, limit=100 | 子节点 | 同上 | KnowledgePagesHierarchy.tsx:228-245,440-460 |
| 树拖拽到另一节点或根 | PATCH /v1/contextCenter/pages/{id} | JSON Patch（compare 原节点与改了 `parent` 的节点；移到根则 parent 去掉） | 移动（FQN 变化） | 按 patch 推导的 EDIT 操作（含 EDIT_ALL） | KnowledgePagesHierarchy.tsx:536-560；svc/resources/EntityResource.java:1365 |
| 拖拽成功后 | GET /v1/contextCenter/pages/search/hierarchy | parent=目标/原父 | 刷新目标与源父节点子列表 | VIEW_BASIC | KnowledgePagesHierarchy.tsx:567-640 |
| 树节点删除确认 | DELETE /v1/contextCenter/pages/{id} | 文章：recursive=true, hardDelete=true；快捷链接：recursive=false, hardDelete=true | 硬删（含子页） | DELETE（page） | KnowledgePagesHierarchy.tsx:1063-1080；KnowledgePageResource.java:891-915；EntityResource.java:1465-1477 |
| 删除后（限额启用时） | 限额接口 | resource=knowledgeCenter | 刷新限额 | — | KnowledgePagesHierarchy.tsx:501 |
| 快捷链接卡片渲染 | GET /v1/permissions/page/name/{fqn} | — | 卡片编辑/删除权限 | 已登录 | KnowledgeCard.tsx:200-210 |
| 快捷链接卡片删除 | DELETE /v1/contextCenter/pages/{id} | recursive=false, hardDelete=true | 硬删 | DELETE | KnowledgeCard.tsx:400-420 |
| 树中点击快捷链接 | GET /v1/contextCenter/pages/name/{fqn} | fields=默认字段集 | 打开编辑弹窗 | VIEW_BASIC | ArticlesPage:214-223 |
| 快捷链接编辑保存 | PATCH /v1/contextCenter/pages/{id} → GET /v1/contextCenter/pages/name/{fqn} | JSON Patch | 更新并重读 | EDIT_* | QuickLinkFormModal.tsx:273-276 |
| 卡片投票 | PUT /v1/contextCenter/pages/{id}/vote | body: updatedVoteType | 点赞/踩 | VIEW_BASIC（vote 只校验可见） | KnowledgePageListComponent.tsx:551-566；EntityResource.java:233-246 |
| 卡片关注/取消关注 | PUT /v1/contextCenter/pages/{id}/followers（body=userId） / DELETE …/followers/{userId} | — | 关注 | 本人或 admin + VIEW_BASIC | KnowledgePageListComponent.tsx:570-615；EntityResource.java:213-256 |
| 新建文章/快捷链接 | POST /v1/contextCenter/pages | 同外壳 | 新建（快捷链接后插入列表并强刷树） | CREATE | ArticlesPage:260-310 |
| 右侧面板加载 | GET /v1/tags | parent=KnowledgeCenter, limit=25 | 知识中心分类下的标签 | 【未核实】（tags 列表） | KnowledgePageListRightPanel.tsx:93-118 |
| 右侧面板：每个标签并发 | GET /v1/contextCenter/pages | fields=owners,tags, tagFQN=<标签> | 该标签下的快捷链接 | VIEW_BASIC | KnowledgePageListRightPanel.tsx:80-91 |

- 状态：权限加载中 Loader；无查看权限时列表不请求（显示无权限占位）；首屏 0 条且无过滤时整页功能占位（新建文章、上传等三步介绍，`ArticlesPage:498-545` 区段）；过滤后为空显示过滤空态；请求失败显示可重试错误占位（`KnowledgePageListComponent.tsx:455-470,795`）。
- 实时更新：无。
- 未核实：`reviewers` 字段在 page 资源 FIELDS 中未列出（`KnowledgePageResource.java:93`），可能由通用字段支持或被忽略。

### 文章详情 /context-center/articles/:fqn（含 /:tab、/:tab/:subTab）
- 路由与入口：列表卡片/树节点/概览点击；同一页面组件，fqn 存在时头部换为 `ArticleDetailHeader`，正文为 `KnowledgePageDetailComponent`，右侧 `KnowledgePageDetailRightPanel`。
- 权限：`GET /permissions/page/name/{fqn}`（useEntityPermissions，`KnowledgePageDetailComponent.tsx:206-232`），`hasViewAccess` 为假显示无权限占位；`canEditDescription/DisplayName/CustomFields` 控制编辑器与标题可编辑；头部 `canEditAll` 控制域选择、`canEditOwners` 控制负责人；资源级 `Delete` 控制删除。
- 页面结构：头部（面包屑、保存状态“已保存/未保存”、域、负责人、编辑者、关注、投票、版本按钮、删除、右侧面板开关、标签页切换）；标签页：概览（块编辑器 + 附件）、活动流（ActivityFeedTab）、自定义属性；右侧面板：数据产品、评审人、标签、术语、关联数据资产、附件、记忆抽取状态与按钮、已抽取记忆卡。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 进入详情 | GET /v1/permissions/page/name/{fqn} | — | 实体权限 | 已登录 | KnowledgePageDetailComponent.tsx:206-232 |
| 有查看权限后 | GET /v1/contextCenter/pages/name/{fqn} | fields=基础字段+relatedArticles,editors,parent,extension,neverExtracted | 文章全文 | VIEW_BASIC（并按字段） | KnowledgePageDetailComponent.tsx:291-320；KnowledgePageResource.java:498-545 |
| 加载后若本地有未提交草稿且服务端版本未变 | PATCH /v1/contextCenter/pages/{id} | JSON Patch（description/displayName） | 同步离线草稿，随后清草稿并重读抽取状态 | EDIT_DESCRIPTION / EDIT_DISPLAY_NAME 等 | KnowledgePageDetailComponent.tsx:124-160,257-285 |
| 编辑器输入：本地草稿 | 无（本地 store，300ms 防抖） | — | 草稿存本地 | — | KnowledgePageDetailComponent.tsx:552-560 |
| 编辑器输入：自动保存（防抖 3s；新建 hash 下 10s） | PATCH /v1/contextCenter/pages/{id} | JSON Patch 替换 /description | 保存正文 | EDIT_DESCRIPTION | KnowledgePageDetailComponent.tsx:354-357,488-549；ui/src/constants/constants.ts:29-30 |
| 自动保存成功后 | GET /v1/contextCenter/pages/name/{fqn} | fields=neverExtracted | 刷新抽取状态（正文变化会重新排队抽取） | VIEW_BASIC | KnowledgePageDetailComponent.tsx:236-249,533 |
| 标题输入（防抖 3s/10s） | PATCH /v1/contextCenter/pages/{id} | 替换 /displayName | 保存标题；同步本地“最近浏览” | EDIT_DISPLAY_NAME | KnowledgePageDetailComponent.tsx:655-715 |
| 标签/术语/关联资产/负责人/域/评审人/数据产品/自定义属性更新 | PATCH /v1/contextCenter/pages/{id} | JSON Patch | 元数据编辑 | 对应 EDIT_* | KnowledgePageDetailComponent.tsx:590-650,775-790；ArticleDetailHeader.component.tsx:242-268 |
| 负责人/域选择器打开 | GET /v1/search/query（user/team、domain 索引） | — | 候选 | 搜索接口 | ArticleDetailHeader.component.tsx:366-430【推断：通用选择组件内部】 |
| 关注 | PUT/DELETE /v1/contextCenter/pages/{id}/followers[/userId] | — | 关注/取消 | 本人或 admin + VIEW_BASIC | KnowledgePageDetailComponent.tsx:396-445 |
| 投票 | PUT /v1/contextCenter/pages/{id}/vote | updatedVoteType | 点赞/踩 | VIEW_BASIC | KnowledgePageDetailComponent.tsx:323-372 |
| 头部删除确认 | DELETE /v1/contextCenter/pages/{id} | recursive=true, hardDelete=true | 递归硬删后回列表 | DELETE | ArticleDetailHeader.component.tsx:190-210 |
| 加载后 | GET /v1/conversations、GET /v1/activity/entity/page/name/{fqn}、GET /v1/tasks/count | entityLink+limit=1；days=30,limit=0；aboutEntity=fqn | 活动流标签计数 | 各自接口 | KnowledgePageDetailComponent.tsx:800-815；ui/src/utils/FeedUtilsPure.ts:420-460 |
| 切到活动流标签 | Feed/Task 相关接口（ActivityFeedTab） | — | 活动流 | — | KnowledgePageDetailComponent.tsx:883-900【未核实：明细由通用组件决定】 |
| 切到自定义属性标签 | GET /v1/metadata/types/name/page?fields=customProperties | — | 自定义属性定义 | — | KnowledgePageDetailComponent.tsx:905-920【推断：CustomPropertyTable 通用实现】 |
| 右侧附件卡加载 | GET /v1/attachments/fqn/{fqn}/Inline | — | 正文内联附件列表 | 【未核实】 | ui/src/components/KnowledgeCenter/AttachmentWidget/AttachmentWidget.tsx:47 |
| 附件下载 | GET /v1/attachments/{id}/download | direct=false, responseType=blob | 下载 | 【未核实】 | AttachmentWidget.tsx:86；assetAPI.ts:339-345 |
| 编辑器插图/附件上传 | POST /v1/attachments/upload | multipart: file, entityLink, assetType | 块编辑器上传 | 【未核实】 | assetAPI.ts:226-240；ui/src/components/BlockEditor/Extensions/image/ImageClassBase.ts |
| 关联数据资产保存 | PATCH /v1/contextCenter/pages/{id} | relatedEntities | 资产关联（详情页走 PATCH；`/usage` 接口只在实体页的 KnowledgePages 组件用） | EDIT_*；/usage 为 EDIT_ALL | KnowledgePageDetailRightPanel.tsx:70-90；KnowledgePageResource.java:762-821 |
| 右侧面板挂载（抽取按钮可见时） | GET /v1/contextCenter/memories/extractionAvailability | — | 抽取是否可用及原因（缓存约 1 分钟；409 后强制重读） | 任何已登录用户 | ui/src/hooks/discovery/context-center/useMemoryExtraction.ts:104-145；ContextMemoryResource.java:985-1004 |
| 点击“抽取/重试” | POST /v1/contextCenter/pages/{id}/extract | — | 排队抽取（返回 Queued），失败时按 403/404/409 给提示 | 文章 owner（含 owning team 成员）或 admin | KnowledgePageDetailRightPanel.tsx:160-171；KnowledgePageResource.java:823-867 |
| 抽取后 | GET /v1/contextCenter/pages/name/{fqn} | fields=neverExtracted | 重读状态 | VIEW_BASIC | 同上 |
| 已抽取记忆卡挂载 | GET /v1/contextCenter/memories | sourceEntityId=<页 id>, fields=owners,sourceEntity,derivedEntities, limit=50 | 该文章抽出的记忆（无 statuses → DB 列表 + filterListed 可见性） | VIEW_BASIC + 可见性；待审记忆仅 owner/admin/文档 owner 可见 | ui/src/components/ContextCenter/ExtractedMemoriesCard/ExtractedMemoriesCard.component.tsx:89-120；ContextMemoryResource.java:247-305 |
| 已抽取记忆卡（仅 admin 或文档 owner） | GET /v1/contextCenter/memories/extractedApproval | sourceId, sourceType=page | 审批预览（approvable、needsDecision） | admin 或文档 owner，否则 403 | ExtractedMemoriesCard.component.tsx:121-145；ContextMemoryResource.java:1006-1050,1095-1110 |
| 点击“批准已抽取记忆” | PUT /v1/contextCenter/memories/extractedApproval | body: source{id,type}, approvable[] | 批量批准；冲突的留待决定 | 同上 | ExtractedMemoriesCard.component.tsx:151-180；ContextMemoryResource.java:1052-1093 |
| 记忆卡点开某条 | 打开记忆弹窗（见记忆节） | — | 查看/编辑 | — | ExtractedMemoriesCard.component.tsx:265-275 |

- 状态：权限/内容加载骨架；无权限占位；文章不存在 NoData 占位；保存状态标识；抽取不可用时按钮禁用并 tooltip 说明原因。
- 实时更新：无（抽取进度不轮询，需手动刷新或再次编辑触发重读）。
- 未核实：`editors` 字段的服务端来源；ActivityFeedTab 的具体调用集合。

### 文章版本与对比 /context-center/articles/:fqn/versions/:version
- 路由与入口：详情头部版本按钮；`ui/src/pages/KnowledgePageVersionPage/KnowledgePageVersionPage.tsx` + 头部 `ArticleVersionHeader`；正文 `KnowledgePageVersion`。
- 权限：未单独取权限【推断：依赖接口 403】。
- 页面结构：版本时间线（右侧）、选中版本的标题/正文；正文差异由前端根据该版本 `changeDescription` 计算富文本 diff（`KnowledgePageVersion.tsx:68-81`），无服务端 diff 接口；点击时间线切换版本、可返回当前版。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 加载 | GET /v1/contextCenter/pages/name/{fqn} | （无 fields） | 取 id | VIEW_BASIC | KnowledgePageVersionPage.tsx:95-100 |
| 取到 id 后 | GET /v1/contextCenter/pages/{id}/versions | — | 版本列表 | VIEW_BASIC（EntityResource 默认） | KnowledgePageVersionPage.tsx:112-118；KnowledgePageResource.java:547-569 |
| 取到 id / 切换版本 | GET /v1/contextCenter/pages/{id}/versions/{version} | — | 该版本实体（含 changeDescription） | VIEW_BASIC | KnowledgePageVersionPage.tsx:74-80；KnowledgePageResource.java:571-600 |

- 状态：加载 Loader；失败 toast。无“恢复到此版本”功能。
- 实时更新：无。

### 文件（Documents）/context-center/documents
- 路由与入口：二级面板“文件”；`ui/src/pages/ContextCenterPage/ContextCenterDocumentsPage/ContextCenterDocumentsPage.tsx`；视图组件 `DocumentsView`、`DocumentFolderView`、`DocumentPreviewPanel`、`FilePreviewModal`。URL 参数：`?folder=<id>` 选中文件夹，`?document=<id>` 打开右侧预览面板。
- 权限：加载时 `GET /permissions/page`（注意是文章资源，不是 contextFile；`:522-534`）；`Create` → 新建文件夹/上传；`Delete` → 删除；`EditAll` → 移动、可见性（`:359-380`）。抽取按钮只对文件 owner（含团队成员）或 admin 显示（`useMemoryExtraction`）。可见性改为 Private/Shared 时后端要求 owner 或 admin。
- 页面结构：头部（搜索、上传、新建文件夹）；左侧文件夹列表（“全部文件”+各文件夹及计数，可加载更多、删除文件夹）；主区文件表格（名称、类型、大小、负责人、更新时间、处理状态徽标、行操作菜单：预览、下载、可见性 Private/Entity/Shared(选人)、移动到文件夹、抽取/重试、删除），多选批量：删除、下载 zip、移动；文件夹视图可逐个展开显示前 10 个文件并分页；右侧预览面板（元数据、复制、抽取状态与按钮、已抽取记忆卡）；文件内容预览模态（Blob 渲染，>25 MiB 不预览、提示下载）。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 页面加载 | GET /v1/permissions/page | — | 资源级权限 | 已登录 | Documents:522-534 |
| 页面加载 | GET /v1/contextCenter/drive/folders | fields=childrenCount, limit=25 | 文件夹（childrenCount 按调用者可见文件重算） | VIEW_BASIC（folder） | Documents:303-318；FolderResource.java:99-130 |
| 文件夹加载后 | GET /v1/contextCenter/drive/files | limit=0 | “全部文件”总数 | VIEW + 可见性 total | Documents:294-301 |
| 文件夹列表加载更多 | GET /v1/contextCenter/drive/folders | after, fields=childrenCount, limit=25 | 分页 | VIEW_BASIC | Documents:320-340 |
| 加载/切换文件夹/滚动加载更多（无搜索） | GET /v1/contextCenter/drive/files | after, limit=pageSize（默认 15，本地偏好）, folderId, fields=owners,folder,memoryCount,neverExtracted, orderBy=DESC | 文件列表（游标分页） | VIEW（按 fields）+ domain 过滤 + 可见性；total 可能经扫描重算 | Documents:415-516；ContextFileResource.java:170-305 |
| 输入搜索（300ms 防抖） | GET /v1/search/query | index=contextFile, q=搜索词, sort_field=updatedAt, sort_order=desc, query_filter={bool.filter.term: folder.id}（选中文件夹时） | 搜索文件（无分页加载更多） | 搜索接口 | Documents:401-462 |
| URL 带 ?document 且当前列表中没有该文件 | GET /v1/contextCenter/drive/files/{id} | fields=owners,folder,memoryCount,neverExtracted | 打开预览面板 | VIEW + 可见性 | Documents:536-590；ContextFileResource.java:306-321 |
| 文件夹视图展开某文件夹 | GET /v1/contextCenter/drive/files | folderId, limit=10 | 文件夹内文件 | 同上 | DocumentFolderView.component.tsx:395-430 |
| 文件夹内加载更多 | GET /v1/contextCenter/drive/files | folderId, limit=10, after | 分页 | 同上 | DocumentFolderView.component.tsx:432-470 |
| 删除/移动后刷新受影响文件夹 | GET /v1/contextCenter/drive/files | folderId, limit=10 | 刷新 | 同上 | DocumentFolderView.component.tsx:515-530 |
| 新建文件夹 | POST /v1/contextCenter/drive/folders | name, displayName | 新建 | CREATE（folder） | DocumentFolderView.component.tsx:560,696；CreateFolderModal.component.tsx:59 |
| 删除文件夹确认 | DELETE /v1/contextCenter/drive/folders/{id} | hardDelete=false | 软删文件夹（后端 recursive=true，连带子文件夹与文件） | DELETE（folder） | DocumentFolderView.component.tsx:565-580；FolderResource.java:262-284 |
| 上传弹窗“添加”（并发 3）/单个重试 | POST /v1/contextCenter/drive/files/upload | multipart: file, folder=<folderFqn>（在文件夹内上传时）, domain=<domainFqn>（可选）；前端超 5 MiB 直接标错不发送 | 上传；上传者自动成为 owner；随后后台文本抽取 | CREATE（contextFile）；对象存储未配置 503；超服务端配置上限返回错误消息（默认 5 MiB，可由 objectStorage.maxFileSize 配置）；同名 409【推断：prepareInternal 名称校验】 | ui/src/components/ContextCenter/UploadDocumentModal/UploadDocumentModal.component.tsx:43,96-200,228；assetAPI.ts:205-224；ContextFileResource.java:119-130,388-537 |
| 行菜单“预览” | GET /v1/contextCenter/drive/files/{id}/download | redirect=false, responseType=blob, 可中止 | 读取字节在模态中渲染 | VIEW + 可见性（服务端支持签名 URL 重定向，此处关闭） | ui/src/hooks/useFilePreviewContent.ts:20-80；ContextFileResource.java:538-607 |
| 行菜单“下载” | GET /v1/contextCenter/drive/files/{id}/download | redirect=false, blob | 浏览器下载 | 同上 | ui/src/utils/ContextCenterPureUtils.ts:173-180 |
| 行菜单“可见性” | PATCH /v1/contextCenter/drive/files/{id} | JSON Patch 改 /shareConfig：{visibility: Private\|Entity} 或 {visibility: Shared, sharedWith:[{principal, role: Viewer}]} | 设置共享 | 可见 + patch 推导的 EDIT 操作；改为受限（Private/Shared）须 owner 或 admin | DocumentsView.component.tsx:223-262；ContextFileResource.java:360-376；ContextFileVisibility.java:100-125 |
| 可见性选“Shared”后选人 | GET /v1/search/query（user 索引） | — | 用户候选（UserSelectableList） | 搜索接口 | DocumentsView.component.tsx:300-316【推断：通用组件】 |
| 行菜单“移动到文件夹” | PUT /v1/contextCenter/drive/files/{id}/move | body: {folder:{id,type:folder}}；选当前所在文件夹则 body={} 表示移回根 | 移动 | EDIT_ALL（contextFile） | DocumentsView.component.tsx:268-295；ContextFileResource.java:819-852 |
| 行菜单/预览面板“抽取/重试” | POST /v1/contextCenter/drive/files/{id}/extract | — | 排队抽取（缺文本则先文本抽取） | 文件 owner（含团队）或 admin | DocumentsView.component.tsx:215-221；DocumentPreviewPanel.component.tsx:133；ContextFileResource.java:854-890 |
| 抽取后 | GET /v1/contextCenter/drive/files/{id} | fields 同上 | 重读状态 | VIEW + 可见性 | DocumentsView.component.tsx:218 |
| 抽取按钮可见时 | GET /v1/contextCenter/memories/extractionAvailability | — | 可用性 | 已登录 | useMemoryExtraction.ts:119-124 |
| 行删除确认 | DELETE /v1/contextCenter/drive/files/{id} | hardDelete=false | 软删（进归档） | 可见 + DELETE | Documents:611-652；ContextFileResource.java:781-804 |
| 批量删除 | POST /v1/contextCenter/drive/files/bulk/delete | body: ids[], hardDelete=false | 批量软删，返回逐条成功/失败 | 逐条同单删；受 bulk 大小上限 | Documents:745-806；ContextFileResource.java:609-635 |
| 批量下载 | POST /v1/contextCenter/drive/files/bulk/download | body: ids[], responseType=blob | zip（默认名 context-center-documents.zip） | 逐个可见校验 | Documents:808-816；ContextFileResource.java:676-780 |
| 批量移动 | PUT /v1/contextCenter/drive/files/bulk/move | body: ids[], folder{id,type} | 批量移动 | 逐条 EDIT_ALL | Documents:818-884；ContextFileResource.java:637-674 |
| 预览面板“已抽取记忆卡” | GET /v1/contextCenter/memories?sourceEntityId=… ；GET/PUT …/memories/extractedApproval（sourceType=contextFile） | 同文章节 | 文件抽出的记忆与审批 | 同文章节 | DocumentPreviewPanel.component.tsx:171-176 |

- 状态：列表 loading/加载更多；空文件夹、无文件、搜索无结果空态；预览：加载中、过大（>25 MiB，元数据或实际 Blob 判断）提示下载、不支持格式提示下载；错误统一 toast；对象存储未配置时上传 503 消息透出。
- 实时更新：无；处理状态（Uploaded/Processing…）不轮询，需刷新。
- 未核实：同名上传的确切状态码；`DocumentStatusBadge` 的全部状态枚举（见 spec `entity/data/contextFile.json` 的 processingStatus）。

### 记忆 /context-center/memories
- 路由与入口：二级面板“记忆”；`ui/src/pages/ContextCenterPage/ContextCenterMemoriesPage/ContextCenterMemoriesPage.tsx`；列表 `MemoriesView`；弹窗 `CreateMemoryModal`；冲突评审 `MemoryConflictReviews`/`MemoryConflictCompare`。`?memory=<name>` 直接打开查看弹窗。
- 权限：加载时 `GET /permissions/contextMemory`（`:580-590`）：`Create` → 新建、`Delete` → 删除、`EditAll` → 编辑；弹窗内删除再要求“是 owner 或 admin”（`:416-429`）；编辑要求 (owner 或 admin) 且 EditAll（`CreateMemoryModal.component.tsx:1008-1026`）；批准/拒绝按钮仅 admin 且处于待决定状态且无 disputes（`CreateMemoryModal.utils.ts:101-111`）；“批量批准待处理”按钮仅 admin（`ApprovePendingMemoriesButton.tsx`）；冲突评审 admin 看全部、非 admin 看分配给自己的。后端：创建允许任何有 CREATE 的用户，但非 admin 只能以自己为 owner、只能引用自己可见的实体；审批（改为 Approved）在需要评审时只有 admin/bot/冲突评审可做。
- 页面结构：3 张计数卡兼过滤（全部、我创建的、需评审）；工具条：搜索（300ms 防抖，评审模式下不可用）、状态多选（默认 Approved+Unprocessed+Draft）、资产过滤（DataAssetSelectList，dataAsset 索引）、作者过滤（用户搜索）、排序（最近更新 → updatedAt desc；最常用 → appliedCount desc；更新人 → updatedBy asc）；“批量批准待处理”按钮；列表行（标题、类型、可见性、状态徽标与原因、引用次数、负责人、更新时间；行内编辑/删除；置顶按钮未渲染）；数字分页，每页条数取本地偏好 globalPageSize。新建弹窗字段：标题、类型（Faq/Note/Preference/Runbook/UseCase）、记忆正文（同时写 question 与 answer）、关联主资产 primaryEntity、相关实体 relatedEntities、标签、可见性（Public/Shared/Entity/Private，默认 Private；Shared 无选人控件）。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 页面加载 | GET /v1/permissions/contextMemory | — | 资源级权限 | 已登录 | Memories:580-590 |
| 加载/翻页/过滤/排序/搜索变化 | GET /v1/contextCenter/memories | limit=每页条数, offset=(页-1)*每页, fields=owners,tags,domains,primaryEntity,relatedEntities,derivedEntities,sourceEntity, q, assets=<资产 id>, author=<用户 id/名>, pinned（仅 pinned 过滤）, sortBy, sortOrder, statuses=逗号分隔 | 列表（必走搜索索引；可见性在查询时过滤） | VIEW_BASIC（contextMemory）+ shareConfig/锚点/待审可见性 | Memories:444-500；ContextMemoryResource.java:169-260,449-500；ContextMemoryVisibility.java:52-65,144-175,313-345 |
| 加载/状态变化/增删改后 | GET /v1/contextCenter/memories ×2 | limit=0, offset=0, statuses=…；第二次再加 author=当前用户 | “全部”“我创建的”计数（置顶计数被注释为 0） | 同上 | Memories:497-540 |
| 加载（react-query） | GET /v1/tasks（admin）或 GET /v1/tasks/assigned（非 admin） | type=MemoryConflictReview, status=Open, limit=1 | “需评审”计数 | 列表按关于实体可见性过滤；assigned 只返回指派给自己的 | ui/src/hooks/discovery/context-center/useMemoryConflictReviews.ts:47-57；svc/resources/tasks/TaskResource.java:224-398,637-712 |
| 切到“需评审” | GET /v1/tasks 或 /v1/tasks/assigned | type=MemoryConflictReview, status=Open, fields=about,createdBy,payload, limit=20, after（无限加载） | 评审列表 | 同上 | useMemoryConflictReviews.ts:58-70 |
| 评审卡渲染 | GET /v1/contextCenter/memories/{id} | fields=MEMORY_FIELDS | 被评审记忆详情（react-query） | VIEW_BASIC + enforceVisibility | MemoryConflictReviews.tsx:50-60；ContextMemoryResource.java:645-682 |
| 打开对比 | GET /v1/contextCenter/memories/{id}（各争议记忆） | fields=MEMORY_FIELDS | 并排对比 | 同上 | MemoryConflictCompare.tsx:445-455 |
| 对比中选“保留评审中的/保留已批准的” | POST /v1/tasks/{id}/resolve | transitionId=approve\|reject, resolutionType, payload={compared} | 结束冲突评审（批准新记忆并取代旧的，或拒绝） | 任务解决权限（assignee/admin 等，由 checkPermissionsForResolveTask 判定） | MemoryConflictCompare.tsx:494-515；TaskResource.java:1582-1610 |
| 作者过滤打开/输入（300ms 防抖） | GET /v1/search/query | index=user, q=文本, size=25 | 作者候选 | 搜索接口 | Memories:541-578；ui/src/rest/miscAPI.ts:153-167 |
| 资产过滤输入 | GET /v1/search/query | index=dataAsset | 资产候选 | 搜索接口 | Memories:1060-1090；ui/src/components/DataAssets/DataAssetSelectList/DataAssetSelectList.tsx:28-60 |
| URL 带 ?memory=<name> | GET /v1/contextCenter/memories/name/{fqn} | fields=MEMORY_FIELDS（名称经 quoteName+encode） | 打开查看弹窗 | VIEW_BASIC + enforceVisibility | Memories:805-830；ContextMemoryResource.java:684-720 |
| 行点击编辑/查看 | GET /v1/contextCenter/memories/{id} | fields=MEMORY_FIELDS | 取完整记忆 | 同上 | Memories:745-776 |
| 状态非 Approved 且有原因（引用已删 Query） | GET /v1/contextCenter/memories/{id}/versions | — | 从历史中找被删 Query 的名字以显示原因 | VIEW_BASIC + 可见性 | ui/src/hooks/discovery/context-center/useMemoryStatusReason.ts:71-95；ContextMemoryResource.java:722-745 |
| 新建弹窗：关联资产 | GET /v1/search/query | index=dataAsset | 选择 primaryEntity/relatedEntities | 搜索接口 | CreateMemoryModal.component.tsx:403-420 |
| 新建弹窗：标签 | 标签搜索（TagSelector） | — | 选标签 | — | CreateMemoryModal.component.tsx:677【推断】 |
| 新建提交 | POST /v1/contextCenter/memories | name=由标题/正文生成的 slug（≤64）, question, answer, title?, memoryType?, tags?, primaryEntity?, relatedEntities?, shareConfig={visibility} | 新建 | CREATE（contextMemory）+ 写入约束（owner 只能是自己、引用须可见） | CreateMemoryModal.utils.ts:210-245；ContextMemoryResource.java:797-818；ContextMemoryWriteAccess（svc/resources/context） |
| 编辑提交 | PATCH /v1/contextCenter/memories/{id} | JSON Patch（title、answer、question、memoryType、tags、primaryEntity、relatedEntities，必要时 shareConfig.visibility） | 更新 | enforceCurrentVisibility + patch 推导 EDIT 操作；非 admin 不能改 owners | CreateMemoryModal.utils.ts:150-206；ContextMemoryResource.java:865-894 |
| 弹窗内批准/拒绝（admin） | PATCH /v1/contextCenter/memories/{id} | [{test /updatedAt}, {replace /entityStatus=Approved\|Rejected…}] | 状态流转（乐观锁）；失败后 GET /memories/{id} 判断是否被他人改过 | 同 PATCH；需评审时只有 admin/bot/评审可批准 | CreateMemoryModal.component.tsx:1159-1196；ui/src/utils/ContextCenterPureUtils.ts:200-207；CreateMemoryModal.utils.ts:325-339；svc/jdbi3/ContextMemoryRepository.java:650-665 |
| “批量批准待处理”（admin） | PATCH /v1/contextCenter/memories/{id} × N（并发、逐条） | 同上 Approved | 批准当前页 Unprocessed 记忆 | 同上 | ApprovePendingMemoriesButton.tsx:52-78 |
| 列表行删除确认 | DELETE /v1/contextCenter/memories/{id} | hardDelete=true | 硬删 | DELETE（contextMemory） | Memories:712-734；ContextMemoryResource.java:1145-1171 |
| 弹窗内删除 | DELETE /v1/contextCenter/memories/{id} | hardDelete=false（默认值） | 软删（与列表行硬删不一致） | DELETE | CreateMemoryModal.component.tsx:1133-1157 |
| 置顶/取消置顶（回调存在但行未渲染按钮） | PUT / DELETE /v1/contextCenter/memories/{id}/pin | — | 置顶 | EDIT_ALL + enforceCurrentVisibility | Memories:692-710；ContextMemoryResource.java:896-943,1125-1143 |

- 状态：列表 loading/搜索中；空态区分“无数据”（含新建入口，仅 Create 权限）与“过滤后为空”（提供“全部状态”按钮）；评审列表加载/错误重试/加载更多；弹窗内错误内联显示；状态冲突（updatedAt 变化）专门提示。
- 实时更新：无。
- 未核实：`MemoryFilterTab` 中是否还有可达的 “pinned” 入口（计数卡只有 3 个）；Draft 状态的进入条件仅在注释中描述。

### 归档 /context-center/archive
- 路由与入口：二级面板“归档”；`ui/src/pages/ContextCenterPage/ContextCenterArchivePage/ContextCenterArchivePage.tsx`，列表 `ArchiveView`。只包含软删的文件，不含文章、记忆、文件夹。
- 权限：`GET /permissions/page`（文章资源；`:93-102`）；恢复按钮看 `EditAll`，永久删除看 `Delete`（`:301-302`）。
- 页面结构：过滤（全部 / 我归档的）；列表行（名称、归档人 updatedBy、时间、恢复、永久删除）；滚动加载更多（游标）。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 页面加载 | GET /v1/permissions/page | — | 权限 | 已登录 | Archive:93-102 |
| 加载/过滤切换/滚动 | GET /v1/contextCenter/drive/files | include=deleted, orderBy=DESC, after, limit=pageSize, updatedBy=<当前用户名>（“我归档的”） | 已删除文件 | VIEW + 可见性 | Archive:104-168；assetAPI.ts:278-290；ContextFileResource.java:170-230 |
| 恢复 | PUT /v1/contextCenter/drive/files/restore | body: {id} | 恢复后重拉列表 | EDIT_ALL（contextFile） | Archive:182-201；ContextFileResource.java:806-817；EntityResource.java:1584-1595 |
| 永久删除确认 | DELETE /v1/contextCenter/drive/files/{id} | hardDelete=true | 异步硬删（202） | 可见 + DELETE | Archive:211-250；ContextFileResource.java:781-804 |
| 永久删除后（后台，最多 5 次，间隔 1s） | GET /v1/contextCenter/drive/files/{id} | include=all, fields=… | 轮询直到 404 再失效归档计数缓存 | VIEW + 可见性 | Archive:228-245；ui/src/utils/ContextCenterQueryKeys.ts:70-90 |

- 状态：加载、无归档空占位、错误 toast。
- 实时更新：无 WebSocket；仅上述有限轮询。
- 未核实：异步硬删完成是否另有 WebSocket 通知（UI 未订阅）。

### 按实体过滤的文章列表 /context-center/filter
- 路由与入口：AI 模式可达（`contextCenter.module.tsx:155-163`），但二级面板无入口；由实体详情页“相关文章”组件在文章数超过一页时的“查看全部”链接进入，带 `?entityId=&entityType=`（`ui/src/components/KnowledgeCenter/KnowledgePages/KnowledgePages.tsx:249-257`）。页面 `ui/src/pages/KnowledgeCenterFilterPage/KnowledgeCenterFilterPage.tsx`。
- 权限：`GET /permissions/page`，`hasViewAccess` 为假显示无权限占位（`:67-75,107-114`）。
- 页面结构：卡片列表，无限滚动（每页 15）。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 加载 | GET /v1/permissions/page | — | 权限 | 已登录 | FilterPage:67-75 |
| 有查看权限后/滚动到底 | GET /v1/contextCenter/pages | fields=默认字段集, after, limit=15, entityId, entityType | 关联到该实体的文章（游标分页，DB 列表） | VIEW_BASIC（page） | FilterPage:80-100,149-175；KnowledgePageResource.java:225-250 |

- 状态：加载、空、无权限、错误 toast。
- 实时更新：无。

---

## 附：后端授权速查（本组涉及）
- `page`（文章/快捷链接）：列表/层级 VIEW_BASIC；读 VIEW_BASIC+字段；创建 CREATE；PATCH 按 patch 推导 EDIT_*；删除 DELETE；关注=本人或 admin + VIEW_BASIC；投票 VIEW_BASIC；`/usage` EDIT_ALL；`/extract` owner/owning team/admin；`/restore` EDIT_ALL（UI 未用）。
- `contextFile`：列表/读/下载 VIEW + `ContextFileVisibility`（无 shareConfig 视为可见）；上传 CREATE（上传者成 owner）；PATCH 可见 + EDIT_*，改为 Private/Shared 需 owner/admin；move/bulk move EDIT_ALL；delete DELETE + 可见（hard=异步）；restore EDIT_ALL；extract owner/admin；bulk 受 Limits.enforceBulkSizeLimit。
- `folder`：列表 VIEW_BASIC（文件计数按可见性重算）；创建 CREATE；删除 DELETE（recursive=true）。
- `contextMemory`：所有读 VIEW_BASIC + `ContextMemoryVisibility`（admin、owner、Public/Entity 看锚点可读、Shared 看 sharedWith；待审记忆只列给 owner/admin/来源文档 owner）；创建 CREATE + 写入约束；PATCH 可见 + EDIT_*，批准受评审规则；pin/unpin EDIT_ALL；delete DELETE；extractionAvailability 任意登录用户；extractedApproval 读/写 admin 或文档 owner；derivations VIEW_BASIC（memory 与目标实体类型）；outcomes admin/bot。
- `persona` AI Context：GET aiContext VIEW_BASIC；其余（PUT、规则 CRUD、preview、document、refresh、status、PATCH persona）全部 authorizeAdmin。

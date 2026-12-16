# A. AI 模式外壳（AppShell / 侧栏 / 设置与个人空间模态框）接口调研

> 源码：OpenMetadata 2.1.1-release（69b4f421）。`ui/src` = openmetadata-ui/src/main/resources/ui/src，`svc` = openmetadata-service/src/main/java/org/openmetadata/service。
> 未标注 = 源码核实；【推断】= 依据调用链推得、未逐行核对；【未核实】= 未查到依据。本文只写路径、行号与行为，不复制 UI 代码。

## 本组结论摘要

1. **启动是一条串行依赖链**：`/system/config/customUiThemePreference` + `/system/config/rdf`（免鉴权，与登录无关）→ `/system/config/auth` + `/system/config/authorizer` → `GET /users/loggedInUser?fields=profile,teams,roles,personas,defaultPersona,defaultDomain,domains` → 并行 `GET /users/{id}/preferences` + `GET /system/settings/appConfiguration` → （没有会话或跨标签提示时）`GET /docStore/name/persona.<fqn>` 决定是否进入 AI 模式 → 外壳挂载后 `GET /permissions?limit=100` → `GET /apps/installed`。**`/apps/installed` 返回前，AI 外壳内容区一直是加载态**（AppModeRoutes.tsx:207-211、251-253）。
2. **同一份 persona 文档 `persona.<fqn>` 在启动时最多请求 3 次**：AuthProvider 推断模式时直接调用、PersonaLandingRedirect 走 react-query（只在打开 `/` 时）、侧栏 useCustomizedMainNav 直接调用且不走缓存。文档里的 `data.askCollateSidebar` 是侧栏定制，`data.personaPreferences[]` 存每个 persona 的 appMode 和默认落地页。复刻时应合并成一次读取。
3. **每个请求都由 axios 拦截器改写**：所有请求都带 `X-OpenMetadata-Persona: <selectedPersona.id>`，后端据此构造 SubjectContext（JwtFilter.java:424、DefaultAuthorizer.java:299-301）。选了“当前领域”时，**每个 GET 都追加 `domain=<fqn>`**，`/search/query` 则改写 `query_filter`（hoc/withDomainFilter.tsx:256-290）。织境 BFF 必须复现这两条规则。
4. **外壳本身几乎没有常驻请求**：侧栏只有 Inbox 徽标（`GET /tasks/visible?statusGroup=open&limit=1` + `GET /conversations?filterType=MENTIONS&limit=1&startTs=…`，30 秒内不重复请求，无轮询），以及进入上下文中心时的 4 个计数和若干快捷链接查询。**OSS 版没有任何外壳级 WebSocket 订阅**（任务/提及通知只挂在经典 NavBar 里），也没有系统公告横幅和全局搜索框。
5. **KeepAliveRoutes 会让访问过的静态路由一直挂载**：切回这些路由不重新挂载、不重拉数据，只增加 activation 计数；页面通过 useRouteActivation 自己决定是否刷新。窗口重新获得焦点时的刷新信号有 15 分钟节流。负责标记 `dirty` 的 `markRouteDirty` 在 OSS 版里**没有调用方**，因此 LiveRefreshBoundary 只会因 maxAge 触发。
6. **设置统一放在 URL hash 驱动的模态框里**（`#<tab>/<subPath>?…`）。AI 模式下的 `/settings/*`、`/marketplace/*`、`/bots/*` 会落到 AINotFoundPage。模态框分区按 `currentUser.isAdmin` 或 `/permissions` 结果在前端显隐，后端系统设置写操作一律 `authorizeAdmin`。persona 侧栏编辑器保存时：已有文档用 `PATCH /docStore/{id}`（JSON Patch），否则 `POST /docStore`，再通过窗口事件让侧栏重新读取文档。

---

## 0. 启动阶段（登录后进入 AI 模式）

### 0.1 启动请求顺序与依赖

| 顺序 | 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|---|
| 1a | AppRoot 挂载，与登录无关 | GET `/api/v1/system/config/customUiThemePreference` | — | 品牌主题、Logo、favicon | 无（JwtFilter 白名单） | ui/src/AppRoot.tsx:51-73；svc/resources/system/ConfigResource.java:124-125；svc/security/JwtFilter.java:191-200 |
| 1b | 同上，与 1a 并行 | GET `/api/v1/system/config/rdf` | — | 读取 `rdfEnabled` 开关（存入 store） | 无（白名单） | AppRoot.tsx:54-55；ConfigResource.java:61-62 |
| 2 | AuthProvider 挂载 | GET `/api/v1/system/config/auth` + GET `/api/v1/system/config/authorizer`（并行） | — | 认证方式（OIDC/Basic…）、principalDomain 等 | 无（白名单） | ui/src/components/Auth/AuthProviders/AuthProvider.tsx:1073-1078、1224；rest/miscAPI.ts:110-124；ConfigResource.java:78-79、143-144 |
| 3 | 已有会话恢复（resumeSignedInSession）或登录成功回调 | GET `/api/v1/users/loggedInUser` | `fields=profile,teams,roles,personas,defaultPersona,defaultDomain,domains`（Basic 认证登录时额外加 `isEmailVerified`） | 当前用户；同时确定 `selectedPersona`（会话中保存的 persona 优先，否则用 `defaultPersona`）和领域范围 | 已认证即可；从 token 的 principal 取用户 | AuthProvider.tsx:149-157、708-723、843-863、989-1017；rest/userAPI.ts:92-93；hooks/useApplicationStore.ts:270-275；svc/resources/teams/UserResource.java:613-650 |
| 3' | 仅在登录成功回调中、非服务端驱动的登录，且 IdP 声明带来新头像或用户原本没有显示名 | PATCH `/api/v1/users/{id}`【推断：checkIfUpdateRequired 内部】 | JSON Patch：displayName / profile.images | 用 IdP 声明补齐资料 | 本人可改 | utils/UserDataUtils.ts:107-140；UserResource.java:1280-1340 |
| 4a | 拿到 user 之后（hydrateAndResolveAppMode） | GET `/api/v1/users/{id}/preferences` | — | 服务端偏好列表 `[{type:'appMode',config:{value}}]`，以服务端为准写入本地存储 | `authorizeSelfOrAdmin` | AuthProvider.tsx:249-254；userAPI.ts:105-108；UserResource.java:1593-1616 |
| 4b | 与 4a 并行 | GET `/api/v1/system/settings/appConfiguration` | — | `defaultAppMode`（ai/classic/null）、`defaultColumnOrder`、`defaultTimeFormat` | 所有用户可读（USER_READABLE_SETTINGS），PATCH 仅管理员 | AuthProvider.tsx:250-264；rest/settingConfigAPI.ts:186-192；svc/resources/system/SystemResource.java:164-171、272-313；spec api/configuration/appConfiguration.json |
| 4c | 4a 发现本地有值而服务端没有（一次性迁移） | PUT `/api/v1/users/{id}/preferences/appMode` | body `{value:'ai'|'classic'}`，300ms 防抖 | 把旧版只存在本地的偏好迁移到服务端 | `authorizeSelfOrAdmin` | hooks/currentUserStore/useCurrentUserStore.ts:130-131、364-392、218-240；UserResource.java:1620-1660 |
| 5 | 4a/4b 完成后；若 sessionStorage 中已有非 boot 来源的模式，或跨标签提示是新鲜的，则**跳过** | GET `/api/v1/docStore/name/persona.<defaultPersona.fqn>` | — | 读取 `data.personaPreferences[]` 中当前 persona 的 `appMode`（classic/AI）。决策优先级：用户偏好 > persona > 租户默认 > 常量 | 调用者拥有该 persona 时跳过鉴权，否则按 Document 实体 VIEW_BASIC；非公开文档类型被拒；文档不存在返回 404（前端吞掉） | AuthProvider.tsx:195-225、266-283；hooks/useAppMode.ts:488-505、586-590；rest/DocStoreAPI.ts:37-43；svc/resources/docstore/DocStoreResource.java:227-264；svc/docstore/PersonaLayoutDocument.java:42-58 |
| 6 | AppRouter 判断模式为 'ai' 或 AI 会话仍有效 → 渲染 AuthenticatedApp + AppModeRoutes | （无请求）WebAnalyticsProvider、PermissionProvider、WebSocketProvider… 依次挂载 | — | — | — | components/AppRouter/AppRouter.tsx:108-121；AuthenticatedApp.tsx:56-86 |
| 7 | PermissionProvider：`currentUser.teams/roles` 变化时 | GET `/api/v1/permissions` | `limit=100` | 当前用户对全部资源类型的权限（UIPermission），之后再跳转到登录前保存的深链 | 不调用 authorize，返回调用者本人的权限；传 `user` 参数可查他人 | context/PermissionProvider/PermissionProvider.tsx:103-123、188-202；rest/permissionAPI.ts:22-29；svc/resources/permissions/PermissionsResource.java:70-92 |
| 8 | WebSocketProvider：`currentUser.id` 就绪 | WS（socket.io）`/api/v1/push/feed` | query `token=<OIDC token>`、`userId=<id>`；transports=websocket；断线后自行用新 token 重连（指数退避） | 建立推送连接；**外壳本身不订阅任何频道**（见 0.3） | 服务端按 UserId 和 token 校验 | context/WebSocketProvider/WebSocketProvider.tsx:47-138；constants/constants.ts:284；svc/socket/WebSocketManager.java:87-142 |
| 9 | AirflowStatusProvider：`currentUser.id` 就绪 | GET `/api/v1/services/ingestionPipelines/status` | — | 流水线客户端是否可用（供连接、摄取页面使用） | 已认证即可，不调用 authorize；非管理员拿到的信息较少【推断】 | context/AirflowStatusProvider/AirflowStatusProvider.tsx:49-71；rest/ingestionPipelineAPI.ts:142-148；svc/resources/services/ingestionpipelines/IngestionPipelineResource.java:999-1012 |
| 10 | ApplicationsProvider：`/permissions` 返回非空之后 | GET `/api/v1/apps/installed` | — | 已安装应用列表，决定插件模块和扩展点（侧栏头尾、横幅、浮层、兜底路由）。**AppModeRoutes 等它返回才渲染路由表** | Application 资源的 VIEW_BASIC | components/Settings/Applications/ApplicationsProvider/ApplicationsProvider.tsx:56-112；rest/applicationAPI.ts:73-79；AppModeRoutes.tsx:207-211、251-253；svc/resources/apps/AppResource.java:349-356 |
| 11 | PersonaLandingRedirect：首屏路径为 `/` 且 cookie 中没有保存的深链 | GET `/api/v1/docStore/name/persona.<selectedPersona.fqn>`（react-query，key `['docStore', fqn]`，staleTime 5 分钟，retry=false） | — | 从 personaPreferences 解析默认落地页，不是默认页就 `Navigate replace`；加载期间全屏 Loader | 同 5 | components/platform/persona/PersonaLandingRedirect/PersonaLandingRedirect.tsx:33-66；hooks/platform/usePersonaDocument.ts；rest/queries/docStoreQuery.ts |
| 12 | Sidebar 挂载，以及 selectedPersona 变化 | GET `/api/v1/docStore/name/persona.<selectedPersona.fqn>`（**直接调用，不走 react-query 缓存**） | — | 读取 `data.askCollateSidebar`（NavigationItem[]：顺序、隐藏、主栏/“更多”分组），前 10 项直接显示，其余进“更多” | 同 5；404 时静默使用默认顺序，其他错误弹 toast | ui/src/components/platform/ai-shell/Sidebar/useCustomizedMainNav.ts:52-127；appModeSidebar.constants.ts:20、27 |
| 13 | AIUserMenu 挂载且 store 中还没有 appVersion | GET `/api/v1/system/version` | — | 菜单里显示版本号（去掉 -SNAPSHOT） | 无（白名单） | components/discovery/personal-space/AIUserMenu/AIUserMenu.tsx:304-312；rest/miscAPI.ts:126-129；svc/resources/version/VersionResource.java:31 |
| 14 | InboxIconButton 挂载（侧栏用户卡片） | GET `/api/v1/tasks/visible` | `limit=1&statusGroup=open` | 未完成任务数（取 paging.total） | 列表 VIEW 加“当前用户可见”过滤 | components/discovery/personal-space/InboxIconButton/InboxIconButton.tsx:47；openTaskCount.ts；rest/tasksAPI.ts:195-202；svc/resources/tasks/TaskResource.java:732-789 |
| 15 | 同上；仅在 localStorage 中有 `inboxActivitySeenTs` 时 | GET `/api/v1/conversations` | `filterType=MENTIONS&userId=<id>&limit=1&startTs=<seenTs>` | 上次查看收件箱之后的新提及数 | ConversationRepository.authorizeList | hooks/useUnreadInboxActivity.ts；hooks/usePersonalSpaceStore.ts:49-81；rest/conversationsAPI.ts:48-55；svc/resources/feeds/ConversationResource.java:53、67-91 |
| 16 | 每次 pathname/search/hash 变化（路径不是 `/` 时）；需要 userId | POST `/api/v1/analytics/web/events/collect` | `eventType=PageView`，eventData 包含 fullUrl/url/userId/sessionId | 网页使用分析（外壳替代 AppContainer 负责页面埋点） | 只做数据清洗后写入，不调用 authorize【推断】 | ai-shell/AppShell.tsx:94-100；utils/WebAnalyticsUtils.ts:24-70；rest/WebAnalyticsAPI.ts；svc/resources/analytics/WebAnalyticEventResource.java:518-538 |

说明：
- 启动时**不**请求 `/system/settings/{其它}`、`/users/{id}/preferences` 以外的偏好，也不请求 `/feed` 或 `/announcements`。主题、语言、紧凑侧栏都是**只存在本地**的偏好（localStorage；theme-provider.tsx:110-120，sidebarPreference.utils.ts:28-41）。
- 实体规则 `GET /system/settings/entityRulesSettings/{entityType}` 由 RuleEnforcementProvider **按需**请求（某页面第一次需要某实体类型的规则时），启动时不请求（context/RuleEnforcementProvider/RuleEnforcementProvider.tsx:64-80；rest/ruleEnforcementAPI.ts:21-27）。
- CsvJobsTrayContainer 只有在收到 `CSV_JOBS_REFRESH_EVENT` 窗口事件后才懒加载托盘，托盘再请求 CSV 异步任务列表并订阅 socket 频道（components/common/EntityImport/CsvJobsTray/CsvJobsTrayContainer.component.tsx:30-50；CsvJobsTray.component.tsx:125-128、283-295）。

### 0.2 全局请求改写（复刻时 BFF 必须一致）

| 规则 | 行为 | 依据 |
|---|---|---|
| Authorization | 所有请求带 `Bearer <token>`；PATCH 强制 `Content-Type: application/json-patch+json` | AuthProvider.tsx:948-972 |
| 当前 persona 请求头 | 有 selectedPersona 时，所有请求带 `X-OpenMetadata-Persona: <personaId>`；后端据此构造带当前 persona 的 SubjectContext，影响授权判断 | ui/src/hoc/withActivePersonaHeader.ts；svc/security/JwtFilter.java:111、424；svc/security/DefaultAuthorizer.java:299-301 |
| 领域范围 | 选了当前领域（用户的 `defaultDomain`）时：普通 GET 追加 `domain=<fqn>`；`/search/query` 的 GET 改写 `query_filter`，POST 改写 body；针对单个资产的请求去掉领域过滤；可用专门的请求头跳过 | ui/src/hoc/withDomainFilter.tsx:241-290 |
| ETag | 有 etag 拦截器，登出时清空缓存【未展开】 | rest/etagInterceptor.ts:222；AuthProvider.tsx:81 |

### 0.3 WebSocket

- 连接：见 0.1 第 8 行。服务端频道定义见 svc/socket/WebSocketManager.java:36-54（activityFeed、taskChannel、mentionChannel、announcementChannel、csvExportChannel、csvImportChannel、backgroundJobStatus、deleteEntityChannel、bulkAssetsChannel……）。
- **AI 外壳层面不订阅任何频道。** 订阅 taskChannel、mentionChannel、csvExportChannel、backgroundJobStatus、deleteEntityChannel 的是经典 NavBar（components/NavBar/NavBar.tsx:412-438），AI 模式不渲染它。所以 AI 模式下 Inbox 徽标**不会实时刷新**，只在重新挂载、缓存过期或被其他页面 invalidate 时更新（TasksTab、TaskDetailPage、ContextCenterMemoriesPage、useBulkResolveTasks 会 invalidate 未完成任务数的 key）。
- 只有在打开 CSV 托盘、导入导出、批量资产等具体页面或组件时，才会在页面级订阅对应频道（不属于外壳）。
- RouteActivationContext 预留了 `markRouteDirty`，供“WebSocket 推送 → 标记路由为脏”使用，但 2.1.1 OSS 源码中**没有调用方**（全仓 grep 结果只有定义和注释）。

---

## 1. 区域：路由与外壳框架

### AppModeRoutes / AppShell
- 路由与入口：AppRouter 在 `appMode==='ai'` 或 AI 会话有效时渲染 `ui/src/components/platform/ai-shell/AppModeRoutes/AppModeRoutes.tsx`。路由表：`/404` 和 CLASSIC_ONLY_ROUTE_PATHS（`/settings/*`、`/marketplace/*`、`/bots/*`）→ AINotFoundPage（不带外壳）；其余 `/*` → AppShell 包 KeepAliveRoutes（模块路由）；兜底使用插件提供的 fallback，或 `applicationRoutesClass.getRouteElements()`（即 Classic 的 AuthenticatedAppRouter）（AppModeRoutes.tsx:242-266；AppModeRoutes.constants.ts:23-27）。
- 权限：外壳本身不做路由权限检查；各模块路由自行包裹（例如 PermissionedLiveRoute = AdminProtectedRoute + LiveRefreshBoundary，PermissionedLiveRoute.tsx:20-48）。
- 页面结构：左侧 Sidebar；右侧内容格（先渲染扩展点 `app-mode.layout.banners` 的横幅，再渲染路由内容）；外层浮层：扩展点 `app-mode.layout.overlays`、PersonalSpaceModal、PersonaFullscreenPortal（AppShell.tsx:102-134）。打开 persona 全屏编辑时外壳隐藏但不卸载（AppShell.tsx:87-92）。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 每次路由变化 | POST `/analytics/web/events/collect` | PageView | 页面埋点 | 见 0.1 第 16 行 | AppShell.tsx:94-100 |
| 首次挂载 | （依赖）GET `/apps/installed` | — | 返回前内容区显示 Loader | Application VIEW_BASIC | AppModeRoutes.tsx:201-211 |

- 状态：apps 加载中时侧栏照常显示、内容区显示 Loader；apps 接口出错也会把状态置为“已加载”（插件列表为空），不会一直卡在加载态（ApplicationsProvider.tsx:85-97）。
- 实时更新：无。
- 未核实：OSS 中横幅、浮层、侧栏头部、主栏底部、Rail 底部、最近会话这些扩展点**没有任何贡献者**（`contributeStaticExtensions` 的基础实现为空，ApplicationsClassBase.ts:319-321），因此 OSS 中它们都显示默认内容（SidebarBrand、UserProfileCard），没有横幅。Collate 商业版会注入其他组件（例如最近会话列表），具体内容未核实。

### AINotFoundPage
- 路由与入口：`/404` 以及上面的 Classic-only 路径；不带外壳（没有侧栏）。文件 ai-shell/AINotFoundPage/AINotFoundPage.tsx。
- 权限：无。
- 页面结构：插画、标题，以及“返回首页”（导航到 `/`）和“探索”（导航到 `/explore`）两个按钮（AINotFoundPage.tsx:189-199）。
- 接口调用：**无**（只用本地的服务 Logo 资源，getServiceLogo）。由于它在 AuthenticatedApp 内部，0.1 中的 Provider 级请求照常发生。
- 状态：静态页面。

### KeepAliveRoutes（对请求的影响）
- 文件：ai-shell/KeepAliveRoutes/KeepAliveRoutes.tsx。
- 可缓存的路由：模块路由中路径是静态字符串（不含 `*` 也不含 `:param`）、不是 `<Navigate>` 重定向、且不是 `/conversations` 的路由（KeepAliveRoutes.tsx:327、365-407）。动态详情页（如 `/table/:fqn`）和兜底 Classic 路由都**不缓存**，每次进入都重新挂载、重新取数。
- 行为：
  - 第一次访问时挂载并取数；离开后**不卸载**，只是隐藏（clip-path、`inert`、aria-hidden；外包 `RouteVisibilityProvider isVisible=false`，隐藏的页面不能改写页面标题等全局状态）（:530-578）。隐藏的页面**不会被框架暂停**：已发出的请求、定时器、react-query 订阅都继续运行，是否暂停由页面自己决定【推断：框架里没有暂停机制】。
  - 回到前台：不重新挂载、不自动重拉；activation epoch 加一（:472-484）。订阅了 `useRouteActivation` 的页面收到 `'activation'`，由页面决定重新请求还是依赖缓存。已知订阅者包括 ContextCenterLayout、ObservabilityLayout、useConnectionsData、AnnouncementsRail、CriticalAnnouncements、useIngestionPipelineStats。
  - 窗口重新获得焦点或标签页重新可见：focus epoch 加一，**15 分钟节流**（首次立即触发）（:363、492-528），只通知当前可见的页面（useRouteActivation.ts 中 `isActive` 判断）。
  - LiveRefreshBoundary：只在 `'dirty'` 或 `'maxAge'` 时通过改 key 让子树重新挂载（等于全部重拉），切回前台或焦点变化不会触发（LiveRefreshBoundary.tsx:27-38）。由于 OSS 中没有调用 `markRouteDirty`，实际只有设置了 maxAgeMs 的页面会触发。
  - react-query 全局配置：staleTime=0、refetchOnWindowFocus=false、gcTime 30 分钟、4xx 不重试（ui/src/queryClient.ts）。
- 复刻难点：保活机制意味着“导航不等于重新请求”；织境若不做保活，每次导航都会重新请求，行为不同但功能等价。

### PersonaLandingRedirect
- 见 0.1 第 11 行：只处理首次进入 `/`；之后在应用内访问 `/`（点 Logo、首页）不再重定向。

---

## 2. 区域：侧栏（Sidebar）

### 主导航（MainPanel / Rail / MoreNavPopover）
- 路由与入口：ai-shell/Sidebar/Sidebar.tsx、MainPanel.tsx、Rail.tsx、MoreNavPopover.tsx、NavItem.tsx、navConfig.ts。
- 模块与顺序（navOrder，只有带 icon 的模块进入主导航，navConfig.ts:90-91）：home(0)、explore(10)、connections(20)、observability(40)、govern(65)、marketplace(70)、context-center(80)、lineage(85)。entity(15) 和 personal-space(90) 没有 icon，不出现在主导航。另有插件模块，仅在 `/apps/installed` 包含对应应用时加入（sharedAppModules.ts:37-59）。
- 权限：**主导航项没有权限过滤**（模块上没有 requiredPermission 字段），只受 persona 定制的隐藏设置影响；不可隐藏的项由 `disablePersonaHide` 标记。
- 页面结构：头部（品牌 Logo，读 applicationConfig 中的自定义 Logo，不发请求）和折叠按钮；导航列表（前 10 项，其余进“更多”弹层）；最近会话扩展槽（OSS 为空）；底部用户卡片。折叠后显示 Rail（图标列）。进入有二级菜单的模块时，主栏自动收成 Rail；主栏和二级面板同一时间最多展开一个（Sidebar.tsx:66-131）。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| Sidebar 挂载、selectedPersona 变化、收到侧栏定制变更事件 | GET `/docStore/name/persona.<fqn>` | — | 读取 `data.askCollateSidebar` | 同 0.1 第 5 行 | useCustomizedMainNav.ts:52-127 |

- 状态：没有 persona、文档 404 或出错时使用默认顺序（前 10 项直接显示）；非 404 错误弹 toast。
- 折叠状态：主栏紧凑模式偏好存在 localStorage（`aiShell.sidebar.mainCollapsed`，只能在“偏好设置”页修改）；手动折叠只是临时状态（useSidebarState.ts；sidebarPreference.utils.ts）。**不写服务端。**
- 实时更新：无。

### 二级面板（SubPanel / SubRail）通用
- 由“当前活动模块”决定（useSyncActiveModule 根据 URL 同步，store 会保持上一个模块，所以没有模块归属的共享页面仍保留二级菜单）（Sidebar.tsx:51-64）。有二级菜单的模块：observability、govern、marketplace、context-center。
- 权限：二级菜单项可声明 `requiredPermission{resource, operation}`，用 `/permissions` 已加载的结果在前端过滤，**不发额外请求**（SubPanel.tsx:47-66；Sidebar.tsx:174-181）。
- 点击：有 `path` 时导航；有 `intent` 时广播 `emitIntent`，由已挂载的页面布局响应（useIntent.ts）。
- 二级菜单的展开/收起偏好只在本地。

### 上下文中心二级面板
- 菜单项：overview、ai-context、articles、documents、memories、archive（contextCenter.module.tsx:237-290）。
- 动态区块：快捷操作（上传文件 / 新建文章 / 新增快捷链接，均为 intent，**前端不做权限过滤**）、最近查看、书签、按 KnowledgeCenter 标签分组的快捷链接（ContextCenterSubNavSections.tsx）。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 活动二级菜单为 context-center 时（useQuery enabled；staleTime 0，所以每次重新进入都会请求） | GET `/contextCenter/pages` | `limit=0` | 文章计数徽标（paging.total） | 列表 VIEW（listInternal）【推断】 | Sidebar/useContextCenterBadges.ts:40-47；rest/knowledgeCenterAPI.ts:30、49-58；svc/resources/knowledge/KnowledgePageResource.java:83、122-261 |
| 同上 | GET `/contextCenter/drive/files` | `limit=0&fields=owners,folder,memoryCount,neverExtracted&orderBy=DESC` | 文档计数 | 列表 VIEW（listInternal） | useContextCenterBadges.ts:49-54；rest/assetAPI.ts:122-135；constants/ContextCenter.constants.ts:31；svc/resources/drive/ContextFileResource.java:100、224 |
| 同上 | GET `/contextCenter/drive/files` | 同上，加 `include=deleted` | 归档计数 | 同上 | useContextCenterBadges.ts:56-62 |
| 同上 | GET `/contextCenter/memories` | `limit=0&statuses=Approved,Unprocessed` | 记忆计数 | 列表 VIEW（listInternal） | useContextCenterBadges.ts:64-73；rest/contextMemoryAPI.ts:27、42-50；constants/ContextCenter.constants.ts:178-181；svc/resources/context/ContextMemoryResource.java:102、226、284 |
| ContextCenterSubNavSections 挂载（进入上下文中心，或二级面板从收起到展开；收起时组件卸载） | GET `/users/{currentUserId}` | `fields=follows` | 书签：follows 中 type=knowledgePage 的项 | 实体 GET：VIEW_BASIC 加字段对应的查看操作 | ContextCenterSubNavSections.tsx:99-114；rest/userAPI.ts:86-90；UserResource.java:536-570；svc/resources/EntityResource.java:918 |
| 同上 | GET `/tags` | `parent=KnowledgeCenter&limit=25` | KnowledgeCenter 分类下的标签 | 列表 VIEW | ContextCenterSubNavSections.tsx:116-121；rest/tagAPI.ts:40-46；constants/constants.ts:27、62；svc/resources/tags/TagResource.java:88、195、233 |
| 同上，**每个标签一次**（N+1） | GET `/contextCenter/pages` | `fields=owners,tags&tagFQN=<标签fqn>`（不传 limit，使用后端默认值） | 按标签分组的快捷链接；空组不显示 | 列表 VIEW | ContextCenterSubNavSections.tsx:123-140 |

- “最近查看”：读取本地偏好 `recentlyViewedQuickLinks`（只在本地，由知识页详情等页面写入），**不发请求**（ContextCenterSubNavSections.tsx:70-84；useCurrentUserStore.ts:130 中只有 appMode 会同步到服务端）。
- 状态：各块请求失败时静默置空，不提示；计数还没返回时不显示徽标。
- 实时更新：无。计数 key 会被上下文中心各页面在增删后 invalidate（ContextCenterDocumentsPage、ArchivePage、DashboardPage）。

### 可观测性二级面板
- 菜单项：data-quality、incidents、alerts、test-library；快捷操作：add-test-case（intent，**无权限门控**）、add-bundle-suite（intent，要求 `testSuite.Create`）（observability.module.tsx:245-320）。
- 接口调用：**无额外请求**。`requiredPermission` 用 `/permissions` 的结果判断（SubPanel.tsx:57-66）。intent 由 ObservabilityLayout 等页面响应（不属于外壳）。

### 治理 / 数据市场二级面板
- govern：glossary、ontology-explorer、tags、metrics、workflows（govern.module.tsx:52-100）；marketplace：overview、domains、data-products（marketplace.module.tsx:98-130）。都没有 requiredPermission，也没有动态区块，**不发请求**。

### 用户卡片（UserProfileCard → AIUserMenu + InboxIconButton + AppModeSwitcher）
- 位置：主栏底部（展开态）或 Rail 底部（紧凑态）（MainPanel.tsx:114-120；Rail.tsx:199-202；UserProfileCard.tsx）。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 挂载（30 秒内不重复请求；无轮询；refetchOnWindowFocus=false） | GET `/tasks/visible` | `limit=1&statusGroup=open` | 未完成任务数 | 见 0.1 第 14 行 | InboxIconButton.tsx:47 |
| 挂载（需要本地已有 seenTs） | GET `/conversations` | `filterType=MENTIONS&userId&limit=1&startTs=seenTs` | 未读提及数；徽标数 = 任务数 + 提及数，超过 99 显示 99+ | 见 0.1 第 15 行 | hooks/useUnreadInboxActivity.ts |
| 点击收件箱 | （导航）未完成任务数 > 0 时去收件箱的任务页，否则去收件箱 | — | — | — | InboxIconButton.tsx:72-79 |
| AIUserMenu 挂载且没有版本号 | GET `/system/version` | — | 菜单显示版本 | 无 | AIUserMenu.tsx:304-312 |
| 菜单→个人资料 | （无请求）设置 hash 为 `#profile` → 打开模态框 | — | — | — | AIUserMenu.tsx:421 |
| 菜单→我的数据 | （无请求）openPanel('my-data') → 模态框（见 4.8） | — | — | — | AIUserMenu.tsx:532 |
| 菜单→设置 | hash `#preferences` | — | — | — | AIUserMenu.tsx:609 |
| 菜单→切换 persona | **无请求**：setSelectedPersona 只写 sessionStorage 和 store。之后的请求头 X-OpenMetadata-Persona 随之改变；侧栏重新 GET persona 文档 | — | 本会话的当前 persona | — | AIUserMenu.tsx:496；useApplicationStore.ts:258-265 |
| 菜单→领域范围 | 打开选择器：GET `/domains/hierarchy`（`limit`、`offset`、`fields=parent,childrenCount`）；搜索：GET `/search/query?q=*<词>*&index=domain&getHierarchy=true`（index 取 SearchIndex.DOMAIN 的值 `domain`） | — | 选择领域 | hierarchy：Domain VIEW_BASIC；搜索按行过滤【未核实】 | components/common/DomainScopeControl/DomainScopeControl.tsx；components/common/DomainSelect/DomainSelect.tsx:126-210；rest/domainAPI.ts:141-190；svc/resources/domains/DomainResource.java:694-741 |
| 选定领域 | PATCH `/users/{id}` | `[{op:add, path:/defaultDomain, value:{id,type:'domain'}或null}]`；成功后整页刷新（`navigate(0)`），并去掉分页相关的 URL 参数 | 持久化当前领域，之后所有 GET 都带 domain 参数 | 只能修改自己的 defaultDomain（他人返回 403） | hooks/useSwitchActiveDomain.ts:30-67；rest/userAPI.ts:68-75；UserResource.java:1305-1325 |
| 菜单→语言 | 无 API；加载语言包后整页刷新 | — | — | — | AIUserMenu.tsx:353-357 |
| 菜单→外观 | 无 API（localStorage） | — | — | — | theme-provider.tsx:110-120 |
| 菜单→退出 | signOut：由各认证器的 invokeLogout 负责（Basic 等认证方式的登出接口【未核实】），并清除 persona 会话和 token | — | — | — | AuthProvider.tsx:388-420、473 |

### 模式切换器（AppModeSwitcher）
- 文件：components/AppModeSwitcher/AppModeSwitcher.tsx。
- 切换 Classic/AI：**无请求**，只写 sessionStorage 会话、跨标签提示和 store，然后导航到 `/`（:145-155）。
- “记住”复选框：这是 appMode 偏好的**唯一写入点**。勾选时 PUT `/users/{id}/preferences/appMode`，body `{value:'ai'|'classic'}`；取消勾选时 DELETE `/users/{id}/preferences/appMode`（服务端没有该值时不发请求）；300ms 防抖，失败回滚并弹 toast（:162-168；useCurrentUserStore.ts:218-260、330-353；rest/userAPI.ts:118-136）。后端：`authorizeSelfOrAdmin`（UserResource.java:1620-1685）。注意偏好值和运行时模式之间有映射（useAppMode.ts:419-466）。

---

## 3. 区域：全局搜索与公告（AI 模式没有顶栏）

### 全局搜索
- **AI 外壳没有全局搜索框，也没有命令面板快捷键**（ai-shell 和 personal-space 下没有 metaKey/“K” 监听；GlobalSearchSettings 是设置页里的搜索配置，与此无关）。入口只有：主导航的“探索”(explore 模块 → `/explore`)、AINotFoundPage 的“探索”按钮，以及首页等页面自带的搜索框（属于各页面，不在本组范围）。
- 外壳唯一的搜索类调用是领域选择器中的 `/search/query`（index=domain，见第 2 节）。
- 接口调用：外壳级无。

### 系统公告 / 通知横幅
- **OSS 版外壳不渲染公告横幅**：横幅扩展点在 OSS 中没有贡献者（appModeExtensions.ts:37-44；ApplicationsClassBase.ts:319-321）。
- 系统公告的读取在首页组件里：CriticalAnnouncements、AnnouncementsRail（HomeLandingPage.tsx:60、198-200；rest/queries/criticalAnnouncementsQuery.ts:44-71），并通过 useRouteActivation 刷新。这属于首页范围，不是外壳。`useSystemAnnouncements` 只用于设置中的公告管理页。
- 通知：AI 模式没有铃铛和通知下拉；未读信息只通过 Inbox 徽标体现（见第 2 节）。服务端的 announcementChannel 频道在 OSS UI 中没有订阅者（WebSocketManager.java:43；UI 中 grep 不到）。

---

## 4. 区域：设置与个人空间模态框

### 4.1 模态框框架（PersonalSpaceModal / ProfilePage）
- 路由与入口：不是路由，由 URL hash 驱动（`#<tab>[/<subPath>][?params]`，hooks/useSettingsHash.ts:34-110）。AppShell 中的 useSettingsHashSync 根据 hash 打开或关闭模态框（AppShell.tsx:77-86）。useSettingsLinkInterceptor 把正文中指向 Classic 设置页的同源链接（如 `/users/<name>`、`/settings/members/teams/<fqn>`）改为在当前页面打开模态框，Ctrl/⌘ 点击则在新标签打开（hooks/useSettingsLinkInterceptor.ts）。文件：discovery/personal-space/PersonalSpaceModal/PersonalSpaceModal.tsx、Profile/ProfilePage.tsx、Profile/profileNavConfig.tsx。
- 权限：
  - PersonalSpaceGate：打开时 GET `/permissions/user/{currentUserId}`（react-query，PERMISSION_STALE_TIME）。只有管理员或对该用户有 ViewAll 才显示内容，否则显示无权限占位（PersonalSpaceGate.tsx:34-70；PermissionProvider.tsx:133-146；rest/permissionAPI.ts:39）。
  - 分区显隐（profileNavConfig.tsx:162-342）：profile、permissions、preferences、access-token 所有人可见；access-control、bots、platform-settings、sso、personas、governance、applications **仅 `currentUser.isAdmin`**；members 依据 getMembersAccess（基于 /permissions）；custom-properties 需要 `type` 资源的查看权限；notification 需要 `eventsubscription` 的查看权限。插件可以通过 getContributions 追加分区。
- 接口调用（框架层）：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 打开模态框 | GET `/permissions/user/{id}` | — | 个人空间门禁 | 查询他人权限需要相应授权【未核实】；查自己可以 | PersonalSpaceGate.tsx:47-53；svc/resources/permissions/PermissionsResource.java:124 |
| 打开 profile 分区（看自己） | GET `/users/loggedInUser` | `fields=profile,roles,teams,personas,defaultPersona,domains,extension,lastActivityTime,lastLoginTime` | 资料详情（先显示 store 中的用户，后台刷新） | 已认证 | hooks/discovery/personal-space/useUserProfile.ts:32-42、105-110 |
| 打开 profile 分区（看他人） | GET `/users/name/{name}` | 同上 fields，包含已删除用户 | — | VIEW_BASIC 等 | useUserProfile.ts:106-108 |
| 行内编辑资料保存 | PATCH `/users/{id}` | 只对正在保存的字段做 diff 生成 JSON Patch | 显示名、简介、角色、团队、persona、默认 persona、领域 | 本人可改普通字段；roles 等特权字段需管理员；改 defaultPersona 另有专门授权 | useUserProfile.ts:153-195；UserResource.java:1305-1345 |
| 编辑角色、团队、persona 时 | GET 角色、团队、persona 列表或搜索 | — | 下拉选项 | — | Profile/components/RolesRow.tsx、TeamsRow.tsx、PersonaRow.tsx（细节【未展开】） |
| permissions 分区 | GET `/permissions/debug/me`（看自己）或 `/permissions/debug/user/{name}` | — | 权限调试视图 | 【未核实】 | Profile/tabs/PermissionsTab.tsx:164-165；rest/permissionAPI.ts:175-185 |
| access-token 分区 | 获取、生成、吊销个人访问令牌（userAPI 中的 getUserAccessToken 等） | — | — | 【未展开】 | Profile/components/AccessTokenRow.tsx:338-406 |

- 状态：分区本身的加载、空、错误状态由各分区负责；没有权限时显示 PermissionPlaceholder。

### 4.2 偏好设置（preferences）
- 主题、紧凑侧栏、语言**全部只存在本地**（theme 写 localStorage；紧凑侧栏写 localStorage 并派发事件，侧栏实时响应；语言加载语言包后切换）（Profile/tabs/preferences/PreferencesPanel.tsx:30-55；sidebarPreference.utils.ts:38-41）。**无 API。**

### 4.3 平台设置（platform-settings，仅管理员）
- 文件：Profile/tabs/platform-settings/PlatformSettingsPanel.tsx、PlatformSettingsLanding.tsx、PlatformSettings.constants.ts:42-176。
- 分页：glossary、theme、email、login-configuration（视认证方式显示）、health-check、profiler-configuration、data-quality、lineage、search、brand-url、data-asset-rules、learning-resources、app-mode、table-schema、time-format。
- 通用模式：每个分页挂载时用 useSettingsFetch 读取一次（StrictMode 下也只读一次）；部署配置托管的字段由 `GET /system/settings/source` 标注（react-query key `settings-source`），横幅中可以“采用部署值”，即 POST `/system/settings/source/{configType}/adopt`（useSettingsFetch.ts；useDeploymentManagedFields.ts；hooks/platform/useSettingsSource.ts；components/platform/settings/SettingsSourceBanner/SettingsSourceBanner.tsx:101；rest/settingConfigAPI.ts:120-143）。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 进入任一带部署托管字段的分页 | GET `/system/settings/source` | — | 各配置的来源和托管路径 | authorizeAdmin | SystemResource.java:734-755 |
| 横幅“采用部署值” | POST `/system/settings/source/{configType}/adopt` | body `{paths?}` | 用部署值覆盖 | authorizeAdmin | SystemResource.java:757-784 |
| app-mode 查看/编辑页挂载 | GET `/system/settings/appConfiguration` | — | 当前 defaultAppMode | 所有用户可读 | AppModeSettings.tsx:41-50；AppModeSettingsForm.tsx:62-67 |
| app-mode 保存 | PATCH `/system/settings/appConfiguration` | JSON Patch `[{op:add,path:/defaultAppMode,value:'ai'|'classic'|null}]` | 租户默认模式（只影响之后启动时的模式推断，不改本地内存中的默认值） | authorizeAdmin | AppModeSettingsForm.tsx:80-97；settingConfigAPI.ts:199-217；SystemResource.java:1005-1038 |
| time-format 查看/编辑 | GET 同上；保存时 PATCH 同上 | `/defaultTimeFormat`（12h/24h）；保存后同步更新 store 的 timeFormat | — | 同上 | TimeFormatSettings.tsx:26；TimeFormatSettingsForm.tsx:53-73 |
| table-schema 查看/编辑 | GET 同上；保存时 PATCH 同上 | `/defaultColumnOrder`（alphabetical/sourceOrder/null） | — | 同上 | TableSchemaSettings.tsx:26；TableSchemaSettingsForm.tsx:57 |
| theme 保存 | PUT `/system/settings` | `config_type=customUiThemePreference` | 品牌主题 | authorizeAdmin | ThemeSettings.tsx:49；ThemeSettingsForm.tsx:102；SystemResource.java:798-824 |
| email 查看/编辑/保存/测试 | GET `/system/settings/emailConfiguration`；PUT `/system/settings`；PUT `/system/email/test` | — | — | 读写都需要 authorizeAdmin | EmailSettings.tsx:33-56；EmailSettingsForm.tsx:119-256；TestEmailPopover.tsx；SystemResource.java:969-992 |
| brand-url | GET `/system/settings/openMetadataBaseUrlConfiguration`；PUT `/system/settings` | — | — | authorizeAdmin | BrandUrlSettings.tsx:30-50；BrandUrlSettingsForm.tsx:53-105 |
| lineage | GET `/system/settings/lineageSettings`；PUT `/system/settings` | — | — | 读：所有用户；写：管理员 | LineageSettings.tsx:43-53；LineageSettingsForm.tsx:72-172 |
| login-configuration | GET `/system/config/loginConfig`；PUT `/system/settings`（loginConfiguration） | — | — | 读【未核实】；写：管理员 | LoginSettings.tsx:25；LoginSettingsForm.tsx:65-103；ConfigResource.java:167-168 |
| profiler-configuration | GET `/system/settings/profilerConfiguration`；PUT `/system/settings` | — | — | 读：专门的 authorize（SystemResource.java:688-710）；写：管理员 | ProfilerSettings.utils.ts:74-80；ProfilerSettingsForm.tsx:69-191 |
| search | GET `/system/settings/searchSettings`；PUT `/system/settings`；PUT `/system/settings/reset/searchSettings`；搜索预览走 searchAPI 的 preview 接口 | — | — | 读写重置都需要管理员 | search/SearchSettingsView.tsx:92-188；search/EntitySearchSettings.tsx:125-230；SystemResource.java:932-960 |
| health-check | GET `/system/status` | — | 健康检查 | authorizeAdminOrBot | HealthCheckSettings.tsx:19-29；rest/miscAPI.ts:320；SystemResource.java:1126-1145 |
| data-quality | 数据质量维度的增删改查（dataQualityDimensionAPI） | — | — | 【未展开】 | DataQualitySettings.tsx；DimensionSettingsForm.tsx:56-75 |
| learning-resources | 学习资源的增删改查（learningResourceAPI） | — | — | 【未展开】 | LearningResourcesSettings.tsx；LearningResourceSettingsForm.tsx |
| glossary / data-asset-rules | 复用 GlossarySettings（embedded）和 DataAssetRulesSettings | — | — | 【未展开】 | PlatformSettingsPanel.tsx:93、106 |

- 状态：加载时显示 SettingsSkeleton；读取失败弹 toast（useSettingsFetch.ts）；字段完全由部署托管时隐藏“编辑”（useEditHeaderAction 的第 5 个参数）。

### 4.4 Personas 分区（仅管理员）→ 列表、详情、定制
- 文件：Profile/tabs/personas/PersonasPanel.tsx、PersonasLanding.tsx、PersonaDetail.tsx、customize/PersonaCustomizeView.tsx、PersonaFullscreenPortal。
- 接口调用：

| 时机 | 方法与路径 | 关键参数 | 用途 | 后端授权 | 依据 |
|---|---|---|---|---|---|
| 进入列表 | GET `/personas` | `limit=<页大小>&fields=users&after/before` | persona 列表（游标分页，用 hash 参数记录页码） | 列表 VIEW【推断】 | PersonasLanding.tsx:87-131；rest/PersonaAPI.ts:28、37-43 |
| 新建 | POST `/personas` | — | — | Persona CREATE【推断】 | PersonaAddForm.tsx；PersonaAPI.ts:190-193 |
| 进入详情 | GET `/personas/name/{fqn}` | `fields=users,contextDefinition` | 详情 | VIEW【推断】 | PersonaDetail.tsx:126；PersonaAPI.ts:63-73 |
| 进入详情 | GET `/permissions/persona/name/{fqn}` | — | 编辑按钮显隐（useEntityPermissions） | — | PersonaDetail.tsx:115；permissionAPI.ts:51 |
| 改名、描述、默认、用户 | PATCH `/personas/{id}` | JSON Patch | — | EDIT_*【推断】 | PersonaDetail.tsx:170-229；PersonaAPI.ts:199-200 |
| 用户标签页 | `/search/query`（用户索引，按 persona 过滤）【推断】 | — | 列出该 persona 的用户 | — | PersonaUsersTab.tsx（searchAPI） |
| 打开“定制”的任一分类（全屏 Portal） | GET `/personas/name/{fqn}`，然后 GET `/docStore/name/persona.<fqn>`（404 时在前端构造一个空文档，`data:{pages:[],navigation:null}`） | — | 加载要编辑的布局文档 | 同 0.1 第 5 行 | customize/PersonaCustomizeView.tsx:95-160 |
| 任一编辑器保存 | 文档已有 id：PATCH `/docStore/{id}`（用 fast-json-patch 对比前后文档生成 JSON Patch）；否则 POST `/docStore` | — | 写回 persona 布局文档；成功后用 setQueryData 更新 react-query 中 `['docStore', fqn]` 的缓存 | create：拒绝非公开文档类型，邮件模板需要管理员，其余走 Document 实体的通用 CREATE/EDIT 授权【推断】 | customize/customizeEditor.utils.ts；rest/DocStoreAPI.ts:45-61；PersonaCustomizeView.tsx:166-176；DocStoreResource.java:303-326、383-412 |

#### Navigation → AiSidebarEditor（AI 模式下的“导航”分类）
- 在 AI 模式下，`navigation` 分类映射到 AiSidebarEditor；Classic 模式下映射到 NavigationEditor（PersonaCustomizeView.tsx:86-92）。
- 数据：模块列表来自 useAllAppModules（不发请求）；当前定制读取 `document.data.askCollateSidebar`；树形视图分“前 10 项直接显示 / 其余进更多”，`disablePersonaHide` 的项不能隐藏（AiSidebarEditor.tsx:46-76、204）。
- 保存：`savePersonaDocument` 把 `data.askCollateSidebar` 写成 NavigationItem[] → PATCH `/docStore/{id}` 或 POST `/docStore`；成功后派发 `APP_MODE_SIDEBAR_CUSTOMIZATION_CHANGED_EVENT` 窗口事件 → 侧栏重新 GET persona 文档（AiSidebarEditor.tsx:106-121；useCustomizedMainNav.ts:108-121）。“重置”只在前端恢复默认，保存后才落库。
- 权限：分区仅管理员可见；后端按 Document 的 EDIT/CREATE 授权【推断】。

#### App Layout → AppLayoutEditor
- 字段：该 persona 的 `appMode`（无默认 / classic / AI）和默认落地页（landingPage）（AppLayoutEditor.tsx:55-66、109-123、272）。
- 保存：修改 `data.personaPreferences[]` 中对应 personaId 的条目（updatePersonaAppLayout）→ PATCH 或 POST docStore（AppLayoutEditor.tsx:159-193）。
- 生效：appMode 在**下次启动、且没有会话和跨标签提示时**才参与模式推断；落地页在下次进入 `/` 时由 PersonaLandingRedirect 使用。

#### 其他编辑器
- LandingPageEditor、MarketplaceEditor、EntityCustomizeOverlay：同样通过 savePersonaDocument 写 `data.pages[]`（customize/*.tsx；细节【未展开】，属于页面定制范围）。

### 4.5 其他管理分区（只列入口，不展开）
- access-control（角色、策略、审计日志、调试器；审计导出订阅 csvExportChannel，AccessControlAuditLogsPanel.tsx:550）、bots、sso（SettingsSso，含 SettingsSourceBanner）、members（团队和用户；导入订阅 csvImportChannel，MembersImportForm.tsx:678）、custom-properties、governance、applications、notification。均为管理员或按 /permissions 显示，各自的接口【未展开】。

### 4.6 “我的数据”面板（AIUserMenu → my-data）
- 由 PersonalSpaceModal 渲染 MyData → UserAssetsView：`/search/query`（index=dataAsset，`query_filter` 为 owners.id 包含本人及所在团队，或 followers=本人）和 `/search/entityTypeCounts`，另外读取 incidentManager 的 testCaseIncidentStatus 列表做统计（UserAssets/useUserAssetCount.ts:40-45、useUserAssetsList.ts:52-116、useUserAssetStats.ts:23-153；UserAssets.utils.ts:31-40）。【细节未展开】

---

## 5. 外壳级接口总表

| # | 方法与路径 | 调用时机 | 每次导航都调用？ | 后端授权 |
|---|---|---|---|---|
| 1 | GET /system/config/customUiThemePreference | 应用启动（登录前） | 否（一次） | 白名单，免鉴权 |
| 2 | GET /system/config/rdf | 应用启动 | 否 | 白名单 |
| 3 | GET /system/config/auth | AuthProvider 挂载 | 否 | 白名单 |
| 4 | GET /system/config/authorizer | AuthProvider 挂载 | 否 | 白名单 |
| 5 | GET /users/loggedInUser?fields=… | 会话恢复或登录后 | 否 | 已认证 |
| 6 | PATCH /users/{id}（IdP 资料补齐） | 登录成功且需要更新时 | 否 | 本人 |
| 7 | GET /users/{id}/preferences | 拿到 user 后 | 否 | authorizeSelfOrAdmin |
| 8 | GET /system/settings/appConfiguration | 拿到 user 后（与 7 并行）；平台设置的 app-mode、time-format、table-schema 页 | 否 | 所有用户可读 |
| 9 | PUT /users/{id}/preferences/appMode | 一次性迁移；模式切换器勾选“记住” | 否 | authorizeSelfOrAdmin |
| 10 | DELETE /users/{id}/preferences/appMode | 取消“记住” | 否 | authorizeSelfOrAdmin |
| 11 | GET /docStore/name/persona.<fqn> | 启动模式推断（视会话情况）；首屏 `/` 落地重定向；侧栏挂载、persona 切换、侧栏定制保存；定制编辑器 | 否（但启动时最多 3 次，见摘要第 2 条） | 拥有该 persona 时跳过鉴权，否则 Document VIEW_BASIC |
| 12 | GET /permissions?limit=100 | currentUser 的 teams/roles 变化 | 否 | 返回调用者本人的权限 |
| 13 | WS /api/v1/push/feed（socket.io） | currentUser.id 就绪 | 否（长连接） | token + UserId |
| 14 | GET /services/ingestionPipelines/status | currentUser.id 就绪 | 否 | 已认证 |
| 15 | GET /apps/installed | /permissions 返回后 | 否 | Application VIEW_BASIC |
| 16 | GET /system/version | AIUserMenu 首次挂载 | 否 | 白名单 |
| 17 | GET /tasks/visible?limit=1&statusGroup=open | Inbox 按钮挂载（30 秒内不重复请求） | 否 | VIEW，按当前用户可见范围过滤 |
| 18 | GET /conversations?filterType=MENTIONS&limit=1&startTs | Inbox 按钮挂载（需要 seenTs；30 秒内不重复请求） | 否 | authorizeList |
| 19 | POST /analytics/web/events/collect | **每次 pathname/search/hash 变化**（路径不是 `/` 时） | **是** | 写入，不调用 authorize【推断】 |
| 20 | GET /contextCenter/pages?limit=0 | 二级菜单切到上下文中心（staleTime 0） | 每次进入上下文中心 | 列表 VIEW |
| 21 | GET /contextCenter/drive/files?limit=0 | 同上 | 同上 | 列表 VIEW |
| 22 | GET /contextCenter/drive/files?limit=0&include=deleted | 同上 | 同上 | 列表 VIEW |
| 23 | GET /contextCenter/memories?limit=0&statuses=Approved,Unprocessed | 同上 | 同上 | 列表 VIEW |
| 24 | GET /users/{id}?fields=follows | 上下文中心二级面板挂载或重新展开 | 每次进入上下文中心或展开二级面板 | VIEW_BASIC 等 |
| 25 | GET /tags?parent=KnowledgeCenter&limit=25 | 同上 | 同上 | 列表 VIEW |
| 26 | GET /contextCenter/pages?fields=owners,tags&tagFQN=<t>（每个标签一次） | 同上 | 同上（N+1） | 列表 VIEW |
| 27 | GET /domains/hierarchy、GET /search/query?index=domain… | 打开或搜索领域选择器 | 否 | VIEW_BASIC 或搜索按行过滤 |
| 28 | PATCH /users/{id}（/defaultDomain） | 切换领域（之后整页刷新） | 否 | 只能改自己的 defaultDomain |
| 29 | GET /permissions/user/{id} | 打开个人空间模态框 | 否 | 【未核实】 |
| 30 | GET /users/loggedInUser?fields=…（资料字段） | 打开 profile 分区 | 否 | 已认证 |
| 31 | GET /system/settings/source；POST /system/settings/source/{type}/adopt | 平台设置分页 | 否 | authorizeAdmin |
| 32 | PATCH /system/settings/appConfiguration | 保存默认模式、时间格式、列顺序 | 否 | authorizeAdmin |
| 33 | GET/PUT /system/settings（以及 /{name}、/reset/{name}） | 平台设置各分页 | 否 | 写：authorizeAdmin；读：除 lineage/glossary/appConfiguration 等外均需管理员 |
| 34 | GET /personas、GET /personas/name/{fqn}、PATCH /personas/{id}、POST /personas | Personas 分区 | 否 | 实体通用授权【推断】 |
| 35 | PATCH /docStore/{id} 或 POST /docStore | persona 定制保存（侧栏、App Layout、页面） | 否 | Document EDIT/CREATE【推断】；非公开类型拒绝 |
| 36 | GET /system/settings/entityRulesSettings/{entityType} | 页面首次需要某实体类型的规则时（RuleEnforcementProvider） | 否（每种类型一次） | 【未核实】（SystemResource.java:519-534） |

**所有请求**都会带 `X-OpenMetadata-Persona` 请求头；有当前领域时，GET 会自动带上 `domain` 参数（见 0.2）。

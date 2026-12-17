# 042 AI 视图外壳 · OM 对照登记（om-parity）

2026-12-16 · 特性会话 `042-ai-shell`（分支 `042-ai-shell`，起始提交 `2acd1fa`）· 目标版本 OpenMetadata 2.1.1（`2.1.1-release`，`69b4f421`）

## 原型确认记录

| 项目 | 内容 |
| --- | --- |
| 确认人 | 产品负责人（2026-12-16 在主协调会话中给出“042 原型没问题”，经主协调会话转达） |
| 确认日期 | 2026-12-16 |
| 确认的原型提交号 | `ed723a7` |
| 确认时附带的范围决定 | D10 丁（首次进入要求选择，选定后写为本人 `defaultPersona`，之后切换同样写入，可点“稍后”）；只持有一个 Persona 的用户直接使用该 Persona。D11 沿用现状深色 `#18243b`。D1–D7 按第 4 节建议：D1 甲、D2 跟随 D1、D3 甲、D4 甲、D5 甲、D6 甲、D7 乙（“D1–D7 按建议”为主协调会话的理解，已告知负责人，如有异议另行通知）。D8 由 032、033 实施。D9 由 044 的角色方案决定。原型中 D10 的候选切换项保留作评审辅助 |
| 修订版确认 | 产品负责人 2026-12-16 在 042 特性会话中当面确认修订版原型 `dd839fa`（折叠临时状态、窄屏、“更多”可排序、快速链接分组等，见 §1.1），此后以 `dd839fa` 为确认基线 |
| 随修订确认的决定 | 系统默认 Persona 视为未选择；离组后残留的默认 Persona 选 **P2**：织境不清理 OM 中的残留值，只按直接分配 ∪ 团队继承判定持有，残留值视为未选择（FR-030、FR-036） |

> 按 [Phase 2 计划 §5.1](../Phase2-特性列表与开发计划.md)，没有上表记录时不执行 `$speckit-specify`。开发会话不代为确认。

## 1. 依据与约定

- 依据：[OM 2.1.1 界面复刻调研](../../docs/research/OM2.1.1界面复刻调研.md)（下称“调研”）第 2、5、8、9 节；
  [附录 A-外壳](../../docs/research/OM2.1.1-AI模式接口明细/A-外壳.md)（下称“A”）；[附录 D1](../../docs/research/OM2.1.1-AI模式接口明细/D1-首页探索实体与个人空间.md) 个人空间一节（下称“D1”）；
  Phase 2 计划 §2、§3（042 一行）、§6。
- 本次补充核对的 OM 源码（主工作区 `third_party/openmetadata/src`，只读，路径相对 `openmetadata-ui/src/main/resources/ui/src`）：
  - `components/discovery/personal-space/AIUserMenu/AIUserMenu.tsx:417-663`：用户菜单顺序为 个人资料头 → 分隔 → 当前领域 → 当前 Persona（子菜单，带“切换 Persona”说明） → 分隔 → 我的数据 → 帮助 → 语言 → 设置 → 外观 → 退出。
  - `components/platform/ai-shell/Sidebar/UserProfileCard.tsx`：用户卡片由用户菜单触发器（头像、姓名、当前领域）与 Inbox 按钮并排组成，下方为模式切换；收起态纵向排列。
  - `components/platform/ai-shell/Sidebar/Sidebar.tsx:66-131`：进入带二级面板的模块时主栏总是图标条，在其中手动展开只是临时状态，切换模块或刷新后恢复图标条；二级面板可收起为二级图标条；主栏与二级面板同一时间最多展开一个。
  - `navConfig.ts:69,86` 与 `AiSidebarEditor.tsx:217`：开源版没有任何模块设置 `disablePersonaHide`，即所有一级项都可隐藏。
- 许可：OM UI 为 Collate Community License 1.0，只参考行为，不复制代码、样式、文案、图标（调研“许可”段）。原型使用织境视觉体系（`packages/ui/src/tokens.css`）。
- “本次处理”取值：**复刻**（按 OM 行为在织境实现）、**对应**（落到织境已有页面）、**骨架**（042 只提供导航项与占位，内容由后续特性交付）、**改写**（行为与 OM 不同，注明理由）、**排除**、**待定**（需负责人决定，见第 4 节）。

<a id="revision"></a>

### 1.1 框架复核与修订依据

负责人要求按本次审视建议修订规格。以上确认记录仅对应 `ed723a7`。本次按锁定版本 `69b4f421` 复核，以下记录修正早期调研的概括，验收以 [spec.md](spec.md) 为准。下列 UI 路径以 §1 的源码目录为根，侧栏文件位于 `components/platform/ai-shell/Sidebar/`。

| 规格 | 可核查依据与取舍 |
| --- | --- |
| FR-003、007、015 / SC-011 | `useSidebarState.ts:20-150`、`useSidebarState.test.ts:39-85,224-269`、`Sidebar.transitions.test.tsx:115-255` 区分临时开关与紧凑偏好。042 不增加偏好页。宽度沿用确认原型，滚动参照 `sidebar.less` 的分区，窄屏双图标条是织境适配，分界取 `apps/web/src/features/assets/assets.css:305`。 |
| FR-011、020 | `interface/app-module.interface.ts`、`navConfig.ts`、`Sidebar.tsx:50-64,136-176`。OM 共享页沿用活动模块，织境现有资产详情固定归探索，二级路径以确认原型的 `subItemHtml` 为准。 |
| FR-025 | `ContextCenterSubNavSections.tsx:40,116-142,204-228,315-329` 按标签分组，空组不显示，各区块默认最多四项。042 留位置，041 提供内容。 |
| FR-030–036、056–057 | OM `docs/decisions/2026-11-03-only-admins-assign-personas.md`、`UserRepository.java:830-859`、`SubjectContext.java:63-92`。OM 把本人默认值算作持有（`SubjectContext.java:77-82`），离组时不清理（`TeamRepository.java:1854-1880`），写入只校验存在（`UserRepository.java:340-346`）；织境只取直接分配 ∪ 团队继承判定持有（044 核对，主协调会话 2026-12-16 转达）。原无本人默认值时写入系统默认不会保存（`UserRepository.java:2238-2264`）；回落只发生在读取单个用户时，批量列出不回落（`:553-554`、`:1413-1441`）。残留默认值：负责人 2026-12-16 选 P2，只视为未选择，不由 044 登录清理。与 044 联调时分别记录直接分配、继承和默认值，核对清理策略。OM 回落的默认值不能当作本人主动选择的证据。负责人 2026-12-16 决定：返回值等于系统默认 Persona 时视为未选择，按 D10 丁处理（`UserRepository.java:838-848` 的回落不区分来源）。 |
| FR-042–044 / SC-012 | `sidebarCustomization.ts:19-26,106-158`、`MoreNavPopover.tsx:46-66,100-132`、`MainPanel.tsx:79-84`、`Rail.tsx:182-183`。“更多”按存储顺序呈现，无可见子项时不渲染。 |
| FR-037、051、058 / SC-006 | `hoc/withDomainFilter.tsx:30-55,87-133,158-290`、`components/common/DomainSelect/DomainSelect.tsx:122-135`、`rest/domainAPI.ts:171-192`。领域选择器搜索跳过过滤。OM 对特定资产任务和活动移除过滤，织境按既有范围同时豁免单实体详情。待办范围按 `TaskResource.java` 的 visible 列表与当前领域联调。 |

## 2. 对照表

### 2.1 外壳与侧栏

| 功能或操作 | OM 版本及证据 | 织境已有能力 | 本次处理 | 对应需求与测试 | 验收结果 |
| --- | --- | --- | --- | --- | --- |
| 无顶栏外壳：侧栏 + 主区域 | 2.1.1，调研 §2.2；`AppShell.tsx:50-137` | 004 外壳：深色一级栏 + 二级栏 + 顶部页头（标题、二级栏开关；006 在页头放搜索框） | 复刻：去掉全局顶栏，页头并入各页面；006 搜索框移入探索页自身页头（D5） | FR-001、004 / SC-009<br>测试：`navigation`、`shell-layout`、`shell-pages` | 自动化通过（2026-12-16）；待负责人验收 |
| 主栏展开态：品牌区与折叠按钮、导航列表、底部用户卡片 | 调研 §2.2；A §2 主导航 | 004 一级栏只有图标与文字 | 复刻 | FR-002、007<br>测试：`shell-layout` | 自动化通过（2026-12-16）；待负责人验收 |
| 主栏收起为图标条 | §1.1 折叠测试 | 无 | 手动切换为临时状态，仅 OM 偏好设置写本地 | FR-003、015 / SC-011<br>测试：`shell-collapse`、`shell-layout` | 自动化通过（2026-12-16）；待负责人验收 |
| 进入带二级面板的模块时主栏自动收为图标条；主栏与二级面板最多展开一个；二级面板可收为图标条 | `Sidebar.tsx:66-131` | 004 二级栏可开关 | 复刻 | FR-015 / SC-011<br>测试：`shell-collapse` | 自动化通过（2026-12-16）；待负责人验收 |
| 一级模块与顺序 | 调研 §2.3：首页、探索、连接、可观测性、治理、数据市场、上下文中心、血缘 | 004：首页、数据资产、Agent | 复刻顺序，取其中 5 项：首页、探索、连接、治理、上下文中心；可观测性、数据市场、血缘排除（计划 §2“本轮不做”） | FR-010<br>测试：`navigation` | 自动化通过（2026-12-16）；待负责人验收 |
| 首页 | 调研 §2.3 序 1 | 004 首页 `/home` | 对应：页面内容不变 | FR-011 / SC-001<br>测试：`shell-routes` | 自动化通过（2026-12-16）；待负责人验收 |
| 探索 | 调研 §2.3 序 2 | 006 资产搜索与详情 `/assets`、`/assets/:type/:fqn` | 对应：页面内容不变；路径沿用（D4） | FR-004、011<br>测试：`navigation`、`shell-routes` | 自动化通过（2026-12-16）；待负责人验收 |
| 连接 | 调研 §2.3 序 3（仅 AI 模式） | 005 数据源管理 `/assets/sources/*` | 对应：页面内容不变；沿用已有路径（D4） | FR-011<br>测试：`shell-routes` | 自动化通过（2026-12-16）；待负责人验收 |
| 治理二级面板：术语库、本体浏览器、分类、指标、工作流 | 调研 §2.3 序 5；A §2 治理面板（无权限过滤，无动态区块） | 无 | 骨架：5 个二级项；页面分别由 033、035、032、034、036 交付，交付前按 D1 显示“未开放” | FR-017、021–022<br>测试：`shell-layout`、`shell-modules`、`shell-routes` | 自动化通过（2026-12-16）；待负责人验收 |
| 上下文中心二级面板：概览、AI Context、文章、文件、记忆、归档 | 调研 §2.3 序 7；A §2 上下文中心面板 | 无 | 骨架：6 个二级项；页面由 041、043、038、039、040、039 交付 | FR-018、020<br>测试：`shell-modules` | 自动化通过（2026-12-16）；待负责人验收 |
| 上下文中心计数徽标（文章、文件、记忆、归档） | A §2：4 个计数请求，每次进入上下文中心发出；失败静默、未返回不显示 | 无 | 骨架：042 预留徽标位置与“未返回不显示”规则；计数随对应特性接入 | FR-019<br>测试：`shell-modules` | 自动化通过（2026-12-16）；待负责人验收 |
| 上下文中心快捷操作：上传文件、新建文章、添加快速链接 | A §2：意图型按钮，前端不做权限过滤 | 无 | 骨架：位置由 042 确定，动作由 039、038、041 接入；交付前按 D1 处理 | FR-024<br>测试：`shell-modules` | 自动化通过（2026-12-16）；待负责人验收 |
| 上下文中心最近查看、收藏、按标签分组的快速链接 | A §2：最近查看存本地；收藏读 `users/{id}?fields=follows`；快速链接按 KnowledgeCenter 标签逐个查询 | 无 | 骨架：只留区块位置，内容由 041 交付 | FR-025<br>测试：`shell-modules` | 自动化通过（2026-12-16）；待负责人验收 |
| 二级项按 `requiredPermission` 过滤 | A §2：用 `/permissions` 结果在前端过滤 | 无 | 复刻规则；治理、上下文中心的二级项在 OM 中无此声明，042 首版不过滤 | FR-023<br>测试：`shell-modules` | 自动化通过（2026-12-16）；待负责人验收 |
| “更多”弹出 | 调研 §2.3：前 10 项为一级，其余进“更多”；开源版 8 项，默认无“更多” | 无 | 复刻：有可见子项且组可见时按定制位置显示 | FR-042 / SC-012<br>测试：`test_navigation_apply`、`shell-persona` | 自动化通过（2026-12-16）；云端联调 T054/T055 待执行；待负责人验收 |
| 对话助手位置（侧栏头部、最近会话） | 调研 §2.2：开源版只有插槽 | 004 一级栏有“新对话”（未开放）与 Agent 工作台（未开放） | 改写：侧栏顶部放“新对话”与“最近会话”，显示“未开放”（计划 §2、调研 §5 已决定）；Agent 工作台一级项取消，以后由 007 重做 | FR-016<br>测试：`shell-layout` | 自动化通过（2026-12-16）；待负责人验收 |
| 横幅、覆盖层扩展点 | A §1：开源版无贡献者 | 无 | 排除 | — | — |
| 全局搜索框、命令面板 | A §3：AI 外壳没有 | 006 顶栏搜索框 | 改写：见第一行，搜索框归探索页 | FR-004<br>测试：`navigation` | 自动化通过（2026-12-16）；待负责人验收 |
| 后台路由保活（KeepAlive） | A §1：访问过的静态路由保持挂载 | 无 | 排除：A 已说明不做保活功能等价；织境每次导航按页面规则取数 | — | — |
| 页面访问埋点 `POST /analytics/web/events/collect` | A §1 | 无 | 排除：织境审计与追踪按宪法 V 走 OTel，不写 OM 网页分析【待主协调会话复核】 | — | — |
| 404 页面（不带外壳） | A §1 AINotFoundPage：返回首页、探索两个按钮 | 004 NotFoundPage（带外壳） | D6：沿用 004 带外壳的 404，增加“探索”按钮 | FR-014<br>测试：`shell-routes` | 自动化通过（2026-12-16）；待负责人验收 |

### 2.2 用户卡片与用户菜单

| 功能或操作 | OM 版本及证据 | 织境已有能力 | 本次处理 | 对应需求与测试 | 验收结果 |
| --- | --- | --- | --- | --- | --- |
| 用户卡片：头像、姓名、当前领域，旁边是个人空间按钮 | `UserProfileCard.tsx`；A §2 用户卡片 | 004 账号菜单（姓名、用户 ID、租户、角色、退出） | 复刻 | FR-027、050<br>测试：`test_shell_task_count`、`shell-domain`、`shell-inbox`、`shell-pages` | 自动化通过（2026-12-16）；待负责人验收 |
| 个人资料头（姓名、角色） | `AIUserMenu.tsx:417-445`；点击打开个人资料模态框 | 004 账号详情 | 改写：菜单头部显示姓名、角色、用户 ID、租户（沿用 004 信息），不提供个人资料模态框（OM 的资料编辑不在 042 范围） | FR-028<br>测试：`shell-usermenu` | 自动化通过（2026-12-16）；待负责人验收 |
| 当前领域：查看与切换 | 调研 §2.1；A §2：打开选择器读 `domains/hierarchy`，搜索走 `search/query?index=domain`；选定后 `PATCH /users/{id}` 写 `defaultDomain` 并整页刷新；可清除为全部 | 无 | 复刻（计划 §3、调研 §5 已决定）；领域清单来自 044 | FR-037–038、058<br>测试：`test_om_client_rules`、`test_shell_domain`、`test_shell_scope`、`test_shell_scope_005`、`shell-domain` | 自动化通过（2026-12-16）；待负责人验收 |
| 当前 Persona：查看与切换 | `AIUserMenu.tsx:458-520`；A §2：只写会话存储，之后请求头随之变化，侧栏重新读取 Persona 文档；无服务端请求 | 无 | D10 改写，切换同时写本人默认值，Persona 清单来自 044 | FR-033–036 / SC-004<br>测试：`test_shell_persona_switch`、`shell-persona` | 自动化通过（2026-12-16）；云端联调 T054/T055 待执行；待负责人验收 |
| 用户没有 Persona | A §2：没有 Persona 时侧栏用默认顺序；请求不带 Persona 头 | 无 | 复刻：菜单显示“未设置”，不可切换 | FR-031、057<br>测试：`test_om_client_rules`、`test_shell_persona_resolution`、`test_shell_scope`、`shell-persona` | 自动化通过（2026-12-16）；待负责人验收 |
| 登录后的初始“当前 Persona”（用户只经团队继承 Persona、`defaultPersona` 为空时） | 前端：会话中保存的选择（按标签页）→ `defaultPersona` → 无（`ui/src/hooks/useApplicationStore.ts:72-103,273,308-337`）；后端无请求头时：用户 `defaultPersona` → 系统默认 Persona（`persona.default=true`）→ 无，**不取团队继承的 Persona**（`svc/jdbi3/UserRepository.java:838-848`；`svc/security/policyevaluator/SubjectContext.java:63-75`）；044 实测：继承的 Persona 立即可用，可用请求头切换（044 research R3，未提交） | 无 | D10 丁，详见 §4.1 | FR-030–036<br>测试：`test_shell_persona_resolution`、`test_shell_persona_switch`、`shell-persona` | 自动化通过（2026-12-16）；待负责人验收 |
| 我的数据 | `AIUserMenu.tsx:529`；A §4.6 | 无 | 排除（不在 042 范围） | — | — |
| 帮助（含版本号）、语言、外观 | `AIUserMenu.tsx` 帮助、语言、外观项 | 004 只有中文与浅色 | 排除：织境只有中文与浅色 | — | — |
| 设置（模态框） | 调研 §2.2：设置以 URL hash 驱动的模态框打开；分区按管理员显隐 | 无 | 改写：只为管理员提供“设置”，其中只有“Persona 导航”一个分区（侧栏定制入口，见 2.3）；其余分区排除 | FR-028、043<br>测试：`test_navigation_merge`、`test_shell_personas`、`shell-nav-editor`、`shell-usermenu` | 自动化通过（2026-12-16）；待负责人验收 |
| Classic / AI 模式切换与“登录时以此模式打开” | 调研 §2.5 | 无 | 排除（调研 §5 已决定不提供 Classic） | — | — |
| 退出 | `AIUserMenu.tsx:663` | 004 退出 | 对应：沿用 004 的退出流程 | FR-028<br>测试：`shell-usermenu` | 自动化通过（2026-12-16）；待负责人验收 |

### 2.3 按 Persona 定制侧栏

| 功能或操作 | OM 版本及证据 | 织境已有能力 | 本次处理 | 对应需求与测试 | 验收结果 |
| --- | --- | --- | --- | --- | --- |
| 运行时按当前 Persona 读取侧栏定制 | 调研 §2.4；A §2：`GET /docStore/name/persona.<fqn>` 的 `data.askCollateSidebar`；404 用默认，其他错误提示 | 无 | 复刻（调研 §5 已决定纳入首版，数据存 OM docStore） | FR-040–041 / SC-002<br>测试：`test_navigation_apply`、`shell-persona` | 自动化通过（2026-12-16）；待负责人验收 |
| 定制内容：一级顺序、隐藏、移入或移出“更多”；“更多”本身可移动、隐藏；只有“更多”能有子项 | 调研 §2.4；`CustomizeAppModeSidebarPage.utils.ts` | 无 | 复刻；对话位置不是模块，不参与定制 | FR-042、044<br>测试：`test_navigation_apply`、`test_navigation_merge`、`test_shell_personas`、`shell-nav-editor`、`shell-persona` | 自动化通过（2026-12-16）；待负责人验收 |
| 不可隐藏的项 | `disablePersonaHide`，开源版无模块使用 | 无 | 复刻：全部可隐藏；D7 禁止保存全部隐藏 | FR-044<br>测试：`test_navigation_merge`、`test_shell_personas`、`shell-nav-editor` | 自动化通过（2026-12-16）；待负责人验收 |
| 定制入口与权限 | 调研 §2.4：AI 模式下为设置 → Personas → Navigation；写权限为 Document 编辑，实为管理员【推断】 | 无 | 复刻：管理员在“设置 → Persona 导航”中编辑；非管理员看不到入口；写权限须按调研 §6 第 2 项实测 | FR-043<br>测试：`test_navigation_merge`、`test_shell_personas`、`shell-nav-editor` | 自动化通过（2026-12-16）；待负责人验收 |
| 保存：已有文档 `PATCH /docStore/{id}`，否则 `POST /docStore`；重置只在前端，保存后落库 | A §4.4 | 无 | 复刻；保存后当前用户若正使用该 Persona，侧栏立即刷新 | FR-044–045<br>测试：`test_navigation_merge`、`test_shell_personas`、`shell-nav-editor` | 自动化通过（2026-12-16）；待负责人验收 |
| 新增模块追加到末尾，已删除模块丢弃 | 调研 §2.4 | 无 | 新增模块追加到末尾，未知项仅在展示时忽略，保存时原样保留 | FR-042、044<br>测试：`test_navigation_apply`、`test_navigation_merge`、`test_shell_personas`、`shell-nav-editor`、`shell-persona` | 自动化通过（2026-12-16）；待负责人验收 |
| Persona 的默认落地页、appMode（App Layout） | A §4.4 | 无 | 排除：织境只有 AI 视图；默认落地页不在计划范围 | — | — |

### 2.4 个人空间与待办徽标

| 功能或操作 | OM 版本及证据 | 织境已有能力 | 本次处理 | 对应需求与测试 | 验收结果 |
| --- | --- | --- | --- | --- | --- |
| 个人空间入口：用户卡片上的按钮，有未结任务去任务页，否则去个人空间首页 | D1 个人空间公共一节；`/inbox`、`/inbox/activity`、`/inbox/tasks` | 004 首页“审批”二级项（未开放）与首页“我的待办”面板（未开放） | 复刻入口与跳转规则；004 的“审批”二级项取消，待办入口统一到个人空间（计划 §3 008 一行：入口在个人空间） | FR-050<br>测试：`test_shell_task_count`、`shell-inbox` | 自动化通过（2026-12-16）；待负责人验收 |
| 待办徽标：未结任务数 `GET /tasks/visible?statusGroup=open&limit=1`，30 秒内不重复请求，无轮询，失败按 0 | A §2 用户卡片；D1 | 无 | 复刻；超过 99 显示 99+ | FR-051 / SC-007<br>测试：`test_shell_task_count`、`shell-inbox`、`shell-pages` | 自动化通过（2026-12-16）；云端联调 T054/T055 待执行；待负责人验收 |
| 徽标另加未读提及数（`/conversations`，已读时间存本地） | D1 | 无 | D3：首版徽标只计未结任务 | — | — |
| 个人空间页面：待办（Triage）标签 | D1 任务一节 | 无 | 骨架：042 交付页面框架与“待办”标签位置，列表与处理由 008 交付；008 合入前按 D1 处理 | FR-052<br>测试：`shell-inbox` | 自动化通过（2026-12-16）；待负责人验收 |
| 个人空间页面：活动标签 | D1 活动一节（`/v1/activity`、`/v1/conversations`） | 无 | D3：本轮不做 | — | — |
| 任务深链 `/inbox/tasks?taskId=` | D1 | 无 | 复刻路由形状，内容由 008 接入 | FR-052<br>测试：`shell-inbox` | 自动化通过（2026-12-16）；待负责人验收 |
| 个人空间权限门 `GET /permissions/user/{id}` | D1 | 无 | 由 008 决定是否需要；042 不做 | — | — |

### 2.5 BFF 公共规则（计划 §3、§6 由 042 统一实现）

| 功能或操作 | OM 版本及证据 | 织境已有能力 | 本次处理 | 对应需求与测试 | 验收结果 |
| --- | --- | --- | --- | --- | --- |
| 会话初始化：合并 OM 启动请求链 | A §0.1：`loggedInUser`（含 personas、defaultPersona、defaultDomain、domains）→ 偏好与 appConfiguration → Persona 文档（最多 3 次）→ `/permissions` → `/apps/installed` | 004 `GET /session`（用户、角色、租户） | 复刻为一次会话初始化：用户、角色、租户、Persona 列表与当前 Persona、当前领域、当前 Persona 的侧栏定制（只读一次）、权限摘要；不读 appMode、apps | FR-055 / SC-002<br>测试：`test_shell_contract` | 自动化通过（2026-12-16）；待负责人验收 |
| 当前 Persona 请求头 `X-OpenMetadata-Persona` | A §0.2、§1.1 | 005 用户委托 | 服务端会话确定当前值，身份核对前及无当前值时省略 | FR-036、056–057 / SC-006<br>测试：`test_om_client_rules`、`test_shell_persona_switch`、`test_shell_scope`、`shell-persona` | 自动化通过（2026-12-16）；云端联调 T054/T055 待执行；待负责人验收 |
| 当前领域过滤 | §1.1 领域源码 | 无 | 按请求语义注入，包含子域、无领域知识页、参考数据及选择器例外。改写：`/search/aggregate` 与 `/search/entityTypeCounts` 也并入领域条件（OM 界面只追加服务端不识别的 `domain` 参数），使 006 的筛选与类型计数和结果同范围（research R8） | FR-058 / SC-006<br>测试：`test_om_client_rules`、`test_shell_scope`、`test_shell_scope_005` | 自动化通过（2026-12-16）；云端联调 T054/T055 待执行；待负责人验收 |
| OM 服务端按已保存领域缩小列表 | `JwtFilter.java:440-463`、`ActiveDomainContext`、`EntityResource.java:797,824,846`、`DomainNavFilter`、`DomainFilterExclusions`（research R8a） | 005 列表与计数现不受领域影响 | 不改写：织境写入默认领域后，OM 对用户身份的列表请求在服务端缩小，005 连接页、计数与部分治理选项随之变化（spec FR-058 补充表）；作为 005 回归项验收（负责人确认 2026-12-16，经主协调会话转达） | FR-058 / SC-006<br>测试：`test_om_client_rules`、`test_shell_scope`、`test_shell_scope_005` | 自动化通过（2026-12-16）；云端联调 T054/T055 待执行；待负责人验收 |
| 写操作返回 202 与 `X-OpenMetadata-Pending-Change-Count`（已提交待审批）；资产增删、移动、导入导出为异步作业 | 调研 §9.1“异步与审批门” | 无 | 复刻：在公共契约中定义“已提交待审批”“异步进行中”两种结果，原型展示其公共界面反馈。plan 核对：单实体被拦截为 202 + `X-OpenMetadata-Pending-Change`（变更请求 ID），批量作业为 `jobId` + `X-OpenMetadata-Pending-Change-Count`（research R9） | FR-060–061<br>测试：`test_om_client_rules`、`test_shell_contract`、`shell-feedback` | 自动化通过（2026-12-16）；待负责人验收 |
| 复刻页面一律以当前用户身份访问 OM | 调研 §8 安全注意 | 005 `OmClient` 已按用户委托 | 对应：沿用 | FR-059<br>测试：`test_shell_scope` | 自动化通过（2026-12-16）；待负责人验收 |

### 2.6 文案拆分

| 功能或操作 | OM 版本及证据 | 织境已有能力 | 本次处理 | 对应需求与测试 | 验收结果 |
| --- | --- | --- | --- | --- | --- |
| `zh-CN.ts` 按模块拆分 | 计划 §6（织境工程约定，无 OM 对应） | 单一文件 116 行 | 042 实现阶段完成，不影响界面，不在原型中体现 | FR-065 / SC-010<br>测试：`i18n-split` | 自动化通过（2026-12-16）；待负责人验收 |

### 2.7 实施回填说明（T056，2026-12-16）

- “对应需求与测试”中的测试名：`shell-*`、`navigation`、`i18n-split` 位于 `apps/web/src/__tests__/`；`test_*` 位于 `services/bff/tests/unit/`，
  `test_shell_contract` 位于 `services/bff/tests/contract/`。“自动化通过”指开发机上的单元、组件与契约测试，真实 OM 与云端联调见 T054、T055。
- **research R8 取舍**：`/search/aggregate` 与 `/search/entityTypeCounts` 也并入领域条件。OM 界面对这两个 GET 只追加服务端不识别的 `domain` 参数，
  因而筛选计数与结果的领域范围不一致；织境使 006 的筛选计数、类型计数与结果在同一领域范围内一致。属于“改写”，已记入 acceptance 已知限制。
- **research R13 取舍**：领域选择器一次取完 `GET /domains/hierarchy`（每页 100 条，分页到 `paging.total`），在浏览器内按名称过滤，
  不照搬 OM 的 `search/query?index=domain` 搜索。适用于当前少量岗位领域；超过 500 个领域时改为服务端搜索，已记入 acceptance 已知限制。
- **实施中修正**：编辑器的 Persona 列表取 OM 中的全部 Persona（新增 `GET /bff/v1/shell/personas`，仅管理员），与 OM“设置 → Personas”一致；
  首版曾按原型只取本人持有的 Persona，经主协调会话复核后修正（044 平台管理员通常不持有 Persona）。

## 3. 路由与实体跳转方案（建议，随原型评审）

| 路径 | 页面 | 侧栏选中 | 来源 |
| --- | --- | --- | --- |
| `/` | 重定向到 `/home` | 首页 | 004 沿用 |
| `/home` | 首页 | 首页 | 004 |
| `/assets`、`/assets/:type/:fqn` | 探索、资产详情 | 探索 | 006 沿用 |
| `/assets/sources/*` | 数据源管理 | 连接 | 005 沿用（D4 方案甲）；方案乙为新建 `/connections/*`，旧路径重定向 |
| `/governance` | 重定向到术语库 | 治理 | FR-011 |
| `/governance/glossary`、`/governance/ontology`、`/governance/classifications`、`/governance/metrics`、`/governance/workflows` | 治理各页 | 治理 → 对应二级项 | 新增；OM 对应 `/glossary`、`/governance/ontology`、`/tags`、`/metrics`、`/workflows`，织境统一放在 `/governance/` 下 |
| `/context-center/overview`、`/context-center/ai-context`、`/context-center/articles`、`/context-center/files`、`/context-center/memories`、`/context-center/archive` | 上下文中心各页 | 上下文中心 → 对应二级项 | 新增；与 OM 相同，仅 OM 的 `documents` 改为 `files`（织境称“文件”） |
| `/context-center` | 重定向到概览 | 上下文中心 | 新增 |
| `/inbox`、`/inbox/tasks`（`?taskId=`） | 个人空间 | 无一级项选中；个人空间按钮选中 | 新增 |
| `/agents`、`/agents/new`、`/approvals` | 旧入口 | — | 取消：`/approvals` 重定向 `/inbox/tasks`；`/agents*` 由侧栏顶部对话位置接管，007 重做前显示“未开放” |
| 术语、标签详情 | 006 现为 `/assets/glossaryTerm/:fqn`、`/assets/tag/:fqn` 只读详情 | 探索 | D8：最终路由由 033、032 确定。建议 033、032 交付后迁到 `/governance/glossary/:fqn`、`/governance/classifications/:fqn`，旧路径重定向；042 不迁移 |
| 资产详情（无模块归属的共享页） | OM：保持上一个模块的二级面板（A §2） | 探索 | 织境资产详情固定归探索 |

## 4. 原型评审候选与决定（最终取舍见开头确认记录）

| 编号 | 事项 | 选项 | 建议 |
| --- | --- | --- | --- |
| D1 | 未交付页面的展示方式（计划 §3 末段） | 甲：显示二级项，进入后为“未开放”页，注明交付特性；乙：隐藏，相应特性合入时再出现 | 甲：信息架构一次可见，便于其他特性原型引用；原型工具栏可切换对比 |
| D2 | 未交付的上下文中心快捷操作 | 跟随 D1；或在全部交付前整块隐藏 | 跟随 D1 |
| D3 | 个人空间的“活动”标签与提及计数 | 甲：本轮不做，徽标只计未结任务；乙：纳入 042 或另立特性 | 甲 |
| D4 | “连接”的路径 | 甲：沿用 `/assets/sources/*`；乙：新建 `/connections/*` 并重定向旧路径 | 甲：深链不变，改动最小 |
| D5 | 006 顶栏搜索框的位置 | 甲：移入探索页自身页头（与 OM AI 外壳无顶栏一致）；乙：保留仅在探索与连接页出现的顶栏 | 甲 |
| D6 | 404 页面 | 甲：沿用 004 带外壳的 404，增加“探索”按钮；乙：按 OM 不带外壳 | 甲 |
| D7 | 某 Persona 把所有一级项都隐藏 | 甲：允许，侧栏只剩对话位置与用户卡片；乙：保存时至少保留一项 | 乙（OM 行为未核实，原型按乙示意） |
| D8 | 术语、标签详情的最终路由 | 见第 3 节 | 由 032、033 实施，042 只定方案 |
| D9 | 普通业务用户能否进入织境 | 004 只允许管理员与 AI 工程师；AI 视图面向更多岗位 | 042 不改；由 044 的角色方案决定，原型按 004 现状 |
| D10 | 登录后默认的“当前 Persona”（044 实测提出：只经团队继承时 `defaultPersona` 为空） | 见下方 4.1 | **已决定（负责人 2026-12-16）：丁**；只持有一个 Persona 时直接使用 |
| D11 | 侧栏风格（负责人提出：现状颜色太深） | 现状：深色 `#18243b`；A：浅色侧栏；B：A 加浮起的内容卡片；C：降低浓度的 slate 深灰。说明见 4.2 | **已决定（负责人 2026-12-16）：沿用现状深色 `#18243b`**。**2026-12-17 负责人云端验证后修订：浅灰底上两块白色悬浮区域（菜单区、内容区），图标条去掉展开按钮，见 4.2 末** |

### 4.1 D10 候选规则

**决定（负责人 2026-12-16，经主协调会话转达）：丁。** 首次进入时持有多个 Persona 且 `defaultPersona` 为空的用户须选择，选定后写为本人 `defaultPersona`，之后每次切换同样写入；可点“稍后”。只持有一个 Persona 的用户直接使用该 Persona。以下为评审时的候选记录。

OM 事实（只读源码）：

- 用户持有 Persona 的途径有三：本人 `personas`、本人 `defaultPersona`、所属 Group 团队的 `defaultPersona`（继承）。
- OM 界面的当前 Persona：本标签页会话中保存的选择（须仍为持有的 Persona）优先，否则取 `defaultPersona`；两者都没有时为空，界面不带请求头（`useApplicationStore.ts:72-103,273,308-337`）。OM **不会**自动选用继承来的 Persona，哪怕只有一个。
- 后端在没有或请求头无效时取：用户 `defaultPersona` → 系统默认 Persona → 无（`UserRepository.java:838-848`；`SubjectContext.java:63-75`）。OM MCP 的 `get_persona_context` 也按此取 Persona（调研 §3.1），即 Agent 在不带请求头时看到的上下文取决于 `defaultPersona`。
- 用户可以把**自己的** `defaultPersona` 设为已持有的 Persona（含团队继承来的），不需要管理员（OM `docs/decisions/2026-11-03-only-admins-assign-personas.md`）；`PATCH /users/{id}` 由织境 BFF 以用户委托身份调用即可。

各候选在“只持有一个 Persona”时的处理相同：建议直接使用该 Persona（与 OM 不同，OM 此时为空），一并请负责人确认。下表针对持有两个及以上、`defaultPersona` 为空的用户。

| 候选 | 规则 | OM 依据 | 影响 |
| --- | --- | --- | --- |
| 甲：照搬 OM | 当前 Persona 只存在本次会话（织境存于 BFF 会话）；没有选择时为“未选择”，侧栏用默认导航，OM 请求不带 Persona 头 | `useApplicationStore.ts`；后端回落规则 | 不写 OM；每次新会话都要手动选，未选前 AI 上下文回落到系统默认 Persona 或无；与 OM 行为一致 |
| 乙：记住上次选择 | 用户切换 Persona 时同时把它写为本人的 `defaultPersona`；下次登录直接使用。首次（从未选过）仍需按甲或丁处理 | OM ADR：本人可设已持有的 Persona 为默认 | 切换变成一次写操作（OM 的切换只写会话）；跨设备、跨会话一致；也改变 OM MCP 等不带请求头的调用方取到的 Persona（Agent 默认上下文随之变化，需评估是否可接受）；写入失败须有提示 |
| 丙：团队配置的优先级 | 由部署配置（044 的 `tools/om_config.py` 或 BFF 配置）为各岗位 Group 定优先级；`defaultPersona` 为空时 BFF 取优先级最高的持有 Persona，可选是否写为 `defaultPersona` | OM 无团队优先级字段（team.json 只有每个 Group 一个 `defaultPersona`），需织境配置 | 结果确定、无需用户操作；多一份需要维护的配置（不新增持久化实体，宪法 VII 可满足）；岗位变化时需同步调整；不写回时与甲一样只影响织境 |
| 丁：首次进入要求选择 | 持有多个且 `defaultPersona` 为空时，进入工作空间先弹出“选择 Persona”；选择后写为 `defaultPersona`（同乙），允许“稍后”（退回甲的“未选择”） | 同乙；OM 无此界面 | 首次多一步操作，之后同乙；用户明确知道自己处于哪个视角；“稍后”的用户每次进入都会再被询问，需定频率 |

原型：评审工具栏“D10”可切换甲、乙、丙、丁，配合“模拟首次登录”查看首次进入时的状态。

### 4.2 D11 侧栏风格

**决定（负责人 2026-12-16）：沿用现状深色 `#18243b`。** 原型已去掉 A、B、C 与切换项（对比版本见提交 `cf9ce3c`）；保留细节中适用于深色的部分：图标 1.5px 细线条、间距取 4 的倍数、选中指示条 2px；用户卡片仍为白色块。`--ctx-nav` 不变，因此不影响 `packages/ui`、004 与登录页。

以下为评审时的选项记录。负责人 2026-12-16 经主协调会话提出：侧栏颜色太深，希望更像现代软件。评审时原型可切换四种：

| 选项 | 做法 |
| --- | --- |
| 现状 | 深色 `--ctx-nav: #18243b`，选中项高亮底色，用户卡片为白色块 |
| A：浅色侧栏 | 主栏为很浅的灰底，右侧 1px 分隔线；图标与文字为中灰；选中项为浅主色底加主色文字，与二级面板一致；用户卡片与侧栏同色，悬停高亮 |
| B：A 加浮起的内容卡片 | 应用底色为浅灰，侧栏与二级面板直接画在底色上；内容区为白色圆角面板，带极淡阴影，四周留 8px |
| C：降低浓度的深色 | 偏中性的 slate 深灰 `#1e293b`，饱和度更低；选中项用半透明白色淡高亮；用户卡片不再是白色块 |

四种共同的细节：图标统一为 1.5px 细线条；间距统一取 4 的倍数；选中指示条在现状中减为 2px，A、B、C 中去掉（以选中底色表示）；A、B、C 的侧栏不用大块填色。各方案沿用织境视觉体系（ADR-0003 与 `packages/ui/src/tokens.css` 的主色、圆角、字体），不照搬 OM 样式。

可读性：按 WCAG 计算的主要文字对比度，现状、C 的正文约 10:1、次要文字约 5.6:1；A、B 的正文约 7:1、次要文字约 5.2:1；A、B 的选中项（主色字在浅主色底上）为 4.52:1，且为加粗，均不低于 AA 的 4.5:1。

影响范围：`--ctx-nav` 是 `packages/ui/src/tokens.css` 中的共享样式变量，登录页主题也在使用。选定后对 004 现有页面与登录页的影响，在 042 的 spec 中再说明；本次只改原型，不改 `packages/ui`。

## 5. 实测待办（须经主协调会话预约云端环境）

1. 在运行中的 2.1.1 上分别以管理员、普通用户进入 AI 模式，核对第 2 节各行（计划 §9、调研 §6 第 1 项）。
2. 非管理员读写 `persona.<fqn>` docStore 文档的实际权限（调研 §6 第 2 项）；侧栏定制首版只对管理员开放。
3. 普通用户以委托令牌调用 `GET /tasks/visible?statusGroup=open&limit=1`、`PATCH /users/{id}`（`/defaultDomain`）、`GET /domains/hierarchy` 的结果。
4. 带 `X-OpenMetadata-Persona` 头与 `domain` 参数时，现有 005、006 页面所用接口的结果变化（回归风险）。
5. Persona 与领域的真实数据依赖 044；在此之前原型中的 Persona、领域名称均为示例。

**修订（负责人 2026-12-17，云端验证 042 时提出）**：

- 视觉：“一级导航深色比较丑”，改为浅灰底加悬浮感。负责人原话：“一级和二级菜单是一个白色悬浮区域，内容区是一个白色悬浮区域”。实现为应用底色 `--ctx-background`，菜单区（主栏与二级栏）与内容区各为一块白色圆角面板（`--ctx-radius`、极淡阴影、四周 8px），主栏与二级栏之间 1px `--ctx-border`；悬停浅灰，选中浅主色底加主色文字，一级选中指示条 2px 保留。接近上表方案 B，区别是侧栏也是白色面板而非画在底色上。`--ctx-nav` 不变，不影响 `packages/ui` 与登录页。
- 交互：“收起后不要再有打开按钮，相关操作直接点击对应功能”。图标条去掉展开按钮；点击有二级导航的一级模块时主栏不展开、展开二级栏并进入页面，点击无二级导航的模块时展开主栏；二级栏收起后只能点主栏模块图标重新展开；窄屏点击无二级导航的模块不展开主栏。写入 spec FR-003、FR-005、FR-015。原型不改，以 spec 文字为准。
- 跳动（同日）：“点击一级菜单打开二级菜单时界面会跳一下”。负责人选 A + B：图标条与展开主栏的品牌区、对话位置等高，一级图标位置不动；二级栏改为 172px，使图标条加二级栏与展开主栏同为 236px，内容区不左右移动。写入 spec FR-007。
- 一级菜单底色（同日）：“一级菜单增加浅灰色悬浮效果，类似于当前选中的背景颜色”，负责人确认指一级菜单整列浅灰底。主栏 `#f2f4f7`、悬停 `#e5e9ef`、选中 `#e2eafc` 配 `--ctx-primary-hover` 文字；二级栏保持白底。写入 spec FR-005。
- 二级图标条（同日）：负责人要求“二级菜单收起后的图标从上到下排列”“收起后最上方应该有打开按钮”。二级图标条恢复顶部展开按钮（主栏图标条仍无），图标顶端对齐。写入 spec FR-015。
- 二级栏宽度（同日）：负责人认为 172px“太窄”，要求增加到 1.3 倍，取 224px（4 的倍数，即原型宽度）。方案 B 的“菜单区等宽”随之取消，纵向对齐（方案 A）保留。写入 spec FR-007。
- 探索页页头（同日）：负责人要求去掉“添加数据源”按钮与“数据源管理”导航按钮，数据源管理只从一级导航“连接”进入；零资产空状态说明改为指向“连接”。写入 spec FR-004。

### 5.1 接口层只读核对结果（2026-12-16 07:37:18–07:37:21 UTC，DOKS 云端环境 OM 2.1.1）

方式：经主协调会话安排、负责人批准，按 OM 自身登录流程（`/api/v1/auth/login` → Keycloak 表单 → `/callback` → `#id_token=`）以测试账号登录，之后只发 GET；令牌未打印、未保存。
登录本身会更新最近登录时间、写登录审计、建刷新令牌并按令牌同步角色（OM `AuthenticationCodeFlowHandler.java:650-682`），已事先告知主协调会话。
admin1 共登录 2 次（第一次因核对脚本自身错误中断，发生在普通账号登录之前）；engineer1 登录 1 次；user1 在 OM 中不存在，按约定跳过，未登录。
`t044-` 前缀数据只计数：该时间点 Persona 中 0 个、相关账号所属团队中 0 个。

| 核对项 | admin1 | engineer1 | 结论 |
| --- | --- | --- | --- |
| 登录前后 roles / isAdmin / teams | 不变：`[]` / true / `admin` | 不变：`[]` / false / `ai-engineer` | 角色同步未改变数据；直接角色为空，角色经团队继承（`ContextureSourceManager`、`DataConsumer`） |
| `loggedInUser` 的 personas、defaultPersona、defaultDomain、domains | 均为空 | 均为空 | 目前没有任何 Persona 与默认领域；原型中“没有 Persona”就是现状，真实数据待 044 |
| `GET /personas` | 200，0 个（排除 t044- 后） | 200，0 个 | 无法核对 Persona docStore 文档与侧栏定制的读写（调研 §6 第 2 项仍待实测，需 044 建好 Persona 后再做） |
| `GET /users/{id}/preferences` | 200，空 | 200，`appMode=ai` | engineer1 此前已有人勾选过“以 AI 模式打开”；与织境无关（织境不提供模式），仅供负责人目测时参考 |
| `GET /system/settings/appConfiguration` | 200，无 `defaultAppMode` | 同左 | 组织默认未设：admin1 进入 OM 默认为 Classic，目测时需手动切到 AI 模式 |
| `GET /domains/hierarchy` | 200：`DevTestProduction`、`DevTestQuality` | 同左 | 领域接口对普通账号可用；现有 2 个领域为既有开发数据，正式清单由 044 确定 |
| `GET /tasks/visible?statusGroup=open&limit=1` | 200，total=0 | 200，total=0 | 待办徽标接口可用；当前无未结任务（徽标的 0 状态） |
| 上下文中心 4 个计数（文章、文件、归档、记忆） | 均 200，均为 0 | 同左 | 计数接口对普通账号可用；文件接口在列表层面不依赖对象存储 |
| `GET /apps/installed` | 200，8 个内置应用 | 同左 | 无插件类应用，外壳扩展点为空，与调研一致 |
| `GET /system/version` | 2.1.1 | 2.1.1 | 一致 |
| `GET /permissions?limit=100` | persona、document、user 等资源含 Create/EditAll | 同样含 persona、document 的 Create/EditAll，user 的 EditRole/EditTeams | **未定论**：汇总时把 `allow` 与 `conditionalAllow`（附条件，如“仅所有者”）合并统计了，不能据此判断非管理员能否写 Persona 文档。需重跑一次区分两者，或在 044 建好 Persona 后直接实测 |
| 带 `X-OpenMetadata-Persona` 头 | 未测（无 Persona） | 未测 | 待 044 |

后续安排（主协调会话 2026-12-16 决定）：权限一项不补跑，待 044 正式建好 Persona 后，与 Persona 请求头、侧栏定制读写的实测一并进行，届时 `allow` 与 `conditionalAllow` 分开统计。

对原型的影响：本轮核对与原型没有冲突，暂不需要回写原型。原型中 Persona 的“拥有两个”与侧栏定制为评审示意，真实效果须在 044 建好 Persona 后再核对。

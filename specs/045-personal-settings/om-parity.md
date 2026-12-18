# 045 个人中心与设置 · 源码对照与原型评审

## 2026-12-18 统一澄清

产品负责人确认两项均选 A。045 仅在[规格澄清记录](spec.md#clarifications)登记 Q045-01 和 Q045-02 各一次。跨特性联动按[联合评审记录末节](../phase2-prototypes/batch-1/review.md)引用。

**当前版本** 主工作区 [review.html](../phase2-prototypes/batch-1/review.html) 与 review.md 已原样同步。当前 HTML SHA-256 为 `e7298ff621ff66e9264128308f99f754fca566cf9e76e9bbff43a0e60677e609`，与“2026-12-18 统一澄清”末节标注一致。首次同步通知所列 `4604f64cd236d246d616d2f6e090b3e0fe46ba244b5efc682826daa335612fd4` 为中间版本。其后主工作区补充 Q4 对取消操作和已达目标的过期确认处理。以下保留初版及规格审核整改的历史指纹。

| 归属 | 规格依据和复验路径 | 来源及验证边界 |
| --- | --- | --- |
| 045 Q1 | FR-006、010、011，故事 2 场景 6–7，SC-003。在[个人资料](prototype/index.html#profile)选“并发修改”，分别改写、清空简介后保存。旧稿仍可查看，提示另一窗口已更新，禁止继续保存。主动重新读取前说明将放弃草稿。重读后显示最新值，修改后才可保存。普通失败保留直接重试 | 分项与联合稿 `editBio`。OM 2.1.1 J/resources/teams/UserResource.java:1279–1305,1343–1345 及 J/resources/EntityResource.java:1341–1381 展示补丁及条件写入链路。离线仅模拟冲突，真实双窗口并发保护、清空及不同字段互不覆盖待验证 |
| 045 Q2 | FR-008，故事 2 场景 1、8，SC-003。管理员正常场景仅展示已验证的非技术联系地址。依次切换“邮箱未验证”“邮箱验证未知”“技术邮箱已验证”“邮箱缺失”，均显示“未提供联系邮箱” | 分项与联合稿 `contactEmail`。S/entity/teams/user.json:97–100,181–184 的 email 和 isEmailVerified，B/adapters/om_users.py:32,104–114 的技术建档地址。实际验证标记可读性与技术地址识别待联验，无法确认不显示 |
| 联动 046 Q3、Q4 | 045 FR-014、故事 4 场景 9、SC-005 关联 046 FR-004、010。选“Persona 重名”检查持有、当前、默认、切换、独立导航、成员引用与确认对象。也可在管理页将两个不同固定名的显示名改为同名，退出演示后重新进入复核首次选择。管理列表保留固定名。过期默认确认不得直接提交 | 分项 `personaLabel`、`setDefault`。初次选择复验前确保本人有多个持有项且没有有效本人默认，例如将本人默认项设为系统默认。完整跨页识别、真实写权及多管理员并发归 046 联验 |
| 联动 047–049 | Q5 完整可见团队路径、Q6 每次最多浏览前 10000 条及完整统计、Q7 扩展文本仅去首尾空白，见各自规格。045 资料内可验证文本值保留中间空格、纯空白清空，简介不受影响 | 分项 `editVal`。团队路径和检索窗口分别在联合稿“上级受限”“超出上限”复验，045 未增加树或检索业务能力 |

## 确认记录（历史）

**产品负责人于 2026-12-18 确认第一批五项细化取舍，并授权开始编写规格。** 整体原型提交 `641f5d0`。已确认联合评审稿 `specs/phase2-prototypes/batch-1/review.html` 尚未提交，SHA-256 为 `293cc61ee75e48f4006a8d7b20d17e4af5053673536cb7a7ad8390f3017aca2b`，已与主工作区文件核对。

045 维护外层门禁、菜单、容器、返回、资料、本人权限和偏好。姓名、OM 首选名称和邮箱只读，基本资料仅可编辑简介，个人扩展值归 049。显式深链和换身份清空返回历史，当前 Persona、本人默认和系统回退按 042 FR-031、033、036 区分。以负责人最新通知、联合评审稿和[规格](spec.md)为准。下文保留确认前的调研原文及当时行号，其中待审状态、后续步骤和待协调建议仅反映当时进度。

## 2026-12-18 规格审核整改（历史）

产品负责人同意审核建议，主协调下发 R01–R04、默认值回归及 042 独立入口反例。保留以上首次确认记录。[联合稿](../phase2-prototypes/batch-1/review.html)和[评审记录末节](../phase2-prototypes/batch-1/review.md)已从主工作区原样同步，修订稿待复核提交。当时联合 HTML SHA-256 为 `f73e788dcfe89bd5209cfa046b6ebb0f8e6b4a67eb28c04ffa4b625a0bd80bc4`。本节按函数名引用修订稿，下文 H 行号仍指历史版本。源码根沿用原始调研表。

| 项目 | 决定及复验步骤 | 依据 |
| --- | --- | --- |
| R01 · FR-001–004 | 逐一选择四种评审身份，分别查看工作空间和直达 [导航](prototype/index.html#navigation)、[管理](prototype/index.html#personas)。仅织境管理员在“无本人查看权”下从菜单设置只进入导航。选择目标修改顺序，核对保存后再打开。换“无本人查看权且拒写”重试，提示拒绝，取消后配置不变。仅 OM 管理员无详情定制，双管理员两条路径指向同一编辑器 | 联合稿 `can`、`nav`、`personaPage`、`editNav`。主协调补充无本人 ViewAll 时保留原授权。042 FR-043–045，W/PersonaNavEditor.tsx:253–266,346–368，B/api/shell.py:280,304–312。织境角色不能证明本人 OM 写权 |
| R02 · FR-006、007、011 | 编辑简介后分四次用 Esc、取消、子窗关闭、子遮罩退出。每次重开核对原文，检查下层无动作。部分失败首次保存留稿，重试后读回。新链接或换身份清理草稿与旧栈 | 联合稿 `pop`、`dismiss`、`editBio`、`openHash` 及键盘和遮罩处理。P/Profile/components/InlineEditCard.tsx:94–116。子窗丢弃规则来自负责人决定 |
| R03 · FR-018、021 | 两个标签分别输入“检验”、类型选“表”，再切域。正常时保留原标签关键词与类型，清空旧选择并更新结果。部分失败时保留旧域及旧状态。“切域后无权”不得展示原数据，换身份不得恢复。团队目录不缩小，团队资产按领域只读。列与表分开，列不因父表关系重复计数或获得关注按钮 | 042 FR-037、038、058，W/DomainPicker.tsx:55–66，联合稿 `setAssetDomain`、`myData` 及评审记录第 2、3 项。按 048 FR-009、014 协调恢复。047、048 验证纯标签、混合索引、无领域页面和表列结果 |
| R04 · FR-007、012、013 | [权限](prototype/index.html#permissions)正常加载后切“部分失败”或“摘要撤权”，核对隐藏全部旧统计及策略，仍可看成员关系。切“无权限”后成员关系也清除。重获权限再读 | 联合稿 `permissions`。P/Profile/tabs/PermissionsTab.tsx:151–187 和 J/resources/permissions/PermissionsResource.java:296–315 表明摘要独立读取。撤权清理依据 R04 |
| 默认值 · FR-014–017 | 重置后管理员个人默认是第一项 A。管理中将第二项 B 设为系统默认，资料内切 B，只提示“已切换”，资料默认未设置，头像菜单当前 B。退出演示再进入要求选择。稍后将系统默认改成 A，再退出进入。样例按本人详情仍返回 B 的分支演示，若实际返回 A 或空则仍无有效默认 | 联合稿 `choosePersona`、`profile`。042 FR-031、033、036，B/adapters/om_shell.py:59–83,282–302，J/jdbi3/UserRepository.java:2238–2266。原本无显式默认与已有默认时底座处理不同，两者都必须用最新读回值与系统默认比较 |

**复验边界** 分项原型 `personalAccess`、`navigationPage`、`saveNavigation`、`setAssetDomain`、`resumeDemo` 补充受限身份、拒写、恢复和重登分支。四种身份沿用两份示例资料。单文件模拟重新加载与授权，不提供真实分页、异步竞态、完整索引类型或真实身份重登。后续须验证拒绝写入后的读回、撤权后迟到响应、重载清除分页、不同索引领域范围与登录详情，不以离线结果代替联验。

## 原始调研记录

整体原型于同日由产品负责人确认，范围见 [第一批确认记录](../phase2-prototypes/batch-1/README.md)。[离线评审入口](prototype/index.html#profile) 默认进入个人资料。

- 工作树 `/root/src/OntoContexture-worktrees/045-personal-settings`，实际分支 `045-personal-settings`，起始 HEAD `219153a8b42bf65c5d83cf119ff91176bb07620f`，起始工作区干净，无既有 045 目录或特性指针。
- 原型直接派生自 `641f5d0cb76fbb2f0d32386cc49413ccae5fc1f2:specs/phase2-prototypes/batch-1/index.html`（下称 H），blob `a52a6b4343b635105b54f7d193c7041c18e3f40f`。保留样式、示例身份、评审栏、菜单顺序、分区显隐、弹窗、手机导航和返回逻辑。其他特性沿用整体演示。
- 范围依据为 `specs/Phase2-特性列表与开发计划.md:28,67-78,88-94,175-184,206` 和 `specs/Phase2-个人中心与工作空间设置实施建议.md:15-19,26-29,38-41,50-56`。调研只读本地代码，未连接任何服务。以下路径行号相对各自基线。

| 缩写 | 源码根 |
| --- | --- |
| OM | `/root/src/OntoContexture/third_party/openmetadata/src`，2.1.1，`69b4f4211cb35ae92d48a50c3f1d3da073520db7` |
| U | OM 下 `openmetadata-ui/src/main/resources/ui/src` |
| P | U 下 `components/discovery/personal-space` |
| J | OM 下 `openmetadata-service/src/main/java/org/openmetadata/service` |
| S | OM 下 `openmetadata-spec/src/main/resources/json/schema` |
| W、B | 织境 `apps/web/src/shell`、`services/bff/src/contexture_bff` |

## 共用约定（供 046–049 接入，050 仅占位）

045 维护头像菜单、模态容器、分区入口、权限拦截和返回。各特性维护内容、内部状态及操作权限。下列锚点是已确认的离线入口，不预定生产 URL 或 BFF 契约。

| 入口与归属 | 复用行为与边界 | 直接依据 |
| --- | --- | --- |
| 045 用户菜单 `#menu` | 资料头 → 当前领域 → 当前 Persona → 我的数据与关注 → 设置 → 退出。资料头进 `#profile`，设置进 `#preferences`。切换器仅示例，退出仅结束织境会话。独立个人空间按钮仍归 008 待办 | H:1243-1249,1380-1411，P/AIUserMenu/AIUserMenu.tsx:421-424,529-533,609-611,663-667，W/UserMenu.tsx:30-39,84-141,182-185 |
| 045 账户 | 个人资料、`#permissions`、偏好设置。资料内查看权限进入相同分区，查看团队带入 047 团队选中态 | H:1250-1265,1412-1460,1738-1743，P/Profile/profileNavConfig.tsx:160-195 |
| 046 工作空间 `#personas` | OM 管理员可见。无管理权仍可切换已持有 Persona。导航编辑沿用 042 另行授权 | P/Profile/profileNavConfig.tsx:257-269，H:1193-1202,1380-1398，B/api/shell.py:248-257,280,304-312 |
| 047 工作空间 `#members` | OM 管理员或用户、团队任一可看。内部按两项权限分别过滤。资料跳团队也要核对团队权。示例两人都可看成员 | P/Profile/profileNavConfig.tsx:271-283，P/Profile/tabs/members/Members.utils.ts:497-515，P/Profile/ProfilePage.tsx:123-138 |
| 049 工作空间 `#properties` | 定义入口取 Type 查看权。资料底部展示用户扩展值，值编辑与定义读写分开核权，归 049。示例工程师无定义入口 | P/Profile/profileNavConfig.tsx:285-294，S/entity/teams/user.json:210-214，H:1458-1478,1490-1506 |
| 048 `#assets` | 头像菜单独立面板，共用容器但不显示设置侧栏。保留侧栏底部评审快捷入口。列表、当前领域范围、关注及摘要归 048 | H:1247-1265,1317-1333,1854-1889，P/PersonalSpaceModal/PersonalSpaceModal.tsx:76-100 |
| 050 功能 | 仅管理员示例显示禁用的“治理设置 · 第二批”，无本批深链 | H:1165-1172,1264 |

**打开与退出。** H:1266-1333,1342-1366,1891-1930 保留 pathname、查询串和背景滚动。无锚点或未知值回资料。跨分区切换记录前页、详情、标签、查询、类型、选择与滚动。返回按钮弹一层，Esc 依次处理子弹窗、移动导航、详情、前页，无前页则关闭。从菜单进入后可返回菜单。右上角关闭或点击外层遮罩直接回背景，子弹窗遮罩只取消子弹窗。切换评审身份清栈，原分区不可见时回资料。生产需回归背景真实筛选、选中与焦点，静态背景只演示位置。

**入口与直达共用权限判断。** P/PersonalSpaceModal/PersonalSpaceModal.tsx:42-73,96-100 将资料和我的数据都放在同一门禁下。P/PersonalSpaceGate/PersonalSpaceGate.tsx:38-70、U/utils/PermissionDerivation.ts:95、U/rest/permissionAPI.ts:34-42、J/resources/permissions/PermissionsResource.java:125-155 对应 OM 管理员或本人 User UUID 的 `GET /v1/permissions/user/{id}` 返回 ViewAll。再按分区过滤，加载未完成时不提前显示受限内容，隐藏项直达也拦截（P/Profile/ProfilePage.tsx:151-199,268-290）。门禁请求失败时 OM UI 回默认权限，不能据此推断服务端实际拒绝原因。

**异常。** H:1193-1196,1226-1242,1317-1341 的两个身份仅代表两组固定权限。正常、空数据、部分失败、加载失败、无权限、待配置均可切换。部分失败保留已读内容并可重试，加载失败可重新加载，无权不渲染内容。评审切换不能证明真实账号有权。生产不得用演示值补失败结果。

## 045 资料、权限与偏好

| 核对项 | 源码事实和本轮决定 | 证据 |
| --- | --- | --- |
| 身份和读取 | 登录显示名、用户 ID、租户、角色沿用会话。本人走 `GET /v1/users/loggedInUser`，由 OM 从当前主体解析。按需取 profile、roles、teams、personas、defaultPersona、domains、extension。OM 还请求活动与登录时间，本轮不增加。所属领域独立于当前浏览领域 | B/api/shell.py:44-52,92，W/UserMenu.tsx:30-32,84-98，U/hooks/discovery/personal-space/useUserProfile.ts:32-42,57-67,102-111，J/resources/teams/UserResource.java:191,613-653，S/entity/teams/user.json:45-56,69-72,97-100,115-118,132-148,169-188,210-214 |
| 首选名称、邮箱 | 新增只读 OM 首选名称及缺失态，登录姓名保持原样。OM 编辑名称会去首尾空白、禁止空值或未改动保存。044 建档拼接技术邮箱，后续同步团队。原型管理员展示示例邮箱，工程师展示未提供联系邮箱。实际无可信联系邮箱时不展示技术地址 | P/Profile/ProfileDetailsPanel.tsx:98-102,131-150，P/Profile/components/PreferredNameRow.tsx:39-64，B/adapters/om_users.py:32,104-114,161-181 |
| 简介 | OM 对未删除的本人或有 EditAll 者给出编辑态。description 是 Markdown 字符串。沿用纯文本弹窗和转义显示，保留换行，移除简介专用的 180 字演示限制，不擅自裁剪。未改禁保存，可清空。部分失败场景每次打开首次保存模拟失败，保留草稿，再次保存成功。失败次数仅用于演示 | S/type/basic.json:157-161，P/Profile/components/UserDescriptionRow.tsx:36-68、InlineEditCard.tsx:94-116，U/hooks/discovery/personal-space/useUserProfile.ts:145-161,199-209 |
| 写入边界 | OM UI 只对变更字段生成 JSON Patch。服务端 `PATCH /v1/users/{id}` 检查本人、特权路径及通用操作权限，编辑他人另需 EditAll。后续仅由 BFF 以本人委托确定本人 UUID、构造单字段补丁和读回，不透传目标或任意操作。生产开放简介与首选名称编辑均待验证 | U/rest/userAPI.ts:68-77,92-100，J/resources/teams/UserResource.java:1280-1346，J/resources/EntityResource.java:1358-1381 |
| 本人权限 | 成员关系读 teams、roles、inheritedRoles。摘要另取 `GET /v1/permissions/debug/me`，使用请求主体，无须前端传用户名。区分直接角色、团队角色及策略、其他继承来源。演示保留团队继承路径，新增规则数，按种子策略展示操作名。部分失败隐藏整组摘要和计数，保留成员关系，允许重试 | P/Profile/tabs/permissions/MembershipSection.tsx:33-66，P/Profile/tabs/PermissionsTab.tsx:131-175,180-225，U/rest/permissionAPI.ts:173-187，J/resources/permissions/PermissionsResource.java:260-315，J/security/policyevaluator/PermissionDebugInfo.java:16-89 |
| 统计口径 | 角色、策略、团队按名称去重，规则沿各来源累加。允许和拒绝分别收集规则操作，可能重叠。原型按一条团队角色来源举例，不把管理员身份换算成操作全集。摘要不判定目标资产或数据库权限 | J/security/policyevaluator/PermissionDebugService.java:246-314，OM/openmetadata-service/src/main/resources/json/data/policy/DataConsumerPolicy.json:9-52 |
| 紧凑侧栏 | OM 使用设备本地布尔偏好，缺省展开，派发事件即时应用。复用原型按示例身份保存，手动折叠不修改偏好。新增存储写失败提示，当前页仍生效。无服务端偏好写入 | P/Profile/tabs/preferences/PreferencesPanel.tsx:30-42,86-93，U/components/platform/ai-shell/Sidebar/sidebarPreference.utils.ts:19-53，H:1551-1573,1926-1930 |

## 042 差异与待协调项

| 既有条款 | 045 接入与回归 |
| --- | --- |
| FR-003（042 spec:174） | 新增偏好入口。图标条、悬停、手动临时状态和个人空间入口保留 |
| FR-015（042 spec:210-219） | 原普通宽度无二级默认展开，窄屏 ≤850px、模块切换、二级联动见 W/useCollapse.ts:6-37,48-69。紧凑开启时主栏默认图标化。显式点击一级模块与偏好优先级、同浏览器多账号隔离请统一确认。OM 单键与演示分身份有差异 |
| FR-028（042 spec:240） | 资料头可点，新增我的数据与关注，设置向有权普通用户开放。保留领域、Persona、退出错误处理。不扩展语言、外观、模式切换、密码、令牌、组织或登录角色管理 |
| FR-043（042 spec:267） | 042 导航编辑仍检查织境 admin 和本人委托。046 管理入口检查 OM 管理员。仅有一侧管理员时的入口归属、写权限及 ADR-0003:141-148 管理区域边界待协调。保留 042 补验及 T054 |

1. **深链和历史。** H 使用 replaceState 与页内栈，外部 hashchange 不记录新前页，也未统一清旧栈。OM 支持子路径、参数、主动打开 push 和关闭回退，见 U/hooks/useSettingsHash.ts:63-128,160-179,280-336,454-475。OM 的 custom-properties 与原型 properties 名称不同，my-data 通过面板打开。请统一决定浏览器前进后退、外部直达清栈和生产路由映射，未改公共逻辑。
2. **显隐和互链。** H 的 can 只模拟两个受限分区，未演示无任何工作空间权限时隐藏空组、仅用户可见时隐藏查看团队、Type 查看与本人 extension 可写的组合。请与 047、049 对齐。OM 资料首选名称与登录身份分开，是否开放第二个编辑项待确认。
3. **Persona 默认值。** H:1196-1202,1380-1398,1446-1451 用当前选择示意默认并总提示已保存。B/adapters/om_shell.py:16,59-83,193-220,285-295 区分持有、本人默认与系统回退。与 046、047 核实团队继承、离组残留、未写入时提示及直接分配，不改共享样例。
4. **待配置或验证。** B/adapters/om_client.py:64-69,120-166,281-300 对 loggedInUser 和 UUID 单体有领域例外，debug/me 在有当前领域时可能附加 domain。需统一核对权限接口的领域处理。两种身份分别验证本人 ViewAll、详情、摘要、委托单字段写入与重新登录读回、技术邮箱来源、Markdown 往返、权限变化和背景恢复。无本人委托能力时保留只读或真实错误，不使用建档身份替代。未验证环境配置，未认定任何真实账号具备上述授权。

## 离线自检和交接

- 本地 Chromium 断网、禁用 Service Worker，仅打开 file 文件。验证默认 #profile 和查询串、未改禁存、超过 180 字及转义、清空、失败留稿和重试、摘要部分失败、六个评审状态、紧凑偏好刷新与身份切换、存储写失败、普通工程师直达两个受限分区、团队与 048 返回、关闭及 390px 导航 Esc。断言通过，无页面脚本错误或外部请求。没有运行生产测试、访问环境或调用真实 API。
- 评审建议：先进入个人资料检查姓名和邮箱，再选部分失败编辑简介并连续保存两次，查看权限并重试，最后从用户菜单进入设置切换紧凑侧栏并刷新。原型代码、示例数据和模拟权限均不进入生产。
- 本轮停在待审。确认并登记后才进入 Spec Kit，指定 `GIT_BRANCH_NAME=045-personal-settings`、`SPECIFY_FEATURE_DIRECTORY=specs/045-personal-settings` 和 `--allow-existing-branch`，逐步核对指针，复用已有分支。未执行后续步骤。

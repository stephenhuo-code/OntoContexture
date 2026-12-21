# OM 2.1.1 用户菜单与个人空间调研

2026-12-18 · Phase 2 · 对应拟议特性 045、048

**结论**　个人资料和设置共用一套分区导航，“我的数据与关注”使用同一个弹窗容器中的独立面板。三处入口都受 OM 对本人用户实体的查看权限约束。优先验证普通工程师能否通过这道检查，再确认本人资料字段及团队资产。现有 OM 公开 API 覆盖了本人资料、权限摘要、资产检索与表的关注操作。其他资产类型的关注能力需要逐类确认。

**证据范围**　以织境 `cc488f1`、[OM 2.1.1 锁定源码](../../third_party/openmetadata/src/) `69b4f4211cb35ae92d48a50c3f1d3da073520db7` 为准。下文除注明“历史实测”外均为静态核对或建议。本轮未连接共享环境，未取得新截图或委托请求结果。下列路径以锁定源码为根，行号对应此提交。

- [UI](../../third_party/openmetadata/src/openmetadata-ui/src/main/resources/ui/src/) 代表 `openmetadata-ui/src/main/resources/ui/src/`，[P](../../third_party/openmetadata/src/openmetadata-ui/src/main/resources/ui/src/components/discovery/personal-space/) 代表其下 `components/discovery/personal-space/`。
- [S](../../third_party/openmetadata/src/openmetadata-service/src/main/java/org/openmetadata/service/) 代表 `openmetadata-service/src/main/java/org/openmetadata/service/`。表中接口相对 OM 的 `/api/v1`，仅供 BFF 经当前用户委托调用。本文不定义新的服务端 API 或持久化模型。

## 1. 入口和权限

| 操作 | OM 2.1.1 行为与源码 | 织境影响 |
| --- | --- | --- |
| 点击头像、个人资料头 | 菜单依次有资料、当前领域、当前 Persona、我的数据与关注、帮助、语言、设置、外观、退出。资料头写入 `#profile`，设置写入 `#preferences`。见 P/AIUserMenu/AIUserMenu.tsx:417–663 | [当前菜单](../../apps/web/src/shell/UserMenu.tsx#L70)的资料头静态展示，设置仅织境管理员可见。045 需在自己的规格中明确替代 042 FR-028 涉及的行为，保留已验收的领域、Persona、退出语义 |
| 打开设置、切换分区 | `#分区[/子路径][?参数]` 可定位，资料、权限、偏好、访问令牌均有账户侧入口，其他分区按 OM 管理身份或资源权限筛选。见 UI/hooks/useSettingsHash.ts:34–110、P/Profile/profileNavConfig.tsx:162–342、ProfilePage.tsx:151–199 | 普通用户也有个人入口。分区可见性与操作授权分别验证；不因开放设置而开放管理员的 Persona 导航编辑器。个人令牌留在本轮范围外 |
| 我的数据与关注 | `openPanel('my-data')` 切换到另一面板。见 P/AIUserMenu/AIUserMenu.tsx:529–534、P/PersonalSpaceModal/PersonalSpaceModal.tsx:85–100 | 048 与资料共享容器。保留原业务页，和 008 的 `/inbox/tasks` 分开 |
| 面板通用检查 | `GET /permissions/user/{本人OM UUID}`。加载后须满足 OM 管理员或该实体的 `ViewAll`，只有 `ViewBasic` 不满足。见 P/PersonalSpaceGate/PersonalSpaceGate.tsx:45–73、UI/utils/PermissionDerivation.ts:95、UI/rest/permissionAPI.ts:34–43 | 先核对两种身份在 OM 和 BFF 上的实际结果。织境管理员角色不能推导出 OM 管理员资格。区分无权与读取失败，不借建档账号提权 |
| 偏好、帮助 | 主题、紧凑侧栏和语言是设备偏好，语言切换加载资源后刷新。帮助包括导览、文档、API、Slack、版本，缺版本时取 `GET /system/version`。见 P/Profile/tabs/preferences/PreferencesPanel.tsx:30–110、UI/constants/Navbar.constants.ts:44–81、P/AIUserMenu/AIUserMenu.tsx:304–312、539–563 | 建议先做紧凑侧栏偏好，区别于 042 的临时展开与折叠。不引入 Classic 模式。语言、主题暂缓，帮助仅在织境有相应资源时开放，OM 版本不能冒充织境版本 |

完整上游分区为账户（资料、权限、偏好）、凭证（访问令牌）、管理（访问控制、Bots、平台设置、SSO）、工作空间（Personas、成员、自定义属性）、功能（治理、应用、告警与通知）。分组仅用于定位上游证据，未自动纳入交付范围。

## 2. 本人资料与权限

| 数据或操作 | 接口与约束 | 证据 |
| --- | --- | --- |
| 本人详情 | `GET /users/loggedInUser`，上游读取 `profile,roles,teams,personas,defaultPersona,domains,extension,lastActivityTime,lastLoginTime`。查看他人另走 `/users/name/{name}`，邮箱可能被遮蔽 | UI/hooks/discovery/personal-space/useUserProfile.ts:32–42、98–115，UI/rest/userAPI.ts:92–96 |
| 头像、首选名称、简介、邮箱 | 头像和邮箱只读，未删除的本人可在 UI 编辑首选名称和简介。密码行受认证方式限制。保存单字段差异用 `PATCH /users/{id}`、JSON Patch。修改他人要求对目标有 `EditAll`，特权路径另校验 | P/Profile/ProfileDetailsPanel.tsx:96–171，UI/hooks/discovery/personal-space/useUserProfile.ts:153–195，S/resources/teams/UserResource.java:1279–1346 |
| 身份与访问 | Persona 分配、默认 Persona 和所属领域分行显示。分配 Persona、领域受管理权限约束，默认 Persona 单独授权。自定义属性仅在可见且完整加载后编辑，以免覆盖其他扩展值 | P/Profile/ProfileDetailsPanel.tsx:173–218，S/resources/teams/UserResource.java:1323–1365 |
| 本人权限 | `GET /permissions/debug/me` 从已认证主体取用户名；他人 `GET /permissions/debug/user/{username}` 有额外管理员校验。页面展示成员关系、角色、策略、规则、团队层级、允许与拒绝操作、直接角色和继承来源 | S/resources/permissions/PermissionsResource.java:260–315，P/Profile/tabs/PermissionsTab.tsx:154–253 |
| 摘要含义 | 服务端按直接角色和团队策略收集操作集合，不能凭汇总判断某项具体资产的最终权限，更不能据此授予数据库访问权 | S/security/policyevaluator/PermissionDebugService.java:243–303，S/resources/permissions/PermissionsResource.java:124–155、318–362 |

**资料归属需要在原型前确认。** [织境外壳](../../services/bff/src/contexture_bff/api/shell.py#L48)显示登录身份的名称，[建档逻辑](../../services/bff/src/contexture_bff/adapters/om_users.py#L104)生成 `用户名@contexture.local` 技术邮箱。建议不把它作为真实联系地址。确认首选名称生效范围前只读展示身份名称，简介写入先做本人委托实验。若允许编辑，BFF 限定本人及确认字段，不转发浏览器任意 JSON Patch。密码交由 Keycloak，团队与角色沿用 044 同步。默认 Persona 沿用 [042 的持有资格解析](../../services/bff/src/contexture_bff/adapters/om_shell.py#L52)，不能仅凭 OM 残留默认值恢复已失去的身份。用户扩展属性复用 049 的定义。

## 3. 我的数据与关注

- **查询范围**　P/MyData/MyData.tsx:31–63 切换“我的数据”和“关注”时重置搜索、筛选与选择。P/UserAssets/UserAssets.utils.ts:23–41 将本人 ID 与用户对象返回的团队 ID 合并，对 `owners.id` 做至少命中一个的匹配。关注仅匹配 `followers = 本人 OM UUID`。不要递归加入所有上级团队或把团队关注算给个人。
- **列表和摘要**　`GET /search/query` 默认 `index=dataAsset`，指定类型时改用相应索引，`query_filter` 带上前述条件。上游每次取 15 项，按 ID 去重，后续页失败保留已加载结果。默认选择首项，可关闭摘要。见 UI/rest/searchAPI.ts:126–192、P/UserAssets/useUserAssetsList.ts:30–131、UserAssetsView.tsx:55–128、UserAssets.utils.ts:46–57。
- **统计**　列表总数来自 `hits.total.value`。拥有资产的统计另发带相同所有者条件的 `/search/query`，页大小为 0，按 `entityType` 聚合。总数大于零且聚合缺失时，OM 分别查询表、仪表盘和管线。见 P/UserAssets/useUserAssetStats.ts:129–166、useUserAssetCount.ts:40–48。此处细化[既有调研 §4.6](OM2.1.1-AI模式接口明细/A-外壳.md)，不把 `/search/entityTypeCounts` 作为该面板统计的必要依赖。健康度、事件和查询统计本轮暂缓。
- **关注写操作**　以表为例，`PUT /tables/{id}/followers` 的请求体是用户 UUID，取消为 `DELETE /tables/{id}/followers/{userId}`。两者都校验实体 `ViewBasic`，代他人操作还需管理员。见 S/resources/databases/TableResource.java:879–904、1690–1715，S/resources/EntityResource.java:213–229、241–256。个人操作只从委托用户确定 UUID。此证据确认表接口存在，不能证明所有搜索类型都能关注，按钮位置与各类型支持范围仍待走查。
- **适配**　[006 搜索](../../services/bff/src/contexture_bff/adapters/om_search.py#L309)已经由 BFF 生成过滤条件，[006 摘要](../../services/bff/src/contexture_bff/adapters/om_assets.py#L41)目前表字段不含 `followers`。应核对本人关注状态的读回方式。按 [042 领域规则](../../specs/042-ai-shell/contracts/om-client-rules.md#L29)将领域和所有者或关注条件取交集，确保加入 `must` 后所有者的 `should` 仍要求至少命中一项。所有权和关注都不能放宽 OM 可见范围。

## 4. 历史记录与待实测项目

历史实测仅复用已有结论。[042 验收 §9](../../specs/042-ai-shell/acceptance.md)记录领域切换手验通过、双 Persona 和导航定制自动化通过但负责人待补验。[044 验收 §5–6](../../specs/044-identity-alignment/acceptance.md)记录登录和刷新时的团队同步，以及离开团队后的默认 Persona 残留风险。这些记录未证明 045、048 已可用。

| 优先级 | 后续实测及判定 |
| --- | --- |
| P0 · 入口 | 管理员与普通工程师各走一次 OM AI 模式及相同身份委托请求，核对本人 UUID、ViewAll、可见分区、深链、返回和关闭。若门禁拒绝，记录身份、接口状态与 OM 原生结果，不自动更改角色 |
| P0 · 资料 | 对照登录名称、OM 首选名称、邮箱和简介。仅用测试账号修改已确认可编辑字段，读回、刷新、重新登录后再比对并恢复。检查 403 和写后读回失败时的提示 |
| P0 · 权限 | 核对本人权限摘要与直接、继承来源。普通用户查看他人调试信息应受限。验证权限请求失败不显示虚假零值，切换账号不复用前一用户结果 |
| P1 · 资产 | 准备本人所有、仅团队所有、双重所有、只关注、同领域无关资产；对照全部领域、父子域和同名前缀兄弟域的 ID 集合、去重和统计。验证无数据、无匹配、后续页失败和重试 |
| P1 · 关注 | 从 006 已支持的类型逐一核对读取、关注、取消、无权及索引刷新表现，检查另一用户结果不变并恢复原关系。记录每类接口、返回状态及 OM 与织境差异 |

运行验证时只保存脱敏证据。现有公开接口无法支持的操作列为差异，Phase 2 不修改底座或增加替代存储。

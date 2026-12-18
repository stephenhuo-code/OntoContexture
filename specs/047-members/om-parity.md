# 047 · 成员与团队源码对照

## 特性原型确认记录

**产品负责人于 2026-12-18 确认第一批联合细化和 047 首版范围，授权编写规格。** 整体原型提交 `641f5d0`。主工作区 `specs/phase2-prototypes/batch-1/review.md` 和 `review.html` 为联合评审依据。原确认联合稿未提交，按文件 SHA-256 `293cc61ee75e48f4006a8d7b20d17e4af5053673536cb7a7ad8390f3017aca2b` 登记，已核对一致。

确认范围包括只读展示当前身份可见的 OM 已建档非 Bot 用户及团队，不限于 044 建档来源。用户与团队分别鉴权，均无权时隐藏并拦截直达。直接分配与继承分列，046 共用成员详情，048 共用团队归属。目录不随当前资产领域缩小，团队资产只读，整改后团队资产按 042 FR-058 跟随当前领域。

**2026-12-18 规格审核整改（历史）**。负责人同意 R01–R04，整改版 HTML SHA-256 为 `f73e788dcfe89bd5209cfa046b6ebb0f8e6b4a67eb28c04ffa4b625a0bd80bc4`，仅供追溯。

**2026-12-18 统一澄清（当前）**。以[联合记录末节](../phase2-prototypes/batch-1/review.md#2026-12-18-统一澄清)及[联合稿成员分区](../phase2-prototypes/batch-1/review.html#members)为准。两份副本已与主工作区逐字节核对。本次确认不代表功能验收。

- `review.html` SHA-256 为 `e7298ff621ff66e9264128308f99f754fca566cf9e76e9bbff43a0e60677e609`。
- `review.md` SHA-256 为 `ecfc1ad4219eed5afef5dfb5ce1ef2432b345ee13dd64b97fe1f2b91eb51a43d`。

- 工作树 `/root/src/OntoContexture-worktrees/047-members`，分支 `047-members`，起点 `219153a8b42bf65c5d83cf119ff91176bb07620f`，起始工作区干净。后续固定 `GIT_BRANCH_NAME=047-members`、`SPECIFY_FEATURE_DIRECTORY=specs/047-members`，复用已有分支，启动前另核对工作树指针。
- [整体原型](../phase2-prototypes/batch-1/index.html) 于 2026-12-18 由产品负责人确认，提交 `641f5d0cb76fbb2f0d32386cc49413ccae5fc1f2`，已核对 blob `a52a6b4343b635105b54f7d193c7041c18e3f40f`。[本次派生文件](prototype/index.html) 默认进入 `#members`。范围依据为 [Phase 2 计划](../Phase2-特性列表与开发计划.md) 第 71、88、94 行、[实施建议](../Phase2-个人中心与工作空间设置实施建议.md) 第 17、29、38–41 行和本轮只读任务。
- 仅静态阅读代码和离线检查 HTML。下面的路径以本工作树为根，OM 路径以 `/root/src/OntoContexture/third_party/openmetadata/src` 的 2.1.1 提交 `69b4f4211cb35ae92d48a50c3f1d3da073520db7` 为根。既有报告只用于定位。没有环境或真实接口验证。

| 路径缩写 | 目录 |
| --- | --- |
| U | `openmetadata-ui/src/main/resources/ui/src` |
| M | `U/components/discovery/personal-space/Profile/tabs/members` |
| S | `openmetadata-spec/src/main/resources/json/schema` |
| J | `openmetadata-service/src/main/java/org/openmetadata/service` |
| R | `J/resources/teams` |
| B | `services/bff/src/contexture_bff` |

## 2026-12-18 统一澄清

**Q5（047-Q1，选项 A）**。负责人确认团队树只展示完整可见路径。沿一条路径遇到不可见上级时，整条下级分支不再沿该路径出现。仍有另一条完整可见路径时保留该路径。若无完整路径，子组即使自身可查看也不会被提升或重挂。该决定针对团队树，不改变独立的用户目录查看权。见 FR-004、009、016，故事 3 场景 4 和 SC-004。`R/TeamResource.java:296–321` 的 `viewableHierarchy` 和 `prune` 只在节点可见时向下递归。

**关联 046 主责的 Q3**。成员详情的直接与继承引用以及组默认 Persona 按可见对象区分同名显示。重名时同时展示显示名与固定名，非重名时保持简洁，管理列表仍可辨认固定名。见 FR-007、010，故事 2 场景 3、故事 3 场景 2 和 SC-003。`S/entity/teams/persona.json:10–24` 将唯一名称与显示名称分开，归属仍按实体唯一标识判断。

| 分项原型离线入口 | 复验方式 |
| --- | --- |
| [上级受限](prototype/index.html#members) | 选团队 → 质量工程组，再选“上级受限”。质量部和采购部两条上级路径均受限，树和详情均不再保留此前选中的组。 |
| [单条完整路径](prototype/index.html?membersCase=one-path#members) | 打开团队，质量部不可见，供应商管理部及供应商质量组只在采购部下出现。 |
| [无完整路径](prototype/index.html?membersCase=no-path#members) | 打开团队，两个上级均不可见。供应商管理部及其子组在整棵树中都不出现，运营部下无可见成员。 |
| [Persona 显示名重复](prototype/index.html?membersCase=same-name#members) | 打开林知远，核对直接及继承的“质量协作”可凭固定名区分。分别查看质量工程组及供应商质量组的默认 Persona，再从 046 直接成员打开同一人。回到普通样例对照非重名显示。 |

## 评审路径和取舍

保留整体版和原联合稿作为历史设计输入，特性原型由整改版派生，按统一澄清校正。沿用 `review`、`switchUser`、`openHash`、`memberInfo`、`setAssetDomain` 和 `myData` 的交互，默认进入成员。042 导航与 046 管理入口继续按各自身份显示，046 和 047 共用详情。导航资格不会授予成员查看权。默认 Persona 不推导出直接分配。表列的检索与摘要沿用 006、048 的决定，047 不按列扩展组资产，关注操作仅属于 048 的表。原型示例仅供离线评审。

## 整改依据与复验

| 事项 | 已核对的源码与限制 | 特性原型路径及预期 |
| --- | --- | --- |
| R01 领域与归属，FR-011、012、015 | [042 FR-058](../042-ai-shell/spec.md) 第 282–293 行，`B/adapters/om_client.py:65–70,91–117,120–166`。纯标签、用户、团队及三者内部组合跳过领域过滤。混合资产检索按本域和子域过滤，保留组所有权和列排除条件。单实体详情不追加领域。普通列表不能据此自动豁免。 | [成员](prototype/index.html#members) → 团队 → 质量工程组 → 检验项。摘要无关注。评审栏用户菜单选生产，再跳回 047，原组成员不变，资产为空，生产一线可见工单。切回全部领域恢复。核对 `teamDirectory`、`assetSummary`。 |
| R02 多父，FR-009、016 | `J/jdbi3/TeamRepository.java:962–1010,1239–1267` 遍历父引用，Group、Department 可有多父。Division、BusinessUnit 校验单父。按实际写入校验限定样例。可见路径裁剪见 `R/TeamResource.java:296–320`，子树按 ID 去重见 `J/jdbi3/TeamRepository.java:496–509`。 | 展开运营部下的采购部及供应商管理部。质量部下可见同一供应商管理部。收起一处不影响另一处，分别点供应商质量组核对详情。点运营部核对跨路径和跨组成员只列一次。见 `teamNode`、`toggleBranch`、`groupIds`。 |
| R03 仅团队可见，FR-002、017 | `J/jdbi3/TeamRepository.java:388–396,474–509,1072–1076` 按子树关系和未删除用户计算人数，这些方法未按查看者逐人裁剪。团队权限与用户权限独立，不能把 userCount 直接当作可见人数。 | [仅团队夹具](prototype/index.html?membersCase=teams-only#members) 只见团队标签。展开部门，打开质量工程组和检验项，核对无成员列表、人数、个人负责人引用或详情入口。见 `members`、`teamDirectory`、`memberInfo`、`assetSummary`。 |
| R04 检索降级，FR-013、018 | `J/jdbi3/TeamRepository.java:669–692` 的检索对象为空和查询降级分支均能返回空列表、零总数。仅凭该结果无法证明真实空。另见 `M/MembersTeamDetail.tsx:1238–1266` 的混合检索，不能据此保证所有调用均可辨识降级。 | [不可核实夹具](prototype/index.html?membersCase=unknown#members) → 团队 → 质量工程组。保留成员，提示暂时无法核实，点重试模拟恢复。用部分失败场景对照明确失败，再按 R01 对照已核实空。 |

本地参数仅选择 047 演示数据。原型不模拟真实授权、服务返回、跨页、索引混合或完整领域层级。集成时需核实用户引用和数量在交付给浏览器前就已裁剪。无法可靠辨识的空结果始终按不可核实处理，在验收记录中说明限制。

## 源码核实

下表接口均指 OM 公开 REST 路径，省略部署前缀 `/api`。浏览器只走 BFF。以下是能力核对，不定义新接口。

| 项目 | 核实结果与边界 | 源码 |
| --- | --- | --- |
| 入口与深链 | OM 个人空间外层要求 OM 管理员或本人 User 的 ViewAll。内层分别检查 User、Team 的 ViewBasic 或 ViewAll，管理员可见两者，任一允许即可进入。直接打开详情还需单实体检查。 | `U/components/discovery/personal-space/PersonalSpaceGate/PersonalSpaceGate.tsx:38–58`，`M/Members.utils.ts:497–530`，`U/utils/PermissionsUtils.ts:160–166`，`M/useMembersUserDetailAccess.ts:38–61`，`M/MembersTeamDetail.tsx:247–254` |
| 用户目录 | `GET /v1/users` 默认非删除，带 isBot=false，fields 可取 profile,teams,roles，按 limit 与 before/after 翻页。普通列表不强制排除管理员。非空搜索走 `/v1/search/query` 的 USER 索引，按页取，忽略过时响应。生产不能只筛当前游标页。 | `M/MembersUsersPanel.tsx:85–89,137–170,195–218`，`R/UserResource.java:191,348–423`，`J/resources/search/SearchResource.java:106–122,283–290` |
| 成员详情 | `GET /v1/users/{id}`。name、displayName、description 对应用户名、显示名、简介。teams 可多选归属。请求 roles 才保留 inheritedRoles，请求 personas 才保留 inheritedPersonas。继承角色经团队求值，不能把默认角色直接当作本人直接角色。 | `S/entity/teams/user.json:41–55,69–71,110–116,132–149,164–179`，`R/UserResource.java:536–568`，`J/jdbi3/UserRepository.java:358–366,548–580` |
| 字段授权 | 无扩展字段按 ViewBasic，未映射字段要求 ViewAll。User 的 profile、roles、teams 映射 ViewBasic，personas 未列入该映射。Team 的 defaultRoles、defaultPersona、parents、children 在 ViewBasic 映射中，users 未列入。建议按权限分开读，不能把拒绝或缺失显示为“无”。 | `J/resources/EntityResource.java:179–180,759–794,910–921,949–958,2085–2087`，`J/security/ViewOperations.java:23–36`，`R/UserResource.java:248–252`，`R/TeamResource.java:136–141` |
| 团队树 | 原生可按 parentTeam 分页取子节点并展开。另有 `GET /v1/teams/hierarchy`，登录用户按 ViewBasic 和可见行过滤，默认上限 10000，排除 Organization 根，按多个 parents 挂接。不能把树标题当作返回的根节点，也不能从 044 名称分隔符推断层级。 | `M/MembersTeamDetail.tsx:354–367,452–465,1066–1076`，`R/TeamResource.java:98,234–278,347–398`，`J/jdbi3/TeamRepository.java:962–1010`，`S/entity/teams/team.json:14–35,91–106` |
| 团队与成员 | `GET /v1/teams/{id}` 读取团队。Group 才能设置默认 Persona、直接加入用户和展示资产页。成员列表按 `GET /v1/users?team=<name>&isBot=false` 读取，Department、Division、BusinessUnit 包含子树。组织根不按部门汇总。 | `R/TeamResource.java:427–468`，`S/entity/teams/team.json:143–154`，`J/jdbi3/TeamRepository.java:169–176,1086–1104,1318–1336`，`M/MembersTeamDetail.utils.tsx:70–79`，`M/MembersTeamDetail.tsx:480–511`，`R/UserResource.java:399–414` |
| 团队资产 | 个人空间按 owners.id 匹配团队，排除 tableColumn，使用 ALL 搜索总量，不能按截断的 owns 计数。另有 `GET /v1/teams/{id}/assets`，按团队 ViewBasic 授权，携带调用人上下文，limit 默认 10、范围 1–1000，offset 非负。搜索缺失或回退可能返回空列表和零总数，不能据此保证真实无资产。 | `M/MembersAssetsTab.tsx:37–60`，`M/MembersTeamDetail.tsx:1238–1266`，`R/TeamResource.java:663–703`，`J/jdbi3/TeamRepository.java:669–692` |

## 044 同步与现有接入

- **触发和归属**。登录及会话刷新从签名声明读取 preferred_username、realm_access.roles、groups。未配置同步适配器或缺少用户名时直接返回。按 OM 用户名查找，用户缺失且有目标团队时建档。目录读取不触发同步。见 `B/api/auth.py:113–146,176–181`、`B/api/deps.py:48–55`、`B/adapters/om_users.py:94–117,150–169`。
- **受管范围**。职能团队为 admin、ai-engineer。合法组完整路径按组织别名和各段以双连字符拼接。只移出不再匹配的职能团队及该别名前缀团队，保留组织根和范围外成员关系。缺 groups 会记录并移出受管组织团队。非法路径、待加入组织团队缺失或非 Group 跳过并审计，职能团队缺失或写入失败走错误。044 不建团队、不改默认角色与 Persona。见 `B/identity.py:14–36`、`B/adapters/om_users.py:7–16,117–181`、`B/api/auth.py:129–146`。
- **现有 Web/BFF**。当前设置按钮受 session.isAdmin 限制，交 045 统一接入。042 读取本人关系时有明确领域例外，不能直接推广到目录或团队资产。006 已提供搜索和按类型、FQN 的摘要。005 治理选项会并发取多个资源且团队只留 Group，不能充当完整目录。见 `apps/web/src/shell/UserMenu.tsx:120–130`、`B/adapters/om_shell.py:16,185–197`、`B/api/assets.py:153–199`、`B/api/catalog.py:70–72`、`B/adapters/om_sources.py:718–737`。

## 供 046 复用的成员引用

| 使用处 | 复用约定建议与依据 |
| --- | --- |
| 通用引用 | 复用 `contracts/openapi/bff.yaml:1468–1481` 的 Ref 和 `B/adapters/om_assets.py:59–70` 的投影。必需 id（OM UUID）、type（此处 user 或 team），可选 name、displayName、fullyQualifiedName。以 type + id 比较与去重，显示名缺失回退 name。不得以昵称、邮箱、Keycloak sub 或原型数组下标关联。OM 原始引用另有 deleted 标志，候选过滤应在投影前完成。见 `S/type/entityReference.json:8–46`。 |
| Persona 直接成员 | 046 仅选可见、未删除、非机器人用户，引用 type=user。读 `GET /v1/personas/{id}?fields=users` 的 Persona → User APPLIED_TO，不能用团队引用、当前页列表或持有并集回填直接成员。见 `S/entity/teams/persona.json:53–56`、`R/PersonaResource.java:68,226–267`、`J/jdbi3/PersonaRepository.java:118–126,219–232,261–277`。 |
| 团队来源 | 团队到 Persona 的 HAS 按用户所属团队查询，按 Persona UUID 去重且跳过已删除项。要标出来源，需将可见团队的 defaultPersona.id 与 inheritedPersonas 对照，保留多个来源。没有来源证据时不猜。本人 defaultPersona 可能回落系统默认，不能据此认定直接授予。042 持有并集只用于本人选择。见 `J/jdbi3/UserRepository.java:838–878`、`B/adapters/om_shell.py:34–42,52–81`。 |
| 联合示例 | 林知远的质量工程师既直接分配又由质量工程组继承，陈雨桐仅继承，周明无 Persona。046 取消直接关系不应去掉独立继承。当前联合稿的 `data`、`personas`、`personaPage` 和 `memberInfo`，047 只读展示，不执行 046 写入。 |

## 已决边界和待实测项

- 目录包含可见的 OM 已建档非 Bot 用户，不限 044。预建团队、组声明和权限策略是环境前提。无账号创建、在线状态、邀请、回收站、组织调整、角色授权或手动同步。
- 先检查个人空间资格，再分别核对用户和团队权限。两者均拒绝时隐藏入口并拦截直达。仍需实测单侧权限、普通用户 Persona 读取、离组默认残留、引用失效及身份切换后的数据保护。
- 需核对多父层级的授权裁剪、多页一致性、组资产与 048 的归属、领域及索引例外。当前域过滤分支识别知识页面索引时构造无领域条件，见 `B/adapters/om_client.py:98–104`。此处未见对无领域分支单独限定页面类型，混合检索需用无领域普通资产作反例。现有通用单实体匹配还覆盖 UUID 后缀路径，不能假定专用团队资产接口会正确应用领域过滤。
- 旧团队页另排除 dataProduct（`U/pages/TeamsPage/TeamsPage.tsx:264–282`），不据此扩大排除项。真实检索降级、可用性证据和索引延迟需单独记录。

## 离线自检

原始特性稿使用本地 Chromium 断网打开 file URL，在 1366×850 与 390×850 下检查默认定位、搜索无结果与清除、大小写与空白、成员弹窗和 Esc、折叠展开、部门成员去重、组资产只读摘要、部分失败和重试、切换身份、空数据、加载失败、无权限和待配置。两种宽度成员区均无横向溢出，未观察到外部请求或页面脚本错误。仅验证原型，未执行生产测试、部署或联网操作。

整改稿使用断网 Chromium 在 1366×840、390×840 下复验。两种宽度均通过四身份导航及管理直达、姓名标识搜索与继承来源、双路径展开与收起、共同上级去重、切换生产域、只读摘要、仅团队可见、不可核实及明确失败后的重试。未观察到外部请求或页面脚本错误。仅验证本地样例，未连接实际服务。

2026-12-18 澄清复验。断网 Chromium 在 1366×840 和 390×840 下通过 Q5 双路径、单路径、无完整路径及上级成员汇总对照。关联 Q3 的重名样例覆盖直接与继承、两个组默认值、当前 Persona 选择器、046 直接成员详情和 047 目录详情。同时回归四身份入口、切域、团队只读摘要、受限引用和检索重试。未观察到外部请求或页面脚本错误。样例仅模拟权限裁剪，实际授权仍需集成验证。

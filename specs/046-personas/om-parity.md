# 046 Persona 管理 · 源码对照与原型评审

## 确认记录

2026-12-18，产品负责人确认整体版 `641f5d0` 及第一批联合评审中的 046 首版取舍，授权编写规格。原联合稿确认时未提交，按主工作区 `specs/phase2-prototypes/batch-1/review.html` 的 SHA-256 `293cc61ee75e48f4006a8d7b20d17e4af5053673536cb7a7ad8390f3017aca2b` 登记，已核对文件内容摘要。原确认范围见同目录 `review.md` 的“已确认的五项范围”。

确认 OM 管理员创建、修改显示名和描述、管理直接成员、设置系统默认并复用 042 导航定制。名称创建后固定，暂缓删除与落地页。与 047 共用成员详情，管理列表及导航选择跨页不漏不重，当前选择与个人默认分开。原型确认不代表集成或功能验收通过。

## 2026-12-18 统一澄清回填

负责人统一答复“按照你的建议修订”，本特性主责 Q3、Q4 均选 A。原稿及审核整改版本记录保留。046 分项原型更新前 SHA-256 为 `76ca3bf823c795a415593e700d9c0bc456da658c70987cbb15d14ccec4d8afc1`，本次为 `575c6a17c650ec2df8e2bbb233eea4f03ea11fef421b38ba857d696b1b6f88e7`。已原样同步主工作区[统一澄清记录](../phase2-prototypes/batch-1/review.md)及[当前联合稿](../phase2-prototypes/batch-1/review.html#personas)。评审记录 SHA-256 为 `ecfc1ad4219eed5afef5dfb5ce1ef2432b345ee13dd64b97fe1f2b91eb51a43d`。最终版已覆盖 Q4 过期取消及目标已生效的提示，当前 HTML SHA-256 为 `e7298ff621ff66e9264128308f99f754fca566cf9e76e9bbff43a0e60677e609`，与评审记录末节一致。联合稿以“并发修改”场景触发，分项稿可分别模拟更换和取消。

- **Q3 重名区分**（故事 1 第 4 项，FR-004、008，SC-002）。S `entity/teams/persona.json:13–28` 定义固定名称与显示名称，B `adapters/om_shell.py:21–27` 优先使用显示名。两者如何并列按本次负责人决定。分项原型 `personaLabel` 用于头像、首次选择、导航目标、个人与团队默认、直接和继承引用以及系统默认确认。045 和 047 引用同一规则。管理列表始终保留固定名，名称相同时只展示一次。生产核对可见集合内的重名，不能只看当前页，也不能泄露不可见记录。
- **Q4 系统默认冲突**（故事 4 第 8、9 项，FR-010，SC-005）。J `jdbi3/PersonaRepository.java:131–139,282–301` 设置默认时清除其他默认。先前 R03 的单记录条件写入证据无法证明不同 Persona 间的默认替换可抵御竞争。须以两名管理员分别操作不同目标，核实过期替换和取消均被拒绝。离线 `simulateDefaultChange` 和 `setDefault` 仅演示确认失效及重新确认，不证明真实写入的并发保障。

**离线复验** 打开[分项原型](prototype/index.html)，编辑前两项 A、B，填同一个显示名。创建固定名与显示名不同的非重名项 C。检查管理列表、导航选择、个人资料、头像切换及成员详情，A、B 可依固定名区分，C 的简短引用只显示显示名。将 A 设为默认，再打开替换为 B 的确认框核对新旧对象，取消后默认仍为 A。

打开 C 的设置确认框，点“原型 · 模拟他人更换默认”，再保存。应提示最新默认 B，取消后 B 保留。再试时可在重新确认前继续模拟他人操作，直到基于最新值确认才允许写入。另验取消期间他人改设或清空、原无默认时他人先设、替换期间他人取消。过期取消只可返回详情，不能误设原目标。模拟按钮仅用于评审。

断网 Chromium 1280×820、390×820 通过重名选择及引用、非重名导航对照、确认框、过期替换、二次变化、过期取消、模拟重登首选列表检查，无页面异常及外部请求。跨页、真实授权与并发留待集成验证。

## 2026-12-18 规格审核整改

产品负责人同意 R01–R05。已从主工作区原样同步[评审记录](../phase2-prototypes/batch-1/review.md)和[修订联合稿](../phase2-prototypes/batch-1/review.html#personas)，两文件逐字节相同。修订稿 SHA-256 为 `f73e788dcfe89bd5209cfa046b6ebb0f8e6b4a67eb28c04ffa4b625a0bd80bc4`，未分配提交号。原特性稿摘要为 `d35ed000e81495640ed3be4f7471cedc068c338b0d571dcf79eb92c7487d33fe`。本次采用联合稿的四身份、共享成员详情和默认提示，保留分项评审栏及默认定位。后文初版协调问题按本节更新。路径前缀见“证据路径”。

| 编号与条款 | 核对依据和结论 | 复验方法 |
| --- | --- | --- |
| R01 · FR-001、002、012，SC-001、006 | 评审记录末节第 1 项，联合稿 `can`、`nav`、`editNav`、`saveNav`，045 FR-002、004，042 FR-043，B `api/shell.py:242–259,274–295,304–313`。按 045 修订矩阵分别核入口资格。仅织境管理员即使无本人 ViewAll，点设置仍可进入 042 独立导航，不能加载个人空间或 046。独立导航和详情共用编辑器。导航选择不提供管理数据。 | 在四种身份下分别进入 [管理](prototype/index.html#personas) 和 [独立导航](prototype/index.html#navigation)，核对显隐与直达。仅织境管理员只能从独立入口编辑，只有 OM 管理身份时无定制按钮。联合稿四种身份未单独模拟 ViewAll 缺失，须另验此条件及文档读写拒绝。 |
| R02 · FR-009–011，SC-005 | 042 FR-031、033、036，J `jdbi3/UserRepository.java:838–847,2238–2266`，B `adapters/om_shell.py:60–84,272–302`。原有明确关系时 OM 可能把它改成 B，不能据切换提示推断关系不存在。等于系统项时统一按未设置。 | 重置后管理员已有 A，把第二项 B 设为系统默认，在用户菜单主动选 B。查看“已切换”、菜单 B 和资料“未设置”。退出再重新进入，多项待选。点“稍后”，取消系统默认再重登。分项模拟读回 B 且仍持有，故恢复 B。普通工程师原无个人默认，另测系统回退不新增个人关系。 |
| R03 · FR-007，SC-004 | J `resources/teams/PersonaResource.java:826–854`、`resources/filters/ETagRequestFilter.java:28–46`、`resources/filters/ETagResponseFilter.java:60–91`、`resources/EntityResource.java:1341–1379`、`jdbi3/EntityRepository.java:5164–5203,5553–5568` 显示可传递 If-Match 并走乐观锁。J `jdbi3/PersonaRepository.java:521–537` 另更新成员关系。仅凭源码不能确认并发失败时关系回滚或所有成员变化都改变版本。后续须验证条件写入与冲突后读回，不能只靠提交前比较。 | 第一项管理成员，取消原成员，点“原型 · 模拟另一位管理员先保存”再保存。冲突后重新加载，核对原成员和新增者均在，再取消原成员并确认。正式验收用两个独立管理员交换提交顺序，核对双方名单和未变更人员。 |
| R04 · FR-004、007，SC-004 | J `jdbi3/PersonaRepository.java:219–249,255–278`、`jdbi3/AccessControlDAOs.java:117–143`。直接人数只计完整 users 中唯一用户，userCount 还计入默认与继承。 | 移除第一项全部直接分配，确认列表及详情均为零且团队继承仍在。重新直接加入一名继承者，人数为一。读取不全时不可显示零。 |
| R05 · FR-003、012，SC-002 | **Plan 必解项**。B `adapters/om_shell.py:94,421–438` 按 offset 每次取 100 项。J `resources/teams/PersonaResource.java:171–198` 的普通列表接收 before/after，offset 属于搜索路径（第 104–150 行）。必须在实现前明确跨页契约、终止和游标重复检测、失败恢复及完整搜索口径，回归 042 独立入口。 | 稳定数据集分别取 100、101、200、201 项，按唯一标识核对管理、独立导航及详情预选。验证末页、重名、仅描述命中、中间页失败与重试。原型仅有内存示例，不作为真实分页证据。 |

评审记录末节第 2、3 项由 047、048 验收。046 与 047 共用成员详情，候选目录不按资产领域过滤。团队资产沿用同一领域规则并只读。列不额外计入拥有或关注，仅表可写关注。仍须按 ADR-0003 第 5 节核对管理边界。

断网 Chromium 在 1280×820 和 390×820 均通过四身份入口和直达、已有 A 再选系统默认 B、重进重判、模拟并发冲突与重载、零直接人数、继承保留及导航全隐藏禁存。无外部请求或页面异常。原型的“重新进入”只重算示例选择，不能证明真实登录、并发、授权或分页已通过。

## 原型调研记录（确认前）

以下保留初版行号与当时的协调问题。主协调已修正公共事件，初次编写规格时未改 HTML，审核整改版本见上。直接打开 [离线原型](prototype/index.html)，无锚点和重置均进入 `#personas`。所有数据、保存和身份切换仅为页面内演示。未访问运行环境，未验证真实委托或写入。

- 工作树 `/root/src/OntoContexture-worktrees/046-personas`，分支 `046-personas`，起点 `219153a8b42bf65c5d83cf119ff91176bb07620f`，开始时工作区干净，无 046 目录或特性指针。
- 直接派生自 `641f5d0:specs/phase2-prototypes/batch-1/index.html`，原文件 blob `a52a6b4343b635105b54f7d193c7041c18e3f40f`。负责人于 2026-12-18 确认整体版，范围见 [批次说明](../phase2-prototypes/batch-1/README.md)。细化结论见顶部确认记录。
- 范围依据为 [Phase 2 计划](../Phase2-特性列表与开发计划.md) 第 70、88、94、206 行及[实施建议](../Phase2-个人中心与工作空间设置实施建议.md) 第 16、29、35–43、51–53 行。Persona 表示工作职能，分配不修改 Keycloak 角色。首版不开放删除、团队编辑、落地页、其他布局或 043 上下文规则。
- 复用统一版第 1193–1202、1226–1338、1380–1397、1574–1655、1688–1784 行的评审栏、用户菜单、权限显隐、设置框架、搜索、返回、成员详情、默认值确认、导航排序和异常入口。保留两种示例身份及六种场景。原型代码和示例不得进入生产。

## 证据路径

只读查看 OM 2.1.1 `69b4f4211cb35ae92d48a50c3f1d3da073520db7`。下表路径前缀均相对 `/root/src/OntoContexture/third_party/openmetadata/src/`，织境路径相对本工作树。行号指各自基线。既有调研仅用于定位。

| 前缀 | 目录 |
| --- | --- |
| U | `openmetadata-ui/src/main/resources/ui/src/` |
| S | `openmetadata-spec/src/main/resources/json/schema/` |
| J | `openmetadata-service/src/main/java/org/openmetadata/service/` |
| W | `apps/web/src/shell/` |
| B | `services/bff/src/contexture_bff/` |

## 管理范围与交互

| 环节 | 源码证据 | 原型处理与实施边界 |
| --- | --- | --- |
| 管理入口和深链 | U `locale/languages/zh-cn.json:2843–2844`、`utils/GlobalSettingsClassBase.ts:996–1001`、`components/AppRouter/SettingsRouter.tsx:652–659,715–722`、`components/AppRouter/AdminProtectedRoute.tsx:25–44` | OM 中文“用户角色”。列表和详情均使用管理员路由，未传额外放行条件。沿用管理员可见、普通工程师隐藏并拦截深链。普通用户仍可切换已持有项。 |
| 服务端门禁 | J `resources/teams/PersonaResource.java:68,93–97,153–198,224–304,782–883`、`resources/EntityResource.java:783–795,1224–1230,1358–1368`、`security/DefaultAuthorizer.java:217–224`、`security/policyevaluator/SubjectContext.java:133–135` | GET 列表、按 ID 或名称读取走通用授权，不能据此推断只有管理员可读。POST、PUT、两种 PATCH 先检查 OM 主体的 isAdmin，再走实体处理。046 管理读写均需在 BFF 核实 OM 管理员。 |
| 身份与委托 | J `resources/teams/UserResource.java:613–654`，S `entity/teams/user.json:115–119`，B `api/shell.py:92,242–259,274–295,304–313`、`adapters/om_client.py:62–68,283–302`、`adapters/om_shell.py:188–198`，W `UserMenu.tsx:108–120` | 本人来源为委托身份的 GET /v1/users/loggedInUser。042 的 isAdmin 来自织境角色，不能独自证明 OM 身份。沿用本人令牌交换和领域例外，浏览器只调 BFF。不得借建档账号重试、接受任意补丁或让客户端指定本人。 |
| 列表、搜索和详情 | U `pages/Persona/PersonaListPage/PersonaPage.tsx:68–86,154–163,185–240`、`rest/PersonaAPI.ts:28–73`、`pages/Persona/PersonaDetailsPage/PersonaDetailsPage.tsx:137–151`，J `resources/teams/PersonaResource.java:104–198,224–304` | GET /v1/personas?fields=users 以 before/after 翻页，详情可用 /name/{fqn} 或 /{id}。仅取所需字段。保留搜索、默认标记、直接人数和返回。细化为名称与显示名不同时同时可辨，搜索兼容两者。搜索范围差异见下文。 |
| 新建 | S `api/teams/createPersona.json:10–48`、`entity/teams/persona.json:13–28`，U `components/MyData/Persona/AddEditPersona/AddEditPersona.component.tsx:59–99,141–195`、`rest/PersonaAPI.ts:189–204`，J `resources/teams/PersonaMapper.java:11–15` | POST /v1/personas。拆分唯一名称 name、可选显示名称 displayName、描述 description 和可选直接成员 users（用户 UUID 数组）。名称、显示名去首尾空白，显示名为空时展示名称。沿用详情设置系统默认。未加入 Schema 其余操作。 |
| 校验与编辑 | U `constants/Form.constants.ts:18–51`、`constants/regex.constants.ts:31`、`pages/Persona/PersonaDetailsPage/PersonaDetailsPage.tsx:92–104,191–213,371–395`，S `type/basic.json:122–128`，B `adapters/om_shell.py:21–27` | 创建按 OM 表单的 128 字符上限演示名称和显示名。Schema 的 name 为 1–256。拒绝空白名称、双冒号、英文双引号、大于号和 ASCII 控制字符。示例只查同名，显示名可重复，实际唯一性由 OM 判定。编辑只读名称，仅改显示名和描述，PATCH /v1/personas/{id}，保留其他字段。OM 详情按 canEditDescription 显示编辑能力。原型沿用文本框，未模拟富文本工具。 |
| 直接成员 | S `entity/teams/persona.json:53–63`，J `jdbi3/PersonaRepository.java:117–137,219–249,521–537`、`jdbi3/AccessControlDAOs.java:117–143`，U `pages/Persona/PersonaDetailsPage/PersonaDetailsPage.tsx:215–224,410–419` | users 取 Persona → User 的 APPLIED_TO，编辑对完整直接引用列表求差异。userCount 去重合计直接、团队、个人默认及系统回退等来源。直接成员为空不代表无人可用。沿用多选，补充取消勾选的影响。与 047 共用已建档用户 UUID 和展示引用，不覆盖未显示的成员。 |
| 团队继承 | J `jdbi3/TeamRepository.java:818–821,1314–1329`、`jdbi3/UserRepository.java:547–560,578–580,850–878`，S `entity/teams/user.json:136–149,177–182`，B `adapters/om_users.py:117–141,156–181` | 只有 Group 可设 defaultPersona，通过 HAS 继承，过滤机器人和已删除 Persona，按 ID 去重。单用户路径请求 personas 时填充 inheritedPersonas。044 同步已有团队成员。046 只改直接关系，复用 047 成员详情显示两种来源。 |
| 系统默认 | S `entity/teams/persona.json:80–85`，U `pages/Persona/PersonaDetailsPage/PersonaDetailsPage.tsx:243–265,434–456`，J `jdbi3/PersonaRepository.java:131–139,282–301,539–545`、`jdbi3/UserRepository.java:838–848,1413–1441` | PATCH /default 布尔值。设为真时清除其他系统默认，可取消。确认框标明替换对象及影响。单用户读取先查 DEFAULTS_TO，再回退系统值，批量填充路径只见直接默认关系。设置系统默认不改直接成员或页面当前选择。 |
| 本人默认与当前选择 | J `resources/teams/UserResource.java:1387–1402,1463–1472`，B `adapters/om_shell.py:16–42,52–84,257–302`、`api/shell.py:138–198`，W `UserMenu.tsx:146–175` | 042 按直接与继承并集去重。有效会话选择优先，重算时只认仍持有且非系统默认的本人默认，否则单项自动使用、多项待选、无项为空。切换前重读，不再持有返回 409。PATCH 本人 /defaultPersona 后读回，失败或无法确认持久化仍可本次切换。沿用头像入口。 |
| 导航 | W `PersonaNavEditor.tsx:44–83,96–110,131–210,271–329`，B `adapters/om_shell.py:232–255,359–403`，J `resources/docstore/DocStoreResource.java:303–326,383–411,523–528` | 复用 042。读取 /v1/docStore/name/persona.{fqn}，缺文档用默认导航，其他错误保留错误。合并 data.askCollateSidebar，已有文档 PATCH，缺失 POST。文档另走权限检查。沿用排序显隐，补全隐藏禁存和提示（BFF 422），详情“部分失败”保留成员、停用导航入口并允许重试。 |

## 初版协调问题（历史，整改以顶部为准）

1. **管理边界与身份组合**。按 `docs/adr/0003-前端架构与管理端策略.md:35–43,115–138` 确认创建、直接分配及系统默认是否属于允许的业务配置。超出范围先修订 ADR。045 需区分 OM 管理员和织境 admin，尤其核对两者不一致时 042 导航入口及文档权限。统一版只模拟两者均有或均无，未改公共显隐。
2. **042 列表分页与搜索**。B `adapters/om_shell.py:421–438` 对 /personas 传 offset，J `resources/teams/PersonaResource.java:171–198` 只接 before/after，跨页可能重复首批、漏项。/search 才接 q、limit、offset（第 104–150 行），注解只承诺名称与显示名。统一版还匹配描述，原型保留，真实搜索口径与分页修正归属待定。
3. **个人默认提示与离组风险**。统一版第 1392、1448 行把切换提示为已保存，并以当前值展示默认。042 对系统默认或读回不符返回 not_persisted，写入失败返回 write_failed。请 045 统一处理，未在本分支改公共提示。J `security/policyevaluator/SubjectContext.java:77–93` 的 hasPersona 还计入默认值，`aicontext/PersonaContextAccess.java:57–80` 在普通用户授权和当前上下文选择中使用持有判断或默认回退。联合 043、044、047 验证离开唯一授予团队或移除直接分配后，有无本人默认、是否系统默认、双来源重叠时刷新与重登的持有列表、指定 /{id}/context 和 /me/context 结果（J `resources/teams/PersonaResource.java:524–599`）。不能据菜单消失认定撤权成功。
4. **导航与落地页**。统一版用五项勾选和排序，未展示 042 的“更多”嵌套、隐藏项位置保留和审批状态，公共外壳未改。生产接已有编辑器，勿按原型重写。U `components/platform/persona/PersonaLandingRedirect/PersonaLandingRedirect.tsx:33–68` 使用 OM 路由，织境映射未确认。042 手验缺口和 T054 仍按 `specs/042-ai-shell/acceptance.md:3,50–54,146–151` 跟踪。
5. **待集成验证**。用隔离数据验证普通用户直调拒绝、实体字段权限、成员引用与分页、并发重名、创建和编辑后读回、成员变更后重新登录、导航文档授权及其他字段保留。区分拒绝、未配置、待审批、处理中、保存失败和写后读回失败。原型只演示本地同步保存与评审栏场景，不伪造真实结果。无环境调用、无生产代码验证。

## 离线复核与交接

2026-12-18 使用本机 Chromium 和 Playwright 离线上下文打开 file 文件，1280×820、390×820 均通过。无页面脚本错误或外部请求。复核路径如下。

- 无锚点打开 → 新建 → 空白、非法字符、同名被拦截 → 填名称、显示名并勾选陈雨桐 → 创建 → 编辑清空显示名，回退名称。
- 设系统默认 → 返回列表 → 另一项替换并取消默认 → 移除林知远的直接分配，确认继承仍在 → 隐藏全部导航无法保存，恢复一项可保存。
- 切换部分失败并重试，检查空数据、加载失败、无权限和待配置 → 切普通工程师，确认新增持有项、管理入口隐藏，访问 #personas 被拦截。

原型调研轮止于待审。确认并登记后按 `GIT_BRANCH_NAME=046-personas`、`SPECIFY_FEATURE_DIRECTORY=specs/046-personas` 复用已有分支（Git 扩展 `--allow-existing-branch`），逐步核对指针，执行 specify → clarify（按需）→ plan（Constitution Check）→ tasks → implement。契约和测试先行，开发截止 BFF。本轮未运行上述步骤，未提交、推送或合并。

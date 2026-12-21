# 047 对接约定 · 045、046、048

2026-12-18 方案整改已核准，本分支离线开发中。047 拥有目录、团队树、只读成员详情和候选查询。浏览器只走 BFF，会话提供身份，所有路由独立核对 045 外层资格及对象权限。以下均为 GET，本树已增量并入 `contracts/openapi/bff.yaml` 并生成客户端。详细字段见 [正式 OpenAPI](../../../contracts/openapi/bff.yaml) 和 [数据模型](../data-model.md)。

## 浏览器接口

| 路径 | operationId | 入参与返回 |
| --- | --- | --- |
| `/bff/v1/members/users` | listMemberUsers | 可选 q、limit、after、adminsOnly。仅 true 在分页前筛选 OM 管理员，省略或 false 保持全部可见用户。返回 `{items: MemberRow[], next?: string}`。046 候选与 047 目录用同一接口，按 items[].user 取引用 |
| `/bff/v1/members/users/{userId}` | getMemberUser | userId 是 OM 用户 UUID。返回 MemberDetail，含 user、可见简介、团队、直接及继承角色和 Persona 分区 |
| `/bff/v1/members/organization` | getMemberOrganization | 需团队查看权，按字段返回获准的 MemberOrganization。字段映射见 data-model.md |
| `/bff/v1/members/teams` | listMemberTeams | 可选 parentPath、limit、after。省略 parentPath 读可见顶层，否则读该路径下一层。返回 `{items: TeamNode[], next?: string}` |
| `/bff/v1/members/teams/{teamId}` | getMemberTeam | teamId 是 OM 团队 UUID。可选 path，指定时须验证整条路径。省略时仅定位一条完整可见路径，返回 TeamDetail 含 path，用于 045 进入团队 |
| `/bff/v1/members/teams/{teamId}/users` | listMemberTeamUsers | 必填 path，可选 limit、after。返回与用户目录同形的页。仅团队可见时不请求，直达拒绝 |
| `/bff/v1/members/teams/{teamId}/assets` | listMemberTeamAssets | 仅 Group，必填 path，可选 limit、after。按当前域读取只读资产页 |
| `/bff/v1/members/teams/{teamId}/assets/{assetId}` | getMemberTeamAsset | 必填 path，通过已核实的组资产引用获取只读摘要，复用 006 的读取和投影能力，额外保护个人引用。无关注写入 |

- limit 默认 20，范围 1–100。after 原样回送前页 next，缺 next 表示本次查询结束。切换搜索、身份、团队、路径或资产领域须从第一页开始。q 只匹配姓名或用户名片段，去两端空白，空串等同全部。没有任意过滤表达式、身份、领域或权限参数。
- MemberRow 为 `{user: UserRef, teams?: TeamRef[], contactEmail?: string, roles?: MemberRoles, isAdmin?: boolean}`。引用沿用 Ref，必需 type 与 OM UUID id，用户/团队额外要求 name，可选 displayName、fullyQualifiedName。用 type + id 比较，展示 displayName 或 name，用户名用 name。引用本身无邮件、隐藏计数或凭证。新增字段未返回表示未核实。缺 teams 表示不可用，不能解读为无团队。
- path 和 parentPath 在 URL 中是从顶层到节点的 UUID 逗号串，不含组织标题。返回值为有序 UUID 数组。子资源 path 的末项必须等于 teamId。按完整路径区分树中多个位置，按团队 ID 识别同一实体。无完整路径时不提升节点。路径失效不得静默改走兄弟路径。
- 通用错误沿用 Error。401 清理身份状态，403 阻止访问，404 对象或路径不可用，409 翻页上下文失效需重新读取，422 参数无效，502/504 保留独立且仍获权的成功区域并允许重试，503 按下表处理。权限未确定时不展示旧数据。

## Web 复用边界

047 已在 `apps/web/src/features/members/index.ts` 导出以下 React 边界。名称为设计约定，字段类型以生成契约为准。

| 导出 | 入参 | 责任 |
| --- | --- | --- |
| MemberDetailDialog | userId: string，onClose: () => void | 046、047 均传 OM 用户 UUID。组件自行读取并核权，统一渲染资料和关系，关闭后由调用者恢复焦点、选择、滚动位置 |
| MemberCandidateList | epoch?: number，signal?: AbortSignal，selected: readonly UserRef[]，onChange: (next: UserRef[]) => void，disabled?: boolean，onReadyChange?: (ready: boolean) => void | 046 受控多选。只增删本次明确选择的引用，保留跨页及搜索外选择，失败不清空。047 不写名单 |
| MembersSection | initialTeamId?: string | 由 045 设置容器挂载。无指定团队时优先用户标签，只有团队权限则选团队。指定团队时先核权并展开返回的完整路径。关闭及跨页返回归 045，详情内层先消费 Esc |

- 045 提供公共容器、身份生命周期和分区可见性。047 提供服务端用户/团队分权检查，共享同一判断用于 045 入口及本表每个操作。仅供显示的能力值不能替代请求授权。切换身份卸载旧实例、取消旧请求并清理历史。045 本人资料有多个可见团队时不得凭名称推算目标 ID。
- 046 持有原直接成员集合、编辑草稿、完整性检查、冲突与保存逻辑。目录页不是完整关系集。候选读取无权或原关系不完整时不得提交覆盖。046 写后按下述协议废弃受影响用户详情，重读后分列直接与继承。Q3 的显示名冲突规则由 046 统一，047 直接、继承和组默认值使用同一规则。Q5 只裁剪树路径。
- 048 与 047 共享团队所有权、资产类型和领域过滤测试输入。047 只取指定 Group，排除列，摘要不写关注。048 的本人、关注及统计功能不转入 047。现有 042、006 公开路径不变。

## 045 接入核对

对照 `specs/045-personal-settings/contracts/integration.md` 的“身份与入口”“Web 容器与分区协议”。045 独占 `GET /bff/v1/settings/access`。本次仅变更 BFF 内部装配，公开 API 不变。每次请求先执行一次 `require_personal(ctx)`，拒绝或无法确认时不预取成员和类型权限。通过后并发核验成员与类型，047 内部使用 `resolve_member_access(ctx, get, om_admin=...)`，分别并发核验用户与团队权限，返回 `memberUsers`、`memberTeams` 两个独立的资源判断，值为 visible、denied、unknown。045 负责与 personal 求交并汇总 members。047 的每个操作先复用 045 `app/settings_access.py` 的 `require_personal(ctx)` 再做相同资源判断及单体复核。明确拒绝 403，无法判定 503，不调用浏览器入口回查。

- 仅 045 在 App.tsx 组合点负责 `registerSettingsSection("members", MembersAdapter)` 与注销，047 只导出接收 SectionContext 的适配器，不修改 main.tsx、App.tsx 或外壳。适配器从 target 取互斥的 initialTeamId 或 userId。无目标进入 #members，有 userId 则调用统一详情流程。047 的 MemberDetailDialog 由宿主 openMember 复用，先核 memberUsers，按 pushLayer 登记和清理内层退出行为。不得把用户 UUID 当操作者传递。
- epoch 和 signal 经宿主适配器供组件使用，禁止跨身份共享查询。返回时 remember/restored 只恢复仍有效的标签、搜索、路径、滚动和焦点，不把个人资料写入 URL 或本地存储。直接打开详情无来源时关闭容器，切身份或撤权清栈。045 的导航独立资格不允许绕过 personal。
- Q3 在同一授权完整集合判重，不能只看当前候选页。名称相同时只写一次。047 交付 PersonaLabel 的固定名 name、可选 displayName 和 disambiguate 标志。其他分区不从渲染文本还原标识。

## 047 的 503 错误分类

沿用统一 Error，按 code 判断。下列为待集成的本区契约。错误响应不附成员数据。任何状态下均需重新核权后才可恢复展示。

| code | 触发依据 | Web 呈现与恢复 |
| --- | --- | --- |
| members.not_configured | 可证实缺少必要配置、公共能力或有限预算 | 清受影响区域，提示联系管理员，配置恢复后重新进入或手动重读，不自动重试 |
| members.access_unknown | 当前请求资格无法判定 | 立即清除相应内容、缓存、选择、历史和在途响应，提示判权失败可重试。personal 未知清整个分区 |
| members.unavailable | 本区所需依赖暂不可用且授权已确认 | 提示加载失败，保留其他获准区域，仅手动重试失败区域 |

已有明确拒绝用 403，已有上游 502 和超时 504 沿用原映射。未知错误码按失败封闭处理，不显示权限未经证实的旧资料。关系块仍按 ready、denied、unavailable 处理。涉及整个请求的配置缺失或资格未知优先按上表返回。

## 046 写后与 047 详情

047 在 apps/web/src/features/members/index.ts 导出 `invalidateMemberDetails(epoch, userIds)`，由 046 在直接成员写入已确认成功后、恢复入口前调用并等待。userIds 是实际新增与移除的 OM 用户 UUID 并集，范围无法核实时使该 epoch 全部成员详情失效。046 同步刷新自己的直接成员集合。047 按当前会话 epoch、实体类型 user 和 UUID 定位全部详情变体，先递增读取版本并取消旧请求、移除旧值，再对可见实例重取，未打开项下次必重读。已离开的 epoch 不得触发新身份读取。失效后重读失败保留失败提示，不恢复旧关系或重放写入。Persona 判重、完整游标及 042 导航业务由 046 负责，047 消费其获准判重结果，045 负责公共装配。

## 2026-12-18 B1-R2-047 联合基线交接

本分支已增量落入正式 OpenAPI 和生成类型。集成以 045 → 047 → 046 → 048 → 049 为序，公共文件合并后重生成。以下是本树导出及装配条件，尚未通过跨分支验收。

- 045 在 `Services.member_visibility` 注入 `app.member_access.member_visibility(get_permission)`。仅在当前请求内调用 `await lookup(ctx, user.get("isAdmin") is True)`，标记取自刚验证的 OM 本人，禁止跨请求缓存。确认 OM 管理员时直接返回两项可见，否则 `get_permission(ctx, path)` 只以相同主体读取 user / team 资源权限。返回两项 bool 或 None，顺序为用户、团队，None 代表未知。045 持有设置入口汇总与注册。
- 045 在同一 Services 组合点使用 `members=create_runtime(om, timeout=approved_budget)`，导入路径为 `contexture_bff.api.members`。完整签名为 `create_runtime(om: OmClient, *, timeout: float | None = None, mixed_verified: bool = False) -> MemberRuntime`。047 仅提供工厂。未注入运行时时业务读取返回 members.not_configured，仍经 045 记录准入拒绝。不要直接将 046 的原始 directory 注入低层 bind_runtime。
- 工厂复用 045 require_settings_context、SettingsAccessService.require_personal、audit_operation。046 om_personas.directory 取全游标后，逐 ID 复核本人可见、排除删除项，再将可见集合交给 046 collisions。读取不完整或判权未知时不返回假空关系。Web 复用 046 personaLabel。三种来源均经 045 openMember 和相同 userId。
- 预算单位为秒。受信入口可在 request.state.member_deadline 放同一单调时钟的绝对截止点，不接受浏览器传值。二者均缺失时禁止开始聚合。不得用 OM 客户端单次超时填充。单元测试仅使用夹具预算。
- 047 使用公共客户端默认 GET 规则。请 045 联验目录、权限和单体无浏览域，委托不变。混合检索以 006 的 dataAsset 别名发起，原过滤和 must_not 保留，只添加一次本域、后代和无域 page 例外，不得将标签豁免应用到混合检索。通过联验前保持 mixed_verified=False。摘要经 006 AssetReader.summary 复核当前组、实体、领域与可见引用。首个完整性验证点为真实检索的精确总量、分片状态与排序证据，离线样本不能证明这些字段可得。
- 045 的 registerBatch 只需加载 apps/web/src/features/members/index.ts 中的 MembersAdapter，传入 SectionContext、access、domainFqn。047 不写 App.tsx。046 复用 MemberCandidateList、MemberDetailDialog 或宿主 openMember。成功变更后等待 invalidateMemberDetails(epoch, userIds)，再恢复入口。
- 047 的审计回调使用 045 的 caller、token_source、basis、target、action、outcome 形参。内存测试已验证 Schema、身份、调用来源与拒绝。members.read 跟踪只用操作名、状态、是否可核实及已确认的行数，未核实的资产查询记 unverified，不记零行。公共审计事件尚无独立行数字段，上游出站追踪、调用量与完整耗时关联仍需联验。拒绝和失败不得写入搜索词、个人资料与令牌正文。


### 本轮交接证据

- 合并起点 fead068 的 Services 已有 member_visibility 组合，尚未为成员路由绑定运行时。联合测试通过 Services 构造过程注入同一客户端，模拟撤回用户权限后，045 入口保留团队，047 拒绝名单并保留团队详情。
- 045 公共客户端 scope_search_filter 在该基线仅对显式 knowledge_page_search_index 加无域页面条件。006 混合查询发送 dataAsset，当前规则输出只有本域和点分后代。此差异须由 045 处理，047 保持 mixed_verified=False。即使公共条件修正，也须核实真实分片、排序及搜索降级证据后才可打开。
- 046 直接成员详情跳转和 refreshMembers 已用真实模块跑通。测试用已核实或未核实的差异驱动失效，未发起写请求。MemberCandidateList 保持受控，多页草稿由 046 持有。实际写入、读回与候选刷新仍属于 046 的门禁。


## B1-R3-047 基线 214d645 接入情况

- 045 已在 Services 组合点注入工厂，默认 timeout=None、mixed_verified=False。受信入口与获批运行时时限取早。047 在会话读取前启动计时，后续沿用同一绝对截止点，逐次检查 OM 读取。未配置时拒绝业务读取。公共事件仍需 045 提供可选的已确认行数，未知结果不能填零。当前行数经同一 trace 的成员日志和 span 关联，未写入公共事件。
- 046 可给 MemberCandidateList 的可选 onReadyChange 直接传入稳定的状态设置函数，初值 false。加载、换页、查询变化、失败及卸载均为 false，当前页读取成功后才为 true，包括已核实空页。切回相同检索词仍需等新响应。046 需将其与完整原始关系、写入资格和并发校验分别判断。当前页面就绪不能证明完整关系或允许写入。草稿归 046 持有，失效后仍按既有 invalidateMemberDetails 协议等待读取。
- 048 同组样本复用 Scope、owned_by_scope 与 in_domain。当前域 D、D.sub、D2、无域 page、无域非 page 及异域 page 均已核对。空白 FQN 和缺少后缀的 D. 归入不可核实，请 048 联查。纯标签例外不适用于 047 的混合查询。

## B1-R4-047 公共接入复验（历史）

- 在 c4f4f2a，Services 装配没有提供获批的聚合秒数，BFF 源码中只有 047 消费 member_deadline，没有生产赋值点。045 仅可传经批准的 timeout（秒），或在请求进入路由前设置 ASGI scope["state"]["member_deadline"]（同一事件循环 time() 的绝对秒数）。取有限值中的最早期限，包含会话读取。未提供时不能启动业务读取。已过期返回 504。浏览器头、单次 HTTP 超时和样本时长均不得参与。7 条路由已在内存验证无配置、入口期限、过期、撤权、断连，不构成时限核准。
- 045 的 2ca07bd 实际采用可选 row_count。047 在运行时绑定时核对签名，仅已完成且可核实的读取传行数，确认零条传 0，详情传 1。读取拒绝、失败或 unverified 时省略。旧回调没有该参数，仅有同 trace 的本区日志及 span，不能通过联合门禁。
- 本轮通过独立 Python 进程仅加载 2ca07bd 的 audit 与 om_client，其他模块均来自本区。合同复验覆盖 dataAsset、显式页面及两者混合，原 must、must_not 不丢失，域约束和无域页面分支只注入一次。读取窗口仍为 mixed_verified=False。需要真实分片、检索降级与完整排序证据方可重新评审。
- 046 的 PersonaForm → DirectMembers → MemberCandidateList 已用真实组件回归。换页未完成和权限未知时提交被阻止，重读成功保留草稿。只有已核实直接关系变更才通知详情失效。此测试未发送写请求。

## B1-R5-047 当前接入（基线 9f492f5）

- 045 仍独占 App、SettingsHost、main.py 和公共客户端。按 045 contracts/integration.md 的公共审计与范围规则，047 直接使用正式 audit_operation。包装器必须转交关键字参数。成功且确认的行数包含零，详情计一，未核实、拒绝、失败不传 row_count。记录操作名和适用的 userId、teamId、assetId，不带原始请求、个人资料、搜索词、路径串、游标或令牌。
- 045 宿主传入的 epoch、signal 已在 MembersSection 传给用户目录、团队名单和详情。046 请将 PersonaForm 的同一对参数经 DirectMembers 传入 MemberCandidateList，保留稳定的 onReadyChange。可选参数仅用于独立挂载，省略 epoch 的调用限于默认代次 0。基线尚缺 046 的透传，集成时复核实际表单。
- 046 已确认变更时等待 invalidateMemberDetails(epoch, userIds?)。传非空 UUID 集合重取命中详情和本代全部活动成员页，即使变更用户此前不在当前页。省略集合刷新本代全部，空数组表示无变更。保留查询、所选团队路径和页游标，页失效按 409 提示重读。重读前废弃旧结果，取消旧请求，失败不回退。候选保留受控草稿，未就绪时由 046 禁止保存。宿主取消移除监听并清空，旧响应不得覆盖。树结构和团队资产不因 Persona 变更重取。关闭页面下次挂载重新核权。
- 默认 Services 装配 timeout=None、mixed_verified=False。BFF 源内无生产 member_deadline 赋值端。目录和权限走 OmClient 默认规则，不给资产自行豁免。公共 dataAsset 查询已含无域 page 条件，仍缺真实权限、筛选、精确总量、分片和排序续页证据。045 待受信聚合上限及独立检索证据核准后分别装配。047 不接受前端预算，不推导秒数。048 只按同一主体、组 UUID、类型和领域对账，排除列和其他归属。

## B1-R6 受信时限与混合检索

联审批准 045 在现有 BFF 进程配置注入可选聚合上限。0991a13 的组合点仍固定传 None。已离线组合 045 的 3c74430 与 047 的 160a20c。以下约定取代第五轮待接入说明。

- `packages/py-core/src/contexture_core/config.py` 的 CoreSettings 前缀为 CTX_，load_settings(BffSettings) 对应 **CTX_MEMBER_AGGREGATE_TIMEOUT_SECONDS**。045 的 `settings.py` 声明 member_aggregate_timeout_seconds，`main.py` 的 Services.bind_settings_reads 将其传入 create_runtime(timeout=…, mixed_verified=False)。缺省 None，无默认秒数。仅接受有限正秒数，严格小于 deploy/charts/bff/values.yaml 的 requestTimeout 60s，非法配置在加载阶段失败。网关若缩短，需另验实际可用窗口。秒数待测待批，本轮不设值。
- 七个 GET 共用 MemberRoute。路由准入时记录单调时钟起点和受信 ASGI state.member_deadline 绝对秒数，取入口期限与起点加上限的较早者。会话刷新只能收紧。本人资格、权限、目录、Persona 判重、路径、重放分页、搜索和摘要共用剩余时间。未提供任一来源时有效会话返回 503 members.not_configured，零 OM 业务读取。已过期或执行超时返回 504 members.timeout，断连取消在途工作。保留会话与授权拒绝优先级。拒收浏览器预算、单请求超时推算和伪造请求头。预算 span 属性 budget.source 为 ingress 或 runtime，budget.seconds 为有效总秒数，upstream.calls 是受控读取次数，底层重试与取消后调用数仍需上游记录交叉核对。
- 预算与混合能力分别授权。仅内存测试显式注入 mixed_verified=True。正式默认禁止 dataAsset。分片缺证时列表 unverified、摘要 502，明确失败 502，检索 timed_out 为 504。当前域完整校验所有域引用，摘要先核验原始 FQN、归属、删除和领域证据，再由 006 投影。缺失 domains 不能证明无域，已删除的组引用不能证明当前归属。
- 0991a13 已有 PersonaForm → DirectMembers → MemberCandidateList 的 epoch、signal 透传。沿用第五轮失效协议，实际写后重取仍须 T065 验证。

## 第七轮组资产门禁（10483b2）

主协调已核实实际 Deployment 的 30 秒配置。经授权，生产入口仅改 members 工厂一处。unscoped_verified 缺省 False，由 main.py 显式传 True，mixed_verified 仍为 False。会话必须提供 OmScope 且 domain_fqn 为 None。空串、缺失作用域、已选领域均不可使用该放行条件。权限、受信时限、审计不变。

- 本人调用 dataAsset，原有删除和类型过滤不变。限定同一个 nested owners 引用同时满足 owners.type=team 与 owners.id 为当前组 UUID，再核实命中自身的有效归属。不能合入个人或其他组所有权。
- 当前仅接受单次完整响应。超时、失败分片、无执行证据、非精确总量、返回条数与总量不一致、超出本批容量、排序缺损或重复均不得判空。严格核对 sort 与原始 id、name 一致以及 UUID 严格升序，先验证整批再逐项检查可见性。未启用生产 search_after 跨批。浏览器翻页重查完整批次并验证已读前缀，摘要重新检查目标归属、授权和原始字段。
- 本地依据为锁定 OM 69b4f421 的 openmetadata-spec/src/main/resources/elasticsearch/en/table_index_mapping.json:489–503 及 openmetadata-service/src/main/java/org/openmetadata/service/search/QueryFilterBuilder.java:105–106、elasticsearch/ElasticSearchSearchManager.java:1721–1728、opensearch/OpenSearchSearchManager.java:1789–1796。048 对照见 services/bff/src/contexture_bff/adapters/om_my_data.py:151–162。主协调现场证据为 groups.log、sortkeys.log 的两账号两组交叉核对，脱敏结论见验收单。

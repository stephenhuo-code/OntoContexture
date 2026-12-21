# Persona 管理集成约定

设计输入为 2026-12-18 的 045-personal-settings、047-members 各自 specs 同名目录下的 contracts/integration.md，以及 042 [调用规则](../../042-ai-shell/contracts/om-client-rules.md)。[046 OpenAPI](personas.yaml) 仅供评审。主协调在集成窗口增量合入 contracts/openapi/bff.yaml，复用已有 session、WriteOutcome 和统一错误，合并时将本草案的 session 要求明确写至每个新增 operation，避免继承公共 Bearer 选项，再生成 packages/ts-api。路由注册先放字面量 system-default，再匹配 UUID。

## 接入及隔离

- 045 独占 SettingsHost、GET /bff/v1/settings/access 与 navigation 注册。046 只从 apps/web/src/features/personas/index.ts 导出 PersonasAdapter 和展示逻辑，045 在 App.tsx 通过 registerSettingsSection 统一注册、注销 personas，适配 SectionContext.target 的 personaId。仅 personas=visible 挂载。unknown 提供重试，denied 清空。#personas 和返回同样核权。remember/restored 只保存过滤、页位置、选中 ID、滚动和焦点。pushLayer 让 Esc 仅退出顶层。身份切换、关闭或撤权清理草稿和缓存，检查 signal 与 epoch 丢弃迟到响应。
- 所有新接口仅用 ctx_session，纯 Bearer 返回 401。BFF 依会话取身份，复用现有请求防护及本人委托，每次调用 045 require_personal(ctx) 并核实本人 loggedInUser 的 OM 管理员资格与实际目标权限。不得从浏览器接受操作者、角色、领域、Persona、原始补丁或 OM 请求头。明确无权 403，不存在 404，未知资格 503。直达、重试、候选及返回均无权限旁路。
- 详情需同时为织境管理员才可 open({section:"navigation",personaId})，目标必须经 042 授权列表确认，不能回退首项。独立 navigation 只按织境管理员进入，无需 OM 管理员或本人 ViewAll，不触发 personal、046 或 047 内容请求。两条入口同用 PersonaNavEditor，文档由本人实际读写权控制。
- 047 拥有 MemberCandidateList({selected,onChange,disabled})，用 GET /bff/v1/members/users 的 q、limit、after 和 items[].user、next，selected 为完整 UserRef[]。046 以 047 授权的有效用户为候选，原始选择由详情完整直接关系初始化，搜索换页不清除。提交前 BFF 同进程复用 047 范围和目标判断，禁止自调 HTTP。成员详情经 openMember(userId) 核 memberUsers 后复用 MemberDetailDialog 和 GET /bff/v1/members/users/{userId}。返回恢复来源，隐藏资料不在 046 补取。候选失败保留选择，阻止未核实的变更。

## 上游及状态

| 浏览器操作 | 本人 OM 公开操作（相对 /v1） | 判定 |
| --- | --- | --- |
| listManagedPersonas、getManagedPersona | GET /personas，GET /personas/{id}，需关系时 fields=users | 完整授权后才返回成员及唯一计数，不确定返回 null。详情和列表以 type + UUID 对齐。canEdit、canManageMembers 分别按门禁与目标能力计算 |
| createManagedPersona | POST /personas | 仅 name、displayName、description 及可选 users UUID 数组。同名冲突 409。单次创建并核对成员，不分两次写或用 PUT 覆盖 |
| editManagedPersona | PATCH /personas/{id} | 根据原值生成仅涉及 /displayName、/description 的增改或清空操作，读回确认其他字段未误改 |
| changePersonaDirectMembers | PATCH /personas/{id} 的 /users | 仅接收增删键，按[模型](../data-model.md)从完整关系计算引用集合，校验 UUID 不重复且互斥。拒绝过期编辑，不修改 Group、User 默认或角色 |
| getPersonaSystemDefault、changePersonaSystemDefault | 完整读取 default，再核对单体。设计目标为 PATCH /personas/{id} 的 /default | targetId 非空设置目标，取消只对 expectedId 写 false。拒绝两者相等。不能用两次补丁模拟替换。跨记录保护未证明，canChange=false，PUT 禁写 |
| 042 session、persona、personas、navigation/{personaId} | 复用 om_shell 的本人读取、切换、GET /docStore/name/persona.{fqn}、POST /docStore 或 PATCH /docStore/{id} | 保持 /bff/v1/shell 下原路径、认证和返回结构。GET /shell/personas 仍返回 personas 数组。PUT 导航的 outcome 与 navigation 按原约定，完成后再 GET 核实，核实失败显示未确认。只在明确文档不存在时创建，拒绝全隐藏及覆盖未知字段 |

### 完整性与 Q3

Persona 遍历复用 persona=False、domain_rule="none"，不放宽底座可见范围。OM after 当不透明值，重复游标、重复 UUID、缺失分页结构、异常页或中断均中止，标明不完整并从头重试。已知总量矛盾需复核，不能单凭 total 断言完整。稳定集合全量判重后按关键词过滤、固定名与 UUID 稳定排序。046 的 next 仅承载查询、授权范围、结果摘要和位置的不可逆摘要定位信息，后续请求重新鉴权并重算完整序列匹配页界，不作为授权。失效时 409 重开首批，不拼接两份目录。无跨请求快照保证，验收以稳定集为准。

共享展示函数输入固定名、可选显示名和同一授权全集中的重名标记。046 nameCollision 对应 047 PersonaLabel.disambiguate。045 个人与团队默认同规则。042 PersonaRef 仍保留 id、fqn、name（展示文本），计划兼容增补可选 fixedName、disambiguate，按授权范围在 BFF 补齐新界面所需信息。普通用户仅用本人可见引用，无需管理目录。重名显示“展示名（固定名）”，相同只写一次。无法核实时不猜测唯一性，禁用有误选风险的操作。改名、换人、分配及默认写后使相关投影失效。

### 条件、返回及审计

1. baseline 仅供比较，取会话主体、租户、目标、基线类别（详情或系统默认）、原版本及规范化原值的确定性摘要。详情涵盖可编辑字段及排序后的直接 UUID，默认涵盖当前默认或空标记。每次核权后重算，不将摘要当授权或版本。版本或相关原值变化拒绝旧稿。默认旧确认失效返回 409，重新 GET 最新值。设置意图仍有效时明确新旧对象并再次确认，取消过期时退出原确认且仅展示最新状态，不能变成设置或取消另一项。
2. 复用 045 唯一维护的 OmClient.request_versioned 及 request_write_if_match。仅接受同一次本人 GET 的同实体 EntityTag，response_etag 只留内部。if_match 为数值 version 按 OM 规则生成的 `W/"<version>"`。拒绝无版本、伪造头、通配和跨对象复用。旧 request、request_write 与 WriteOutcome 不变。单体 PATCH 仍需通过 [D3](../research.md) 的版本、落库条件和回滚门禁。无能力返回 503 om.conditional_write_unavailable，禁止无条件重试。412 或已证实的条件失败经 om.precondition_failed 转 409，其余冲突保留原语义。
3. 校验错误 422，依赖异常 502/503，超时 504。已受理的 200 中仅 completed 且读回一致为 verified，无法核实为 unverified。pending_approval 和 in_progress 为 deferred，交 042 WriteOutcomeNotice。响应丢失先读回，不重发。错误按统一 code、message、trace_id 返回，无权清理数据。每次读、写和前置拒绝复用 045 公共审计，记录受信主体（未认证时明确缺失）、调用方、令牌来源类别、授权依据、目标范围、动作、结果与 trace_id。仅记必要标识和计数，禁记凭证、版本标签、正文及名单。

## 联审责任与能力信号

- 分区并行开发。主协调按 045→047→046→048→049 串行集成公共 OpenAPI、生成客户端及 main.py。046 仅交付本区七操作增量、路由和测试，保留逐操作 session。合并后重新生成并 check。045 独占 Web 外壳与组合注册、047 可见性注入、公共审计、条件写及领域策略。046 调用 045 已核准的目录无领域策略，混合搜索保留无域页面，不覆盖默认头或绕过权限。046 提供完整遍历与判重函数、导航行为要求和专项测试，045 负责接入 shell、om_shell.py、api/shell.py。
- 管理页每次成功响应均含 canCreate 与 canCreateWithMembers，包括空页和无匹配。前者要求 G1、本人创建授权及 G2 唯一性已证。后者还要求 047 候选资格与初始关系事务已证。仅允许 false/false、true/false、true/true。未知按不可用。前者为假不开放提交，只有后者为假时仍允许无成员创建，不能静默丢弃已选成员。信号失效须重取，每次提交独立核权，明确拒绝 403，能力不足 503，同名冲突 409。已获权草稿保留。
- 成员变更读回确认后按主体和目标 UUID 通知 047 失效并重取已打开的名单、候选和详情，未打开的投影下次进入重读。换人清缓存，不把未核实结果乐观回填。045 负责外壳持有集合刷新。

## B1-R2-046 联合基线接入

基线 `fead068` 已包含七项 046 路由和生成类型。045 在 Services 组合点绑定 `list_navigation_personas(om, ctx)` 和 `collisions(rows)`，独立导航继续经 042 的 `/bff/v1/shell/personas`。选择和默认重判的实际实现随 045 留在 `om_shell.py`，046 通过共同应用调用核对，不复制到另一服务。导航 GET 有管理员编辑的 raw，PUT 只回公开结果，必须用文档 GET 校验持久值。保留 042 既有授权与读回逻辑。

### Web 分区

- 保留 045 现有延迟导入 `PersonasAdapter`。它等价于无参数 `createPersonasAdapter()`，返回兼容 SectionContext 的组件。**生产保持无写入回调**。BFF 四项修改均保持 503，授权拒绝和校验失败按原契约处理。
- `createPersonasAdapter(actions?: PersonaActions)` 供内存组件验证。类型由 `apps/web/src/features/personas/index.ts` 导出。仅内存测试注入 `write(command, signal): Promise<PersonaMutation>`，command 分为 create、edit、members，后两者含 id，body 取对应生成契约。独立可选 `changeDefault(body, signal): Promise<PersonaMutation>` 用于验证过期确认。没有提供浏览器写传输，不能仅凭前端许可接入生产。
- `refresh(signal): Promise<void>` 由未来获准的组合层按当前会话重取持有及活动投影。046 在成员关系已完成且核实后先等待 047 的 `invalidateMemberDetails(epoch, userIds)`，再等待 refresh，随后重读本区详情。未打开的页面下次进入重取。读回失败不重放。
- 045 的 `useCapabilities().memberUsers` 必须为 visible 才显示成员引用。通过 `openMember(userId)` 由 045 进入 047 的详情，返回按 UUID 恢复焦点。047 在当前基线提供 `MemberCandidateList` 和活动详情失效，尚无候选状态回调和活动名单、候选失效协议。候选失败保留选择和原组件重试。开放关系写之前需协调 047 补充候选状态、刷新接口及提交前服务端资格复核，045 提供同会话持有重取。不以页面勾选代替授权。

## B1-R3-046 联验补充

以下更新第二轮的状态说明。公共基线仍为 214d645，未将其他分支合入本树。

- 047 的 f446a30 新增可选 `MemberCandidateList.onReadyChange(ready: boolean)`，ba47283 补同条件重搜。046 通过 DirectMembers 传入稳定回调。成员调整、带成员创建在未核实期间禁交，包括表单提交事件。允许继续搜索和重试，未选成员的创建独立判断。214d645 仅能从当前页勾选获知已加载，不能独立报告后续搜索失败，集成须包含 047 回调。生产不提供写动作。
- BFF `member_target(ctx, get, before, add, remove, *, member_users)` 接受完整直接 UUID 集合和两个差集，逐个复用 047 Directory.entity 核验变化用户。它不读取隐含的继承关系，不授予写权，不保证原子性。接入还需本人实时权限、与提交基线匹配的完整快照、受保护更新及独立读回。
- 仅 completed 且 verified 后，直接关系变化按增删 UUID 通知同一 epoch 的 047 活动详情。新建和修改显示名可能改变其他 Persona 的重名展示，通知同代全部活动详情。退出旧候选视图后等待 045 refresh，再重取管理详情。系统默认也需 refresh。失败不得重放，离开原会话后不得更新新会话。047 活动名单与其他已打开候选仍需提供刷新约定，当前不能宣称全部投影已重取。
- 046 导航目录对任何页缺失、空或纯空白 FQN 返回 502。045 需同步消除 om_shell.py 的 persona_ref 和 save_navigation 对单体 name 的回退，缺真实 FQN 时禁止按推测地址读写。保留原 042 入口和权限规则。

## B1-R4-046 接入点

- 045 在 `api/shell.py:get_shell_session` 可把当前 `load_user`、`resolve` 两步合为 `user, resolution = await load_current_persona(svc, ctx, persona_id=..., persona_state=...)`。从 `contexture_bff.app.personas` 导入，参数取当前会话行或 None。仅替换这两次调用，保留身份校验、审计、领域、会话回写及导航读取。沿用已注入判重的 ShellService，按最新本人记录重判。选项变更仍调用 switch_persona 重新核权，失去持有返回 409。不可将管理全量目录当作本人持有，不可为判断个人默认调用管理员接口。
- Web 045 可从 `features/personas/defaults` 直接导入 personalDefault 和 switchFeedback，避免在外壳载入分区组件。前者接收最新个人引用、当前持有数组和已核实系统默认 UUID，null 为空，undefined 为读取失败。已由 BFF 判定的资料字段直接沿用 BFF 结论。后者在选系统项且未持久化时仅显示“已切换”。现有 ShellSessionProvider 仍用 045 自身文案，待其接入。切换失效和跨页恢复由 045 宿主处理。管理后刷新必须受同一登录实例与 AbortSignal 约束，保留未完成编辑保护。
- 047 的 onReadyChange 已在 c4f4f2a 接入，勾选事件不再自行宣布候选加载完成。失权卸载管理成员视图，复权重新读取详情，丢弃迟到候选。核实成功才调用 invalidateMemberDetails，按 UUID 刷新活动详情，重读当前 046 名单，下次打开候选重新查询。047 的 detailInvalidation.ts 仍仅登记详情，独立活动目录与候选的作废尚待 047 配合。
- 042 的单体 FQN 缺失已被拒绝。T060 仍需 045 在 save_navigation 和单体读取中比对返回 UUID 与请求目标，校验文档结构，只有明确 404 方可创建。当前 OmClient._body 将允许的 404 与无内容都转为 None。建议读取文档时保留默认的 404 异常，单独识别 upstream.not_found，其他空值或错误直接拒绝。复测用 [probe_navigation.py](../probe_navigation.py)。

## 第五轮接口复验（基线 9f492f5）

以下为本轮状态，前几轮的缺口记录保留作历史。

| 需求 | 实际接入与证据 | 后续边界 |
| --- | --- | --- |
| T060 两入口与权限 | 045 的 api/shell.py、adapters/om_shell.py 在现有 042 路径复核织境管理员与本人授权。test_persona_navigation.py 用无 ViewAll 的织境管理员遍历 100、101、200、201 项，管理入口仍拒绝。导航读拒绝、写拒绝和故障分别断言。 | 未授予 OM 管理能力，管理详情的导航预选仍仅双管理员。 |
| T060 定位与合并 | 045 e2b840f 已并入。probe_navigation.py 三项、test_shell_navigation_guard.py 和 test_navigation_*.py 覆盖 UUID 错位、缺 FQN、空 doc、204、明确 404、未知项位置、全隐藏和其他字段保留。 | 只有明确不存在才走创建，读取失败不建稿。 |
| T060 生效 | test_persona_navigation.py 的 lost 在写后丢失文档，独立 GET 触发 502；正常写后再次 GET，与有效配置一致。审批和异步不冒充生效。 | T059 另以实际 docStore 对照其他目标、额外字段与未知项，未运行。 |
| T043 失效 | PersonaForm → DirectMembers → MemberCandidateList 透传 epoch、signal。已核实成功时先卸载本次选择器，再通知其他活动投影，等待 refresh 后重新读详情。047 9db0889 在隔离副本联验目录、候选、团队与详情。 | 基线未含 047 新订阅。生产管理写和 045 的受保护写后刷新尚未装配。 |
| T051、T052 重判 | b80db87 的 045 api/shell.py 调用 load_current_persona，保留 om_shell 的判定与切换重读。ProfileSection 使用 personalDefault，带信号的切换使用 switchFeedback。 | b80db87 的无信号头像分支曾走旧长文案。045 在 83f2566 统一首次选择、菜单与资料反馈。5bde15b 定向复验已通过，见 [T052 证据](../test-evidence.md#t052-与-t066-补充复验)。 |
| T010、T020 | 复用 SettingsRoute，每个管理端点一次审计决定，user.self 单列。三项 GET 保留状态、错误码、追踪号并屏蔽上游细节。非布尔默认或不完整关系不生成可写依据。 | G1–G3 未批准。审计通过不表示已接入受保护的成功写路径。 |

T038 只从授权运行器核对 OM。锁定源码 PersonaResource.java:525–602 提供 /v1/personas/{id}/context、/v1/personas/me/context 和 format=json。PersonaContextAccess.java:56–82 校验成员并解析回退，UserRepository.java:838–848 的 getDefaultPersona 可能返回系统项。实际对象读取 personaContext.json:139 的 persona 引用。无公开的 046 浏览器上下文代理、离组控制或失效测量接口，不推测路径，不将测试权限转给浏览器。

## 第六轮宿主与读取基线

- 045 提供可选的 `SectionContext.refreshPersonas(signal: AbortSignal): Promise<void>`。只有同一登录实例、当前视图、准入与权限重读通过，并且本人持有、选择与导航已更新才能 resolve。视图过期、撤权、换人或读取失败时中止或 reject，不得沿用上次结果。宿主保留 openMember、remember、pushLayer 与路由栈所有权。
- 046 继续导出 PersonasAdapter。无上述回调时无生产管理写动作。具备回调时仍使用空的本地放行列表，不从 URL、组件属性、配置响应或身份推导 G2/G3。仅离线测试在工厂构造时给定路径并拦截全部 fetch。路径独立，带成员创建同时要求创建与带成员创建通过。页面还须核对本人权限、对应布尔能力、目标和基线。正式放行须另行审查各条路径。
- 核实直接成员修改后先退出当前候选订阅，按 epoch 与变更 UUID 通知 047，等待活动候选、名单及受影响详情重读，再通知 045，最后重读 046 详情。改显示名或创建时废弃整组引用以重新判重。管理目录返回时重新 GET，过期游标从首页重读。创建已核实后释放表单浮层再打开新 ID。刷新失败不可重放写入。
- 已知目标的核实结果必须能确定同一 UUID。创建取新 ID，编辑与成员取目标 ID，默认取 targetId，取消取 expectedId。契约允许未知时省略 id，但前端不依据缺失 ID 宣告生效。状态、核实标记、审批与作业字段矛盾，或含错误对象和未知结果时按未核实处理。
- G1 已确认，G2、G3 仍关闭。详情与现有默认项通过 045 request_versioned 单体读取，不暴露原标签。详情摘要绑定主体、租户、类型、目标、版本、字段与完整排序后的直接成员 UUID。系统默认比较集合与单体，当前为空时仅在具备版本信息的非空目录生成空选择摘要。摘要不证明条件落库、全局原子性或回滚。所有写能力仍为 false，合法写意图在核权与输入校验后返回 503，不借预检补发上游请求。

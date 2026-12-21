# 045 技术调研与取舍

2026-12-18。仅核对本地源码，应用基线 219153a，规格 16feafd 及格式补正 d9588a1。产品依据见 [对照与版本历史](om-parity.md) 和 [规格](spec.md)。下文 B 为 services/bff/src/contexture_bff，W 为 apps/web/src，OM 为主工作区 third_party/openmetadata/src（2.1.1，69b4f421），J 为其 openmetadata-service/src/main/java/org/openmetadata/service，S 为其 openmetadata-spec/src/main/resources/json/schema。行号以这两个源码基线为准。

## 身份与授权

B/api/deps.py:73–84 的 session_row 用于确认实际会话，强制检查其存在且主体与受信 WebContext 一致，禁止混用冲突凭证。采用现有会话 → 本人委托 → OM 本人实体 → 操作判定。B/api/shell.py:43–92 的织境管理员只能判定独立导航资格。J/resources/teams/UserResource.java:613–653 以当前主体解析 loggedInUser，可能同步角色，避免重复轮询。只在同一请求内共用已核实的同一主体。J/resources/permissions/PermissionsResource.java:53,82–92,125–155,296–315 支持资源、指定实体和本人 debug/me。外层核实本人 isAdmin 或本人 user UUID 上明确允许的 ViewAll，禁止使用其他主体查询、仅 ViewBasic、条件未知、全局角色名放行。资源级 user/team/type 列表资格按 OM 可查看语义独立求值，列表可见仍逐对象复核。本人简介只在实际可编辑 description 的授权证据成立时开放，已知拒绝或判不清则关闭。J/resources/teams/UserResource.java:1279–1346 的本人路径仍进入 patchInternal，不能据本人身份推断可写。

B/adapters/om_client.py:42–66,120–166 对 GET 有自动领域处理。已登记的本人身份读取按 042 规则使用 domain_rule="none"、persona=False。其余授权和目录通过 045 统一登记的 auto 规则处理，锁定路径和字段，保留委托鉴权，不接受业务方自选范围。资产查询维持 042 范围。放弃全局身份缓存和浏览器自报权限，防止跨主体或迟到数据复用。详见 [入口协议](contracts/integration.md)。

## 资料和摘要取数

采用 S/entity/teams/user.json:45–56,69,97,115,132–148,169–185,210 及本人允许读取的字段。B/adapters/om_users.py:32,104 附近有 contexture.local 建档逻辑。仅 isEmailVerified 严格为 true 且能排除技术地址才投影邮箱，域忽略大小写，不回退登录凭据。头像沿用登录头像组件，无可靠图像使用已有占位。禁止透传原始 User。简介缺失须区分已确认空与投影不明。

成员关系和摘要分开核验。J/security/policyevaluator/PermissionDebugInfo.java:16–89、PermissionDebugService.java:246–314（同目录）提供来源、策略、规则及 summary。直接采用 totalRoles、totalPolicies、teamCount、totalRules 及两组操作，保留各路径出现次数，不按显示名重算、相抵或拼成最终授权。拒绝用成员关系推算策略，也不将缺失摘要映射成零。摘要解析不完整即整块失效。

## 条件写的真实边界

选择 [OmClient 扩展协议](contracts/integration.md)，沿用 B/adapters/om_client.py:178–191,231–306 原请求与 WriteOutcome。拒绝转发浏览器头、客户端自行组装补丁、仅比较原文后普通写、盲重试。原文比较保护打开编辑到提交间的冲突，数据库条件保护服务端最后读取到落库的竞争，两者缺一不可。

1. J/OpenMetadataApplication.java:490–491、resources/filters/ETagRequestFilter.java:30,40–54 读取 If-Match。ETagResponseFilter.java:75–105 的强响应标签包含投影信息。J/util/EntityETag.java:56–82,91–129,149–173,199–204 明示不同投影需要 OM 弱版本条件 `W/"<version>"`。按 OM/ingestion/src/metadata/ingestion/ometa/mixins/patch_mixin.py:79–111 的 _entity_etag 格式从本人读取的同一实体数值版本构造，缺少版本禁写，不沿用无条件回退。禁止把强标签作为唯一条件或用于跨投影比较。
2. J/resources/EntityResource.java:1341–1381 → jdbi3/EntityRepository.java:5147–5205 重新读 patchFields，非空条件启用乐观锁并 validateETag(..., true)。同文件 5306–5325、5547–5565、11432–11475 传递标志，13386–13391 开锁时跳过会话合并。13181–13218 区分版本变化与实体变更，存在不升版本的写入。不能从 PATCH 成功推导下次一定能发现竞争。
3. 同文件 948–957、7183–7235 传递 expectedVersion，含副作用的准备步骤先锁定检查。jdbi3/EntityDAO.java:193–212 按 id 与版本更新，零命中触发前置条件失败，exception/CatalogGenericExceptionMapper.java:83–84 对应 412。须确认目标路径未绕开版本写、影响行数处理和事务。校验前失败不能证明提交阶段回滚。

| 路径 | 依据与风险 | 准入决定 |
| --- | --- | --- |
| 045 User.description | J/jdbi3/UserRepository.java:381–397 声明准备有副作用。EntityRepository.java:11983–11993 可能保留旧值或净化后记录变化 | 核实新增、替换、清空逐次升版及双写排他。纯文本换行或空白若被改变，不宣称保存成功。未证明前只读 |
| 049 User.extension | EntityRepository.java:11909–11911,12338–12399 有独立扩展处理 | 分项验证扩展表、用户版本、简介并发、清空及冲突后无残留，不借用简介结论 |
| 046 Persona | J/resources/teams/PersonaResource.java:827–853，jdbi3/PersonaRepository.java:129–138,282–296,501–539 在准备时可清除其他默认记录 | 标量、直接成员关系各证升版与回滚。即便编辑已默认对象也检查清旧副作用。Q4 过期确认拒绝并刷新再确认，单目标版本无法锁住另一个默认。无法证明跨记录原子校验与回滚时，设置、替换、取消和触发同类副作用的编辑均禁用 |
| 049 Type 定义 | J/resources/types/TypeResource.java:477–501,610–635，jdbi3/TypeRepository.java:173–214 的追加 PUT 经 addCustomProperty 与 createOrUpdate，未见同一条件链 | 不以预读代替锁，禁止该追加。单体 PATCH 也须先证明允许该动作、同名唯一、升版及关系回滚，否则保持禁用 |

以上均为开放写入前的实测门禁。执行 [并发矩阵](quickstart.md) 后逐路径登记证据。若审批延后应用不能证明同等保护，禁止该模式下发起变更。无新增底座接口、补丁、服务或锁表。

## 复用外壳与分区

W/shell/ShellLayout.tsx:11–22 既有 Outlet 和资产条件上下文必须保留。采用同一宿主叠层和 integrations.ts:40–70 注册模式，放弃路由替换重建背景。W/shell/DomainPicker.tsx:55–65、browser.ts 的重载是切域边界，旧内存栈不可恢复。仅 048 在本人会话绑定且重核通过后消费一次恢复意图。紧凑偏好只作为 useCollapse.ts 初始输入，不保存手动开合。

042 的 PersonaRef.name 展示用途见 contracts/openapi/bff.yaml 的 PersonaRef，不能据它还原固定名。B/adapters/om_shell.py:421 附近的分页须与 046 一起验证完整性。与 046 对齐，计划由 BFF 在既有授权范围内兼容补充可选 fixedName、disambiguate，保留 name 含义，按 UUID 传递选择，保留管理侧独立固定名。无个人资格也只使用 042 已授权范围，不调用 046 管理接口补全。无法完整判重时展示不可核实并阻止歧义选择。独立导航沿用 PersonaNavEditor，增加可选预选目标，不复制编辑器。042 本人默认与系统值的可辨识限度依 FR-014 至 FR-017 处理，禁止根据过去写入结果猜测。

## 联审补证与验证界限

- I1。B/api/shell.py:90–98 与 contracts/openapi/bff.yaml:1922–1929,1960–1969,1984–1987 只有当前项、持有集合及当次保存结果。本人默认在 profile 单独核实，不从切换历史推导。B/adapters/om_shell.py:34–38 将缺失集合视空，需先判定本人读取完整性。
- I2。J/security/policyevaluator/PermissionDebugInfo.java:61–74 及 PermissionDebugService.java:246–314 在同目录，汇总使用规则 effect 和 operations。沿授予路径投影两组操作，不透传条件，不按总集合反推来源。
- A1。B/adapters/sessions.py:91–92,129–142,159–164 每次新会话产生独立随机值，同一会话刷新按原键更新。B/api/deps.py:29–45,68–83 能在服务端取得有效会话。W/auth/SessionProvider.tsx:68–84 只比较用户，W/shell/ShellSessionProvider.tsx:48–61 缓存按 userId，跨标签通知无法独立证明连续性。故采用[042 兼容增量](contracts/integration.md)，仅比较用途限定的派生标记，不引入数据库或身份凭据。B/api/shell.py:209–239 现有应用请求没有该校验，升级和真实复验前不得宣称恢复完成。
- U1。B/adapters/om_shell.py:232–255,399–406 的 completed 来自本次合并，本人 GET 可能回退默认。W/shell/PersonaNavEditor.tsx:258–265 原先立即通知并关闭。保留 042 路径，按接入协议额外读取并比较。
- U2。B/audit.py:21–37 的通用写事件缺少读取、授权依据及操作结果。045 先补公共结构化事件和拒绝路径测试，旧写接口保持兼容。没有受信来源不伪造。
- B/adapters/om_client.py:81–117,120–155 既有缺域分支未单独限制实体类型，向已有 should 添加 must 还可能改变原条件的匹配要求。新范围以原查询整体为独立必要条件，知识页面例外同时要求已验证页面类型和缺域，不能只靠混合索引中含页面判断。原过滤不可解析时拒绝扩大查询。GET 与 POST 同测。
- U3。J/jdbi3/EntityRepository.java:5174–5201,7183–7235 和 EntityDAO.java:193–212 存在不同失败位置。BFF 同步读后并发不能保证进入存储竞争分支。仅接受锁定构建对应的上游真实事务测试或等效受控链路证据，详见 V7。无法取得阶段证据时禁写。

### 049 权限与字段目录的领域证据

J/resources/permissions/PermissionsResource.java:95–121 的资源权限取当前主体（不提供 user），J/resources/types/TypeResource.java:87,272–295 的类型列表按 category 和分页取数，S/entity/type.json:19 枚举 field、entity。两处均未声明 domain 过滤。B/adapters/om_client.py:64–68,138–166 的自动分派不识别这两条集合路径，会进入兜底追加 domain。specs/042-ai-shell/contracts/om-client-rules.md:25–33 只为已登记用途开放显式 none，不能宣称已有目录例外。按接入协议在 045 统一登记精确路径的 auto 规则并回归，保留其他普通列表过滤，真实跨域一致性待验证。

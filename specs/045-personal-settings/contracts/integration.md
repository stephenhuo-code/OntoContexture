# 045 接入约定 · 046、047、048、049

2026-12-18 评审稿。以下为接入设计，实施时合入现有 Web、BFF 和生成客户端。045 维护下述公共文件。业务分区不各自修改外壳和 OmClient。各分支先依契约做隔离测试，045 合入后经主线引入。未注册时不挂载、不预取、不提供假内容。

## 身份与入口

浏览器只使用织境会话，WebContext 另强制 session_row，纯 Bearer 返回 401。BFF 从受信会话确定租户与人，以本人委托核实 OM 身份。禁止由浏览器选择操作者、组织、权限、Persona 头或默认领域头。下述 userId 是被查看的 OM 用户 UUID，不是登录标识。引用以 type 和 OM UUID id 比较，可附 name、displayName、fullyQualifiedName，列按 006 的父表和列定位例外。显示名不得作键。

第九轮确认的 `#menu` 由 046 实现头像菜单。头像旁依次为姓名、角色、租户三行，不带字段前缀或用户 UUID。仅在真实登录名可用时并入角色行。当前会话未提供独立登录名，不从 user_id、邮箱或姓名推算。头像缺省使用通用人物插画，不硬编码个人信息。此决定限菜单资料头，个人资料页沿用 FR-008。

045 独占 GET /bff/v1/settings/access（getSettingsAccess，无参数）。每次进入均核对目标资格，符合下述条件的普通正向切区可复用入口快照。200 对象所有字段必填，各值均为 visible、denied、unknown 三选一。例为织境管理员无本人 ViewAll。

```json
{"personal":"denied","navigation":"visible","personas":"denied","members":"denied","memberUsers":"denied","memberTeams":"denied","properties":"denied","assets":"denied"}
```

### 第九轮 · 045 面板入口复核

- 首次打开、关闭后再开、显式直达、带实体或标签参数的跳转、返回、重试和切域恢复均重新请求 access。现代会话在读取前后核对同一登录，登录或领域不一致则取消旧视图，清栈并重核身份。持有、当前 Persona、角色或权限范围在请求期间改变，丢弃结果并按新范围最多再核一次。持续变化时不挂载受保护内容。
- 仅同一面板中不带参数的普通正向切区可复用。完整核权成功且 personal 可见、无未知项时，在容器内存保存入口显隐和范围，最长 5 秒，命中不续期。要求来源和目标均可见，展示前仍读取 shell/session，确认租户、用户、登录实例、领域、当前和持有 Persona、管理员身份、角色和权限范围一致，按响应时点核对有效期。无有效登录实例不复用。不共享给头像菜单，不落浏览器存储，不缓存业务内容、操作权或凭据。
- 关闭、失效、撤权及窗口恢复开始即弃用旧准入。快速切换等待中恢复窗口，取消旧响应再完整核权。focus、pageshow 和恢复可见的连续事件在 50 毫秒内合并，普通页面后台复核后刷新业务数据。本人权限页按 T050 立即清旧并重新读取。活动编辑层不因同权复核丢稿，失权、换人和过期响应不可回填旧内容。核权文案需等待约 200 毫秒才显示，快速完成时不闪现。
- 以上仅决定入口显隐。分区业务数据、对象、字段及操作均由各自接口按当前本人权限独立校验，禁止以快照、登录实例或入口通过代替业务授权。

### 可见性规则

- personal 覆盖 profile、permissions、preferences，取 OM 管理员或本人 User ViewAll。navigation 单独按已准入的织境 admin，不与 personal 相交。即使 personal 拒绝或未知，也独立保留已核实的 042 导航入口，禁止借此请求个人内容。设置通常进入 preferences，无个人资格且 navigation 可见则只进 navigation。
- personas = personal 且 OM 管理员。members = memberUsers 或 memberTeams。两标签分别取 personal 且 047 对应资源可查看（含其 OM 管理员规则）。properties = personal 且 Type 可查看（按 049 在 /permissions/type 核实 ViewBasic 或 ViewAll）。assets = personal。分区注册与显示权限分别判断。050 禁用占位，不注册授权能力。
- 且运算遇拒绝为 denied，否则有未知为 unknown。或运算遇可见为 visible，否则有未知为 unknown。无肯定可见的分区不挂载，隐藏空组，显式拒绝提示无权，未知显示可重试状态，不回退旧内容。401 清空身份，外层资格丧失清受限内容和历史，单分区失败只清该部分。入口响应不含编辑权、详情或成员名单。
- 045 独占 047 可见性注入，未注入为 unknown。045 在 BFF 规划 `app/settings_access.py` 的 require_personal(ctx) 和 resolve_access(ctx)。046–049 同进程复用前者，禁止回调浏览器 access 接口作授权。047 提供无 Web 依赖的用户和团队可见性判断，045 经接口注入使用，与 047 请求共用规则，避免循环引用。每个业务请求重新核对本人资格、分区及目标对象、操作和字段。unknown 不放行。导航走原 042 本人授权路径。行为与错误见 [浏览器契约](settings.yaml)。

## Web 容器与分区协议

045 在 `apps/web/src/shell/settings/index.ts` 导出下述约定，由 ShellLayout 内唯一的 SettingsHost 在原页面上承载。沿用 shell/integrations.ts 注册与撤回方式。各特性导出自己的入口适配器，仅 045 在 apps/web/src/App.tsx 注册一次并保留撤回函数，卸载注销。046–049 禁止改 App.tsx、main.tsx 或外壳。下为类型草案，非生产实现。

```ts
type Section = "profile" | "permissions" | "preferences" | "personas" |
               "navigation" | "members" | "properties" | "assets"
type Target =
  | {section:"profile" | "permissions" | "preferences" | "properties"}
  | {section:"personas", personaId?:string}
  | {section:"navigation", personaId?:string}
  | {section:"members", initialTeamId?:string, userId?:never}
  | {section:"members", userId:string, initialTeamId?:never}
  | {section:"assets", tab?:"owned" | "following"}
type AssetResume = {tab:"owned"|"following", keyword:string, type?:string}
type SectionContext = {
  target:Target, signal:AbortSignal, epoch:number,
  open:(target:Target)=>void, back:()=>void, close:()=>void,
  openMember:(userId:string)=>void,
  pushLayer:(dismiss:()=>void)=>()=>void,
  remember:(state:unknown)=>void, restored?:unknown,
  applyDomain:(domainFqn:string|null, resume:AssetResume)=>Promise<void>
}
declare function registerSettingsSection(section:Section, component:ComponentType<SectionContext>):()=>void
declare function registerProfileExtension(component:ComponentType<ProfileExtensionProps>):()=>void
type ProfileExtensionProps = {signal:AbortSignal, epoch:number, pushLayer:SectionContext["pushLayer"],
  invalidateSelf:()=>void}
```

- profile、permissions、preferences、navigation 由 045 固定注册。菜单和 050 非 Section。深链沿用原型 #profile、#permissions、#preferences、#personas、#navigation、#members、#properties、#assets，保留背景 pathname 与 search。仅处理设置所属锚点，普通应用无锚点不自动开窗。分区内目标 UUID 用类型化跳转，勿把任意 URL、草稿、个人信息放入历史。显式入口清栈。未知设置目标退到资料并核权。禁止覆盖其他功能合法锚点。
- 046 导出 personas 适配器，由 045 注册。独立 navigation 由织境管理员选目标，046 详情仅双管理员可传 personaId 预选，同用 042 PersonaNavEditor。区分本人默认、当前与系统回退。Q3 统一展示规则按 046 FR-004，在授权完整集合上判重，选择器、当前项、默认、成员引用、确认框重名并列显示名和固定名，名称相同时只列一次。与 046 对齐，042 PersonaRef 计划兼容补充可选 fixedName 和 disambiguate，保留 id、fqn 及 name 原义。固定名与显示名都要保留，禁止靠当前页猜测。046 的 /bff/v1/personas 不替代 /bff/v1/shell/personas。
- 047 导出 members 适配器，由 045 注册，按其 contracts/integration.md 挂载 MembersSection({initialTeamId})。045 从有权查看的团队传选中团队 UUID，由 047 核验完整路径，禁止提升被遮蔽节点。046 和 047 的 openMember(userId) 走同一只读 MemberDetailDialog({userId,onClose})，有 userId 的 members 目标也走该详情。仅传 UUID，核实 memberUsers 后由 047 请求 /bff/v1/members/users/{userId}，无权不展示。详情作为来源上方一层，关闭回来源，直接进入无来源则关闭容器。候选名单归 047 MemberCandidateList，名单写入归 046。
- 048 导出 assets 适配器，由 045 注册（/bff/v1/my-data），无设置侧栏。域切换交 applyDomain，复用 042 应用及重载。仅在当前标签页暂存一次性恢复意图（当前会话实例、租户与登录人绑定、预期领域、tab、keyword、type），不含结果、分页、旧选中、摘要或令牌。成功重载立即消费清除，同一登录会话且实际域一致，重新核实面板和资产权限后恢复原标签及过滤，从首页按 048 FR-009 选取。失败清意图，拒绝 Promise，保留旧域旧视图。普通菜单不触发恢复。无法安全保存恢复信息时不得冒称已恢复。身份变化、登出、重放或结果不确定均不恢复。
- 049 导出 properties 适配器（/bff/v1/custom-properties）及独立 profile 扩展值插槽，由 045 注册，位于身份与访问之后。插槽只在本人资料获准时加载，独立读取本人值，无需 Type 入口可见，不接收任意 userId，定义与值各自核权。保存后 invalidateSelf 使本人投影及版本失效，其他编辑中的草稿不覆盖。简介成功也使值快照失效。仅扩展文本按 049 Q7 修剪，简介保留原文。
- 每次 open 保存来源 target、焦点、滚动与分区 remember 的可恢复视图（标签、展开路径、搜索、类型、页游标、选择 ID），restored 由所属分区验证，不能存正文、授权、表单或凭证。back 弹一帧并重新核权取数，无法恢复时不给旧内容。close 清栈回背景。子窗 pushLayer 返回注销函数，阻止背景、分区切换和外层关闭穿透。Esc 只消费最上层（编辑或选择、移动导航、详情、前页、关闭）。取消、子遮罩与关闭丢弃未保存草稿，失败留稿，显式新链接与换人强制清理。042 首次选择沿用专门规则。
- 身份或会话更换卸载旧实例、清返回栈、所有层、恢复意图和私有缓存。epoch 为内存代次，切换视图或身份即废弃旧 signal，落地前同时核验身份和代次，禁止迟到响应回填。仅本浏览器按租户与主体隔离紧凑偏好。

## OM 条件写公共适配（045 单一维护）

文件 `services/bff/src/contexture_bff/adapters/om_client.py`。保留 request、request_write 的原签名、默认领域及 Persona 行为、错误和返回形状。新增以下内部能力，域适配器选择受支持的实体与固定路径。046、049 不另建 HTTP 客户端或修改公共文件。

| 内部调用 | 约定 |
| --- | --- |
| request_versioned(ctx, path, *, params=None, persona=True, domain_rule="auto") | 固定 GET 单体，经原 _send、_body，返回 (body, etag: EntityTag 或 None)。EntityTag 为仅在 BFF 内部构造的不可变结构，含 entity_type、entity_id、version、response_etag（同一响应的原始 ETag，缺失则为空）、if_match（按下文构造）。强标签仅作读取元数据。缺失有效版本、无法确定实体或标签语义时不能写 |
| request_write_if_match(ctx, method, path, *, etag, patch, params=None, persona=True, domain_rule="auto") | 首版仅限审核通过的 UUID 单体 PATCH，同目标的 EntityTag 必填，内部 _send 仅新增受控 if_match 参数。复用 JSON Patch 编码、委托、超时、错误处理及 write_outcome，返回 (body, WriteOutcome)。禁止外部任意 headers、原始补丁、任意 path、无条件重试与星号 |

**OM 2.1.1 专用格式** 依据 `util/EntityETag.java:56–82,91–129,149–173,199–204` 和官方 `ingestion/src/metadata/ingestion/ometa/mixins/patch_mixin.py:79–111`。GET 强 ETag 哈希依赖 fields 投影，与 PATCH 的 patchFields 可能不同，不回显为写条件。OM 明确支持并要求条件更新用弱版本验证符 `W/"<version>"`。仅由 BFF 使用最新受信单体的数值 version 生成，十进制最短往返表示须与 Java Double.toString 一致（1 → 1.0，1.25 不截成 1.2），拒绝非有限、负值、布尔、字符串和无法精确复现的格式。缺少响应强标签时也只有带有效 version 且该路径已验证 OM 弱版本条件时才可写。拒绝任意字符串、通配、逗号列表、换行、跨实体复用。仅 _send 在受控条件路径写 If-Match，其他请求不得携带。无版本绝不降级。该规则仅适用锁定版本 OM，不能外推为通用 HTTP 行为。

1. 各业务端只接收严格类型化字段与编辑基线。先核身份及目标，再按本人读取最新单体与 ETag，由本请求内的身份上下文绑定 EntityTag，不跨请求或主体传递。核实用户看到的原字段仍一致，异字段变化只修改本字段。必须把该次可验证单体的 OM 版本验证符送入同一实体的原子条件写。打开时基线仅供比较，不从浏览器接收标签。无安全比较或原子保护时禁写。GET、比较、普通 PATCH 不是并发保护。
2. OM 412 与已证实的版本冲突统一内部异常 `om.precondition_failed`，领域转 409 冲突。其他 409 保留业务语义，未知错误不得猜为成功。缺少条件能力用 503 `om.conditional_write_unavailable`，无权 403。拒绝或冲突不自动重试，保留仍有权的草稿，用户重读后再编辑。禁止记录 ETag、正文和个人数据。完成后独立读回核实。pending_approval、异步作业及未确认结果沿用 042 反馈，禁止把排队当成功。
3. 路径门禁见 [研究](../research.md)。045 User.description、049 User.extension、046 Persona 单体字段和直接关系、049 Type 自定义属性各自验证版本是否覆盖实际写对象、条件是否到存储、事务失败是否回滚、两个真实并发写是否仅一个成功。User 关联字段、版本不变写、关系副作用不得凭类名推断。046 系统默认跨记录清旧值，单目标 ETag 不保护旧默认，设置、替换、取消均须单独证明。049 定义追加 PUT 未证明条件保护，禁止据此放开，替代 PATCH 也须证明支持追加及同名并发唯一。未通过前关闭相应写操作，记录限制，不放宽权限。042 原路径不改语义。

## 公共接入与证据约定（联审修订）

- 各特性仅提交本区增量。主协调按 045 → 047 → 046 → 048 → 049 串行合入 contracts/openapi/bff.yaml、生成客户端和 services/bff/src/contexture_bff/main.py，每次以合并契约重生成并校验。开发仍按接入依赖并行。045 在自己的集成窗口提供注入点，在 047 交付时由 045 提供绑定增量供主协调装配。046 提供完整游标、判重逻辑、导航和管理需求与专项测试，只有 045 修改 042 外壳、adapters/om_shell.py 与 api/shell.py。047 提供候选和只读详情，046 成员变更后使候选和详情失效并重取。
- 045 先发布 services/bff/src/contexture_bff/audit.py 的公共 audit_operation(ctx, *, caller, token_source, basis, target, action, outcome, row_count=None) 约定。仅 completed 或 partial 的已确认非负整数行数写入 result_summary.row_count。确认零行可记 0，未知、失败、拒绝均省略。分项适配器负责传入确认行数。046–049 复用。由受信上下文和服务端操作枚举构造，每次读、写、拒绝、异常和部分失败均记录主体、租户、调用方、人或 Agent（不适用显式标记）、令牌来源类别、授权依据、目标类型及 UUID 或查询范围、字段名、结果和 trace_id。拒绝发生在业务入口前也记录，未认证主体标未知。禁止记录凭据、会话指纹、验证符、原始请求、搜索词、个人资料和策略正文。缺审计证据不得放行。
- 045 统一维护 OmClient 的目录和搜索策略。由 045 对固定 GET /permissions、/permissions/debug/me、/permissions/user、/permissions/team、/users 和 /teams 目录调用登记 auto 精确分派，不扩展至团队资产、任务或其他子路径。047 目录和纯用户、团队、标签检索不加领域，业务适配器不能自行取消资产范围。普通搜索在原条件外取交集，领域等值或带点子域。混合搜索只允许已验证为知识页面且无域的结果额外通过，保留原过滤、可见性和授权。不能证明类型或过滤完整时不得扩大范围或报空成功。047、048 提供相应真实用例，045 接入。

本轮接入边界（B1-R4-045）

- OmClient 对 dataAsset 混合检索在分页和聚合前沿用 knowledge_page_search_index 的无域知识页分支，仍需核实真实索引过滤、聚合与稳定分页。047 保持 mixed_verified=False。当前缺少 request.state.member_deadline 的受信设置方及批准的聚合时限，main.py 保持 timeout=None。调用方请求头、单次 HTTP 超时均不可替代。
- OM 请求范围内过滤 httpx 日志，抑制 HTTP 自动插桩，手动记录 openmetadata.request 的方法、状态与耗时，保持关联上下文传播。内存导出验证不覆盖实际采集器、代理和指标链路。

### 042 兼容增量与恢复

以下为正式合并时的字段约定，不改变 042 路径或 access 八键响应。GET /bff/v1/shell/session 的 ShellSession 兼容增加可选 loginInstance（64 位小写十六进制字符串）。仅 BFF 对有效 session_row 的高熵随机 session_id 做单向用途隔离摘要，输入为固定前缀 `contexture:settings:resume:v1:` 与该 ID 拼接后的 UTF-8 字节，输出 SHA-256 小写十六进制。禁止返回原 ID、库内 id_hash、访问令牌或可用于认证的值。无 Cookie 会话不签发，响应 no-store。该标记只能比较连续性，绝不授权或透传到 OM。

PUT /bff/v1/shell/domain 请求体兼容增加可选 expectedLoginInstance（同格式）。旧调用未传维持原行为，045 面板恢复流程必须使用新客户端并传入。BFF 在调用 apply_domain 前核实当前会话与期望一致，失效返回 401，不匹配返回 409 settings.session_changed，均不写。不能证明支持该校验时关闭恢复并明示限制。新登录即换标记，令牌刷新沿用同一会话标记。

仅在切域成功时保存一次性意图，重载立即取出并删除。强制网络重取 shell/session，不用 React Query 旧值。校验租户、主体、loginInstance、实际领域，重新核入口和资产权限，再核实登录实例仍一致才交给 restored。换人、冲突、遗漏通知后不一致、无标记、存储受限或网络不确定均清意图，不显示旧筛选。epoch 和跨标签通知仅用于及时清理。无证据时 SC-010 仍未通过。

### 导航写入读回

两入口使用同一 042 编辑器，仅 completed 后由 045 以本人身份对同一 personaId 重新 GET /bff/v1/shell/navigation/{personaId}，禁用缓存。要求 source=persona、无错误且读回 raw 按编辑器规范化后的可编辑顺序、显隐和目标与提交相同。禁止仅凭 PUT 回显更新外壳。回退、缺失、拒绝、失败或不一致均不报已保存，不以默认导航覆盖原配置，提示未确认并重读，禁止盲重发。仍有权才留稿，失权清理。审批、异步沿用 WriteOutcomeNotice，待生效后再读。

### 边界补充

浏览器持有 Cookie，loginInstance 可被本人观察或重算，不能证明授权、查询范围或历史关系。045 只核验会话连续性及受信授权能力，不代签 048 证明。禁止以 loginInstance、session_id、Cookie、委托或访问令牌作为范围证明密钥，禁止复用令牌。取消关注后对非自有表的只读核对由 048 独立证明安全性。无法证明时阻塞该项验收，刷新或证明丢失时仅按真实本人关系重新取数，禁止通过恢复意图扩大访问。

049 专用登记（待主协调核准的 042 规则增量）。在 OmClient 的 auto 分派内仅对受控 GET /permissions/type（本人资源权限，禁 user 参数）与 GET /metadata/types?category=field（字段类型目录，保留 limit 和 before 或 after 游标）移除 domain，禁用浏览器传入的路径、类别和覆盖参数。此项由 045 统一实施，049 只调用已登记适配，不自行传 none。单体 /permissions/type/{id} 与 /metadata/types/name/{category} 沿用 042 单体规则。保留本人委托、类型及目标权限校验，不推广为全部 metadata 或资产请求豁免。未核准、分页不完整或无权不能借用更高权限或视为已确认空目录。

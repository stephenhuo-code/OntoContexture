# 045 接入约定 · 046、047、048、049

2026-12-18 评审稿。以下为接入设计，实施时合入现有 Web、BFF 和生成客户端。045 维护下述公共文件。业务分区不各自修改外壳和 OmClient。各分支先依契约做隔离测试，045 合入后经主线引入。未注册时不挂载、不预取、不提供假内容。

## 身份与入口

浏览器只使用织境会话，WebContext 另强制 session_row，纯 Bearer 返回 401。BFF 从受信会话确定租户与人，以本人委托核实 OM 身份。禁止由浏览器选择操作者、组织、权限、Persona 头或默认领域头。下述 userId 是被查看的 OM 用户 UUID，不是登录标识。引用以 type 和 OM UUID id 比较，可附 name、displayName、fullyQualifiedName，列按 006 的父表和列定位例外。显示名不得作键。

045 独占 GET /bff/v1/settings/access（getSettingsAccess，无参数）。在打开、直达、跨区、恢复、身份或授权变化时重新核对。200 对象所有字段必填，各值均为 visible、denied、unknown 三选一。例为织境管理员无本人 ViewAll。

```json
{"personal":"denied","navigation":"visible","personas":"denied","members":"denied","memberUsers":"denied","memberTeams":"denied","properties":"denied","assets":"denied"}
```

- personal 覆盖 profile、permissions、preferences，取 OM 管理员或本人 User ViewAll。navigation 单独按已准入的织境 admin，不与 personal 相交。即使 personal 拒绝或未知，也独立保留已核实的 042 导航入口，禁止借此请求个人内容。设置通常进入 preferences，无个人资格且 navigation 可见则只进 navigation。
- personas = personal 且 OM 管理员。members = memberUsers 或 memberTeams。两标签分别取 personal 且 047 对应资源可查看（含其 OM 管理员规则）。properties = personal 且 Type 可查看（按 049 在 /permissions/type 核实 ViewBasic 或 ViewAll）。assets = personal。分区注册与显示权限分别判断。050 禁用占位，不注册授权能力。
- 且运算遇拒绝为 denied，否则有未知为 unknown。或运算遇可见为 visible，否则有未知为 unknown。无肯定可见的分区不挂载，隐藏空组，显式拒绝提示无权，未知显示可重试状态，不回退旧内容。401 清空身份，外层资格丧失清受限内容和历史，单分区失败只清该部分。入口响应不含编辑权、详情或成员名单。
- 045 在 BFF 规划 `app/settings_access.py` 的 require_personal(ctx) 和 resolve_access(ctx)。046–049 同进程复用前者，禁止回调浏览器 access 接口作授权。047 提供无 Web 依赖的用户和团队可见性判断，045 经接口注入使用，与 047 请求共用规则，避免循环引用。每个业务请求重新核对本人资格、分区及目标对象、操作和字段。unknown 不放行。导航走原 042 本人授权路径。行为与错误见 [浏览器契约](settings.yaml)。

## Web 容器与分区协议

045 在 `apps/web/src/shell/settings/index.ts` 导出下述约定，由 ShellLayout 内唯一的 SettingsHost 在原页面上承载。沿用 shell/integrations.ts 注册与撤回方式。各特性导出自己的入口适配器，应用组合处注册一次并保留撤回函数。下为类型草案，非生产实现。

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
- 046 注册 personas。独立 navigation 由织境管理员选目标，046 详情仅双管理员可传 personaId 预选，同用 042 PersonaNavEditor。区分本人默认、当前与系统回退。Q3 统一展示规则按 046 FR-004，在授权完整集合上判重，选择器、当前项、默认、成员引用、确认框重名并列显示名和固定名，名称相同时只列一次。与 046 对齐，042 PersonaRef 计划兼容补充可选 fixedName 和 disambiguate，保留 id、fqn 及 name 原义。固定名与显示名都要保留，禁止靠当前页猜测。046 的 /bff/v1/personas 不替代 /bff/v1/shell/personas。
- 047 注册 members，按其 contracts/integration.md 挂载 MembersSection({initialTeamId})。045 从有权查看的团队传选中团队 UUID，由 047 核验完整路径，禁止提升被遮蔽节点。046 和 047 的 openMember(userId) 走同一只读 MemberDetailDialog({userId,onClose})，有 userId 的 members 目标也走该详情。仅传 UUID，核实 memberUsers 后由 047 请求 /bff/v1/members/users/{userId}，无权不展示。详情作为来源上方一层，关闭回来源，直接进入无来源则关闭容器。候选名单归 047 MemberCandidateList，名单写入归 046。
- 048 注册 assets（/bff/v1/my-data），无设置侧栏。域切换交 applyDomain，复用 042 应用及重载。仅在当前标签页暂存一次性恢复意图（当前会话实例、租户与登录人绑定、预期领域、tab、keyword、type），不含结果、分页、旧选中、摘要或令牌。成功重载立即消费清除，同一登录会话且实际域一致，重新核实面板和资产权限后恢复原标签及过滤，从首页按 048 FR-009 选取。失败清意图，拒绝 Promise，保留旧域旧视图。普通菜单不触发恢复。无法安全保存恢复信息时不得冒称已恢复。身份变化、登出、重放或结果不确定均不恢复。
- 049 注册 properties（/bff/v1/custom-properties）及独立 profile 扩展值插槽，位于身份与访问之后。插槽只在本人资料获准时加载，独立读取本人值，无需 Type 入口可见，不接收任意 userId，定义与值各自核权。保存后 invalidateSelf 使本人投影及版本失效，其他编辑中的草稿不覆盖。简介成功也使值快照失效。仅扩展文本按 049 Q7 修剪，简介保留原文。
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

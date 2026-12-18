# 047 对接约定 · 045、046、048

2026-12-18 方案已联审，整改稿待复核。047 拥有目录、团队树、只读成员详情和候选查询。浏览器只走 BFF，会话提供身份，所有路由独立核对 045 外层资格及对象权限。以下均为 GET，未来并入 `contracts/openapi/bff.yaml` 并生成客户端。详细字段见 [OpenAPI](members.yaml) 和 [数据模型](../data-model.md)。

## 浏览器接口

| 路径 | operationId | 入参与返回 |
| --- | --- | --- |
| `/bff/v1/members/users` | listMemberUsers | 可选 q、limit、after。返回 `{items: MemberRow[], next?: string}`。046 候选与 047 目录用同一接口，按 items[].user 取引用 |
| `/bff/v1/members/users/{userId}` | getMemberUser | userId 是 OM 用户 UUID。返回 MemberDetail，含 user、可见简介、团队、直接及继承角色和 Persona 分区 |
| `/bff/v1/members/teams` | listMemberTeams | 可选 parentPath、limit、after。省略 parentPath 读可见顶层，否则读该路径下一层。返回 `{items: TeamNode[], next?: string}` |
| `/bff/v1/members/teams/{teamId}` | getMemberTeam | teamId 是 OM 团队 UUID。可选 path，指定时须验证整条路径。省略时仅定位一条完整可见路径，返回 TeamDetail 含 path，用于 045 进入团队 |
| `/bff/v1/members/teams/{teamId}/users` | listMemberTeamUsers | 必填 path，可选 limit、after。返回与用户目录同形的页。仅团队可见时不请求，直达拒绝 |
| `/bff/v1/members/teams/{teamId}/assets` | listMemberTeamAssets | 仅 Group，必填 path，可选 limit、after。按当前域读取只读资产页 |
| `/bff/v1/members/teams/{teamId}/assets/{assetId}` | getMemberTeamAsset | 必填 path，通过已核实的组资产引用获取只读摘要，复用 006 的读取和投影能力，额外保护个人引用。无关注写入 |

- limit 默认 20，范围 1–100。after 原样回送前页 next，缺 next 表示本次查询结束。切换搜索、身份、团队、路径或资产领域须从第一页开始。q 只匹配姓名或用户名片段，去两端空白，空串等同全部。没有任意过滤表达式、身份、领域或权限参数。
- MemberRow 为 `{user: UserRef, teams?: TeamRef[]}`。引用沿用 Ref，必需 type 与 OM UUID id，用户/团队额外要求 name，可选 displayName、fullyQualifiedName。用 type + id 比较，展示 displayName 或 name，用户名用 name。无邮件、隐藏计数或凭证。缺 teams 表示不可用，不能解读为无团队。
- path 和 parentPath 在 URL 中是从顶层到节点的 UUID 逗号串，不含组织标题。返回值为有序 UUID 数组。子资源 path 的末项必须等于 teamId。按完整路径区分树中多个位置，按团队 ID 识别同一实体。无完整路径时不提升节点。路径失效不得静默改走兄弟路径。
- 通用错误沿用 Error。401 清理身份状态，403 阻止访问，404 对象或路径不可用，409 翻页上下文失效需重新读取，422 参数无效，502/504 保留独立且仍获权的成功区域并允许重试，503 按下表处理。权限未确定时不展示旧数据。

## Web 复用边界

047 计划在 `apps/web/src/features/members/index.ts` 导出以下 React 边界。名称为设计约定，字段类型以生成契约为准。

| 导出 | 入参 | 责任 |
| --- | --- | --- |
| MemberDetailDialog | userId: string，onClose: () => void | 046、047 均传 OM 用户 UUID。组件自行读取并核权，统一渲染资料和关系，关闭后由调用者恢复焦点、选择、滚动位置 |
| MemberCandidateList | selected: readonly UserRef[]，onChange: (next: UserRef[]) => void，disabled?: boolean | 046 受控多选。只增删本次明确选择的引用，保留跨页及搜索外选择，失败不清空。047 不写名单 |
| MembersSection | initialTeamId?: string | 由 045 设置容器挂载。无指定团队时优先用户标签，只有团队权限则选团队。指定团队时先核权并展开返回的完整路径。关闭及跨页返回归 045，详情内层先消费 Esc |

- 045 提供公共容器、身份生命周期和分区可见性。047 提供服务端用户/团队分权检查，共享同一判断用于 045 入口及本表每个操作。仅供显示的能力值不能替代请求授权。切换身份卸载旧实例、取消旧请求并清理历史。045 本人资料有多个可见团队时不得凭名称推算目标 ID。
- 046 持有原直接成员集合、编辑草稿、完整性检查、冲突与保存逻辑。目录页不是完整关系集。候选读取无权或原关系不完整时不得提交覆盖。046 写后按下述协议废弃受影响用户详情，重读后分列直接与继承。Q3 的显示名冲突规则由 046 统一，047 直接、继承和组默认值使用同一规则。Q5 只裁剪树路径。
- 048 与 047 共享团队所有权、资产类型和领域过滤测试输入。047 只取指定 Group，排除列，摘要不写关注。048 的本人、关注及统计功能不转入 047。现有 042、006 公开路径不变。

## 045 接入核对

对照 `specs/045-personal-settings/contracts/integration.md` 的“身份与入口”“Web 容器与分区协议”。045 独占 `GET /bff/v1/settings/access`。在 BFF 同进程注入 047 的 `resolve_member_access(ctx)`，返回 `memberUsers`、`memberTeams` 两个独立的资源判断，值为 visible、denied、unknown。045 负责与 personal 求交并汇总 members。047 的每个操作先复用 045 `app/settings_access.py` 的 `require_personal(ctx)` 再做相同资源判断及单体复核。明确拒绝 403，无法判定 503，不调用浏览器入口回查。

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

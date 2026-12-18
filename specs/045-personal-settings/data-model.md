# 045 数据模型与状态转换

仅使用既有实体和短期投影。字段形状见 [OpenAPI](contracts/settings.yaml)，Web 类型和可见性真值表见 [接入协议](contracts/integration.md)。所有新接口使用现有浏览器会话，无任意主体参数，响应 no-store。

## 来源和关系

| 对象 | 字段、键与约束 | 生命周期 |
| --- | --- | --- |
| LoginScope | 受信 tenant_id、user_id、当前登录实例及内存 epoch。本人 OM User 由 loggedInUser 解析并校验映射。织境角色与 isAdmin 分开 | 登录变化整组失效。OM 主体无法对应时不读写个人内容 |
| SettingsAccess | 八个三态可见性字段，无编辑权。织境 admin 独立决定 navigation。personal 为其余入口前置条件 | 每次打开与返回重取，不缓存为令牌 |
| SettingsProfile | 登录姓名、头像、标识和角色来自现有外壳。core 提供 OM preferredName（displayName）、contactEmail、description、canEditDescription。affiliations 含 teams、domains 两组 Ref。personalDefault 独立报告本人默认 | 只投影本人。无首选名称显示“未设置”。非确认可展示的邮箱统一 null，显示“未提供联系邮箱”。读取失败与空值区分 |
| Membership | teams、directRoles、inheritedRoles。角色可同时来自本人和多个团队 | 源于受权的本人 teams、roles、inheritedRoles。与摘要分别失效 |
| PermissionDigest | OM 的三类去重计数、按路径累计规则数、允许和拒绝操作集合。grants 每条保留来源类别 source、teamPath（子到父）、可空角色和策略引用与规则数，每条策略路径独立给出 allowedOperations、deniedOperations | 同一策略可多次出现。直接授予的团队路径为空，团队直接策略的角色为空。其他可读来源按实际类别展示。无条件表达式或原始调试载荷 |
| Persona 投影 | 直接与团队持有按 UUID 并集 H，详情默认 D，系统默认 S，042 会话选择 C 和稍后状态 | 由 042 读取，按完整授权集合判重。未获取系统值区别于已确认无系统值 |
| BrowseFrame | Target、分区恢复状态、焦点和滚动。实体以类型及 OM UUID 定位，列沿用 006 | 仅存当前宿主内存。编辑层独立销毁，不入历史 |
| Compact | localStorage 按版本、租户、登录人分段编码键，仅保存布尔值 | 读失败或非法值按常规初态，写失败仅本页生效并提示。无跨端同步 |

## 授权与载入

1. 空闲 → 核权中 → 可见且已注册才挂载。未配置、未知、拒绝分别提示配置、重试、无权。背景仍挂载并禁止交互。宿主用 replaceState 同步设置锚点，保留已有 history.state 和背景位置。外部 hashchange/popstate 重新解析并清栈，无设置目标则退出。内部返回恢复一层，先核权再交还分区，焦点失效时回可用入口。
2. GET profile 的 core、affiliations、personalDefault 三块及 GET permissions 的 membership、digest 两块分别独立取数。ready 的空数组为已知空，非 ready 仅 status。部分失败只显示独立可用块，当前页面各块均不可用时给出整页原因。摘要刷新开始即清旧摘要，禁止保留上次成功数据。关联的 042 与 049 失败各自展示。外层撤权先清全体个人内容与历史，再独立核实导航。
3. 每次读取绑定 LoginScope、目标、模块请求序号。身份变化、关闭、显式直达、撤权即取消并提升代次，重试覆盖旧序号，响应落地再次检查。编辑层另有实例标识，消失后禁止迟到通知或草稿回填。已发出的写无法靠关闭撤销，重新打开必须再读。

## 简介状态机

- core.ready 且已知可编辑才允许从只读进入编辑。原文 originalDescription 保留 null 与空串差别，输入 description 为纯文本。仅显示和判定未改时将已确认空值视作空串。不裁剪、不截断、无原型长度上限。换行转义显示，不执行 HTML。无变化、提交中及冲突态禁保存。
- 提交只收上述两字段，拒绝额外键、任意目标及非法类型。BFF 重新验证本人身份与操作权，读取本人同一 UUID 最新实体，原文精确不一致即拒绝。仅构造 /description 的 JSON Patch，缺字段且确认原为空用 add，存在用 replace，清空用已验证的空值表示。缺失无法判明则禁写。通过 [条件写门禁](research.md) 后才可附带由该次读取生成的 `W/"<version>"`。
- 200 仅限 completed 且独立重读相同（清空允许已确认的 null 或空串），随后使本人资料与 049 快照失效。202 交 WriteOutcomeNotice，显示未生效或处理中，禁止重复提交。传输结果不明、净化后不一致或读回失败用 502 settings.write_unconfirmed，留稿、提示未确认并重读，不盲重发。
- 409 settings.bio_conflict 保留输入与冲突提示，主动重读前说明将丢弃草稿，确认且读到新基线才允许再编辑。普通可确定失败保留输入可重试。明确仅写权丧失时保留仍可读的输入并禁提交。取消或外层失权清稿。401 清会话，403 authz.denied 重核区分失权范围，422 settings.invalid_input 拒绝无效提交，503 om.conditional_write_unavailable 禁写。统一错误仅含安全信息和 trace_id。

## 042 联动

- 有效本人默认须 D 在 H 且与已核实的 S 不同。新登录优先有效默认，否则 H 为空显示未设置，唯一则采用，多项首次选择或稍后。稍后只在本会话仍满足条件时保留。自动采用不写。资格丧失清 C 并重算。初始化或切换无法核实时不提交。
- 主动选择前重核 H，按 042 更新 C，留在原页面，等待导航。写失败不撤有效 C。仅详情重读等于目标、仍持有且不同于当前 S 时提示已保存。等于 S 只提示已切换。系统值变化或重登重新判断。导航不改变权限。
- 领域应用前比较当前 FQN，全部领域传 null。仅资产面板按协议保留当前标签意图。使用标签页 sessionStorage 保存一次性意图，按接入协议用 BFF 派生的 loginInstance 和租户、主体绑定，应用前校验 expectedLoginInstance，重载须从网络重核登录实例，跨标签页登录或注销通知立即作废。仅已确认切换成功且预期重载时消费，先删除再核权。若缺乏可靠登录实例连续性证据或存储失败，禁止恢复并提示限制，不能只比较用户名。不得存储 cookie 或 token。失败保留原视图。成功后分页重置，旧选择和摘要作废。
- 宽度 ≤850px 两栏初始仅图标。宽屏有二级时仅二级展开，无二级时按紧凑值初始化主栏。手动操作和模块显式导航按 042 互斥，不改偏好。刷新、模块初始化和跨断点时重新求值。

## 本人默认与操作来源的投影约束

- SettingsProfile.personalDefault 必填。以同一次本人委托核实 H、D、S，沿用 046 的完整可见集合判重。可核实且有效时返回 ready 和 persona（type=persona、OM UUID id、展示 name、固定 fixedName、disambiguate）。确认无有效值为 ready 和 persona=null，显示“未设置”。读取被拒、失败、未配置分别只给 denied、failed、unconfigured。无法核实资格、系统值或重名事实时禁止猜测或沿用旧值。042 持有集合读取失败单独显示失败，不当作零持有。切换后无论写成功与否均失效重取，刷新、重登、授权和系统值变化亦然。C 和 savedAsDefault 不能推导 D。
- PermissionDigest.grants 按实际授予路径逐条保留。每条 PolicySummary 对本策略各规则按 OM 的 effect 分类，操作名在各自数组内去重，允许与拒绝可重叠，不跨路径合并。例为直接角色策略允许某操作、团队策略拒绝同一操作，两条来源和顶部两组同时可见。顶部按 OM summary 原值，规则数仍沿路径累计。已知无操作返回空数组，缺规则、效果不明或无法追溯摘要操作时整个 digest 失败并清旧值，保留独立可读的 membership。禁止根据规则条件外推最终授权。

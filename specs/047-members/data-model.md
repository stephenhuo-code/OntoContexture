# 047 读取模型与状态

所有对象都是一次委托读取的展示投影。OM 的用户、团队、角色、Persona、资产及关系是事实来源。身份、当前 Persona 和浏览领域沿用已验证会话。无表、迁移、后台索引、镜像目录或新持久状态。字段定义以 [members.yaml](contracts/members.yaml) 为准。

## 引用与投影

| 对象 | 字段与来源 | 校验和约束 |
| --- | --- | --- |
| UserRef / TeamRef / RoleRef | 既有 Ref 的 id、type、name、displayName?、fullyQualifiedName? | UUID 与 type 联合识别，name 必需，非空显示名优先。基础记录缺失、已删除、机器人或不可见者不得成为用户候选。Ref 不含邮箱、外部标识、关系数或详情链接 |
| MemberRow | user、teams? | 姓名与用户名可见。teams 只含可见引用，未获准或不可核实时省略，不能把不可核实当成没有团队 |
| MemberDetail | user、description?、teams、roles、personas | 简介按纯文本安全展示，头像用姓名标识，禁止把 OM 原始 profile 透传。各关系块独立区分可读、禁止、失败，读取失败不能抹去其他成功块 |
| RoleSet | direct、inherited | 来源分别为 roles、inheritedRoles，只按各自列表的 ID 去重。不计算策略继承 |
| PersonaLabel | id、type=persona、name、displayName?、disambiguate | 固定名 name 与可选显示名独立。按 046 Q3 核对完整获准集合，重名时并列展示，两个名称相同只列一次。缺少授权判重依据时关系块 unavailable，不泄露不可见名称 |
| PersonaSet | direct、inherited，每个继承项由 persona 与 sources 组成 | OM personas 与 inheritedPersonas 分列，同一 ID 可同时出现。sources 仅列已核实属于该用户且 defaultPersona.id 匹配的可见 Group。没有可核实来源则不显示来源名，不以用户默认或系统默认补全 |
| TeamNode | team、teamType、path、hasVisibleChildren | 组织根只作标题。节点身份为有序可见 UUID 路径，父路径加当前 ID，末项等于 team.id。每级按实际授权关系确认，路径不得重复 ID。只有确有可见子项才出现展开控件 |
| TeamDetail | node、defaultRoles、defaultPersona? | 默认角色取 defaultRoles。仅 Group 有默认 Persona 块，已确认未设用 ready + null。其他节点不渲染该块或资产区。成员独立请求，不携带 users、userCount、childrenCount |
| TeamAsset / TeamAssetSummary | id、entityType、fqn、name、displayName? 以及获准的 domains、teams、users | 006 范围去掉 tableColumn，按资产 UUID 去重，FQN 只供显示和核对。按 owners 中同一条 team 引用判断本组归属。领域与团队、个人负责人分别投影。仅团队可见者不提供任何用户引用、人数或占位 |
| Page | items、next? | 不返回隐含不可见行的 total、未裁剪的 OM paging 或原始排序值。资产页另有明确的不可核实分支。非成功状态无 items、数量或 next |

## 状态与失败边界

- 关系块用 `state=ready` 且含 value 表示已核实，空数组表示确认无可见关系。denied 和 unavailable 无 value，前者不显示受保护内容，后者显示读取失败并可重试。成员或组本身不可访问时整次拒绝，不构造空详情。仅 Team 权时不发成员请求，不显示错位的“无成员”。受限时不得靠汇总、提示条数或头像泄露用户信息。
- 目录进入按 045 外层、资源和对象三层复核。身份变化、授权撤回、失效或未知时先清对应数据再处理返回。切标签清 q、选中和页。搜索或节点切换递增请求序号，取消旧请求，响应仅在同一 epoch、目标及选择版本下可用。Esc 先弹出内层，再恢复原筛选、路径与焦点。切域不重定义目录范围，资产按已生效的新域重置列表和选择。
- 路径的显示和展开只认完整可见边。同一实体可在不同路径展开。仅当前路径上存在重复节点才判循环。多父汇总复用同一组，用户去重键为 user.id。指定路径中段被裁剪时清理旧详情，不切换到其他路径；未指定路径且按 ID 定位不到完整路径时返回不可用，不泄露父节点。
- 资产完整可见集合为空且执行证据齐全，才可 ready + []。明确检索故障使用错误响应，无法证实是否完整用 `state=unverified`，提示“暂时无法核实团队资产”。后页读取失败保留已核实且仍有权的同范围行，提示未完成，不追加伪空页。重试前重新核权。摘要失败只影响当前摘要。

## 无状态续页

1. 冻结本次请求的会话作用域，按固定的 OM 排序和 ID 决胜顺序读取。用户和子团队按 OM after 继续，即使中间空页也必须前进。部门按同一排序遍历获准子组，各组用户按游标顺序读取，跨组按首次合格出现去重。资产按 OM search_after 向前，校验排序值齐全、单调和无重复游标；不能用 hit 数代替精确总量。
2. 设计起点为可复算的前缀游标。next 为不透明字符串，版本、已交付的可见行数及其有序标识前缀与上下文的 SHA-256 摘要编码。上下文覆盖租户、调用身份、资格范围、操作、规范化 q、limit、路径、目标及资产有效领域。仅包含可见行的摘要，不带查询原文、隐藏总数或上游游标。它只检测变化，不签发权限。即使篡改也必须按当前身份从头授权重算并比对，没有任意 URL、SQL 或 OM 条件可透传。
3. 每次读取重新遍历到已交付前缀并验证，之后取至 limit+1 或真实结束。仅多一条可见行才发 next。游标格式/长度错误 422，前缀、范围不一致 409，丧失权限优先 403/404。对重复游标、丢失分页依据和预算超限停止，明确失败，不标记结束。请求内做引用与可见边去重，限制并行和总时间。禁止跨请求保存人员及关系。对深页有重复工作，量测调用数和延迟是放行条件。若成本不合格先调整方案复审，不能用截断伪装完成。

# 046 Phase 0 · 设计依据

2026-12-18。本地静态核对，未运行服务。沿用[对照表](om-parity.md)的 J、U、S、W、B 路径前缀，OM 锁定 `69b4f421`，织境生产基线 `219153a`。以下结论区分源码支持和真实集成待证事项。

## D1 授权边界和架构决定

**决定** 业务范围按[联合确认](../phase2-prototypes/batch-1/review.md)和规格入口矩阵。新路由仅接受浏览器 session，拒绝纯 Bearer。045 提供入口资格与本人 OM 身份，046 每次管理读写复核 OM 管理员及实际目标授权。独立 042 编辑器保持织境管理员授权，不依赖本人 ViewAll。普通成员仍能选择本人持有的 Persona。参考 B `api/deps.py:99–115`、`api/shell.py:92,242–313`、J `resources/teams/PersonaResource.java:782–883`、`security/policyevaluator/SubjectContext.java:133–135`。

**理由** [ADR-0003 §5](../../docs/adr/0003-前端架构与管理端策略.md) 第 115–141 行规定阶段一不建设管理端，已有 042 导航不能直接授权全局默认及直接分配。Persona 不改变登录角色，但会影响上下文选择。没有查到已生效的明确例外。ADR-0012 的复用与 ADR-0013 的委托要求不构成此例外。

**排除与门禁** 排除借用 044 建档身份、直接开放管理界面或将产品确认当作 ADR 修订。架构负责人需记录创建、编辑、分配和全局默认是否属于允许的业务配置。超出范围先走 ADR 修订。结论缺失时不放行受影响的配置写入，不缩减验收口径。

## D2 共享完整列表和搜索

**决定** 046 管理与 042 选择共享 BFF 内部只读游标遍历，权限及结果投影独立。OM 首次 GET /v1/personas 传 limit=100，后续原样传 paging.after，直至没有下一游标。管理计数显式 fields=users，独立选择不请求成员。浏览器只拿各自允许的投影。

**理由** J `resources/teams/PersonaResource.java:104–198`，`resources/EntityResource.java:292–301,759–803`，`jdbi3/EntityRepository.java:3006–3044` 表明标准列表按 before/after，total 可来自缓存；q 加 offset 属于搜索路径，未保证描述搜索。B `adapters/om_shell.py:421–438` 发 offset，`services/bff/tests/om_fake.py:391–395` 恰好接受 offset，`services/bff/tests/unit/test_shell_personas.py` 即使跨页也未复现底座忽略 offset 的情况。

**排除与验证** 先让契约夹具只认游标，忽略 offset，证明原实现首批重复。不可用 total 或短页提前停止，不允许把重复页去重后冒充完整成功。完整集合上按固定名、显示名和描述去首尾空白、英文字母不分大小写包含匹配。先计算可见集合重名，再过滤。046 在 BFF 缩小响应，042 保留原完整数组。避免只有首屏匹配、每项再取一次用户或永久缓存。按 042 调用规则不加资产领域；J `resources/EntityResource.java:796–799` 仍调用领域逻辑，须跨已保存领域对照同身份完整 ID，不能绕过 OM。

## D3 默认值与并发边界

**决定** 复用 042 直接与继承并集，保持 Q3 名称消歧、Q4 最新值重确认。本人默认与系统值相等时统一按未设置，选择成功仅提示已切换。系统值变化后重读本人单条记录，不能由列表推断。见 B `adapters/om_shell.py:34–84,189–223,264–302`、J `jdbi3/UserRepository.java:838–878,2238–2266`。

**单项写入** 由 045 统一负责 OmClient 条件模式。J `resources/filters/ETagResponseFilter.java:60–95` 输出强 ETag。J `util/EntityETag.java:46–84,111–173` 指出 GET 与 PATCH 投影可不同，直接回送强标签可能误拒，采用 045 request_versioned 返回的 EntityTag，经 request_write_if_match 仅发送本人同一单体数值版本生成的 `W/"<version>"`，见 OM `ingestion/src/metadata/ingestion/ometa/mixins/patch_mixin.py:79–111`。禁止猜版本、透传头、星号与无条件回退。J `resources/filters/ETagRequestFilter.java:28–46` → `resources/EntityResource.java:1341–1379` → `jdbi3/EntityRepository.java:5164–5203,5553–5568,11463–11482,13251–13257` 将 If-Match 引入预检和乐观写入。默认 storeEntityWithVersion 重载（948–958 行）仅依赖版本，不能假定 updatedAt 一定参与。会话合并（11591–11602 行）、仅关系变化及通过用户侧改分配均需验证。现 B `adapters/om_client.py:256–269,310–334` 不返回完整条件元数据。不得在 046 新造传头通道或用任意浏览器值作为校验器。

**直接成员** J `jdbi3/PersonaRepository.java:219–249,484–537` 对 APPLIED_TO 做差异更新。只接受增删意图，以打开编辑时的完整集合及原版本为基线，优先在同一受保护操作内校验集合与版本。验证并发失败不残留部分关系、旧列表不覆盖、同版本合并与跨用户接口改变也可检出。不能证明则禁写，不以只读比对、JSON Patch test 或客户端去重单独保证原子性。候选及详情走 047，不能用候选页当全部直接名单。

**系统默认高风险缺口** J `jdbi3/EntityRepository.java:5312–5326,5431–5458,3575–3578` 在写入前 prepare。J `jdbi3/PersonaRepository.java:131–139,282–295` 在 default=true 时清其他项，`jdbi3/AccessControlDAOs.java:174–208` 是排除目标 ID 的批量更新，没有比较预期旧默认或同步更新旧项版本。A→B 与 A→C 作用在不同目标。单项版本、旧默认 ID、先读后写、进程锁、读回补偿均不能保证跨项原子性。即使编辑当前默认的说明或成员，也须验证 prepare 不会误清并发新默认。未找到能保证全局前置条件的公开操作，**默认变更当前不放行**。只有证实公开能力对全部写入者有效、拒绝无副作用并通过跨对象竞争验证才可启用。否则向负责人报告并阻断完整验收，不增加底座接口、库锁或服务。

## D4 导航与显示名

**决定** W `PersonaNavEditor.tsx:44–83,225–270,346–415` 复用同一个编辑器，详情显式预选 ID，不存在时禁止回落首项。B `adapters/om_shell.py:232–255,359–403` 现用本地合并结果表示完成，改为仅在 completed 后以本人检查实际文档，失败时不以默认侧栏当成功。保留未知项与相对位置、更多分组及原公开路径。非管理员读取当前导航仍只取公开投影。

**理由与替代** 042 PersonaRef.name 是展示名，不能当固定名或唯一键。S `entity/teams/persona.json:13–28` 与 B `adapters/om_shell.py:21–27` 分清两种名称。共享格式规则优于各处拼接或将全部目录泄露给个人页。拒绝仅对搜索结果当前页判断重复。原型仅供设计验收，不能复用代码。

## D5 写结果与隐私

**决定** 沿用 [042 调用规则](../042-ai-shell/contracts/om-client-rules.md) 和 `contracts/openapi/bff.yaml:2048–2064`。区分完成且读回一致、审批中、异步、明确拒绝和结果未知。OM 的 202 及 pendingChangeCount 按 B `adapters/om_client.py:178–191` 识别，审批实际应用时也必须满足条件保护。

**理由与替代** 不自动重放创建、变更或审批，不以提交受理代替生效。复用 045 公共审计记录读写和拒绝，仅存受信主体、调用方、令牌来源类别、授权依据、目标范围、动作、结果、trace_id 与必要变更摘要，禁止用户资料正文、令牌、原始补丁或整份成员名单。通过同一 trace_id 对照 BFF 和 OM 审计。

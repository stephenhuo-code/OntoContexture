# 047 方案调研

2026-12-18。仅静态核对 047 基线 `219153a`、[规格](spec.md)、[源码对照](om-parity.md)、联合版 `741ff97` 及 OM 2.1.1 `69b4f421`。下文 B 为 `services/bff/src/contexture_bff`，J 为 OM 的 `openmetadata-service/src/main/java/org/openmetadata/service`，E 为 OM 的 `openmetadata-spec/src/main/resources/elasticsearch`。G1–G6 是[实施计划](plan.md)的验证门禁。未访问部署。以下选择均为设计，接口能否满足所有反例须由实测证明。

## D1 资格、调用身份及数据最小化

**决定**。沿用 BFF 已验证的 Web 身份及 OM 本人委托，先复用 045 的个人空间资格，再分别判定 User、Team 的明确 ViewBasic 或 ViewAll，OM 管理员按 OM 身份识别。入口能力与实体读取分开。每次请求都验证，禁止浏览器声明身份或传入任意领域。缺失权限或条件未满足时不放行。资源权限查询失败要区分失败和拒绝。045 外层资格、作用域和审计约定优先共用。

**依据**。B/api/deps.py:29–63,88–114、B/adapters/om_client.py:271–338 已有会话、刷新、令牌交换、Persona 和作用域处理。保留 044 既有刷新副作用，不主动触发建档。J/resources/permissions/PermissionsResource.java:96–153,189–223 支持 GET /v1/permissions/{resource} 和 /{resource}/{id}，不传 user。/view 只列字段到操作的映射。J/security/policyevaluator/PolicyEvaluator.java:161–203 还涉及实体条件。OM UI 的 `utils/permissionPolicy.ts:58` 和 `utils/PermissionsUtils.ts:80–107` 采用严格判定。实体权限也要结合公开详情读取结果。上游 401/403 在现有 OM 客户端映射为拒绝，不能误清本地会话。

**排除**。不从织境 admin 推断 OM 管理员，不复用 044 服务身份，不将前端隐藏视为鉴权。B/adapters/om_sources.py:718–737 的治理选项会读取无关资源且只保留 Group，不能用于全目录。042 独立导航授权不扩大成员权限。G1、G2。

## D2 用户和候选

**决定**。空查询和有词查询统一基于委托 GET /v1/users 的非删除、isBot=false 游标流。只取 name、displayName、id 及获准的 teams 投影所需字段。先裁剪，再对完整可见记录流按去首尾空白、Unicode casefold 后的两个字段分别做字面子串匹配，填至 limit + 1 个不同合格用户或到达尾部。前端输入法组合结束才检索。搜索中特殊符号按字面处理，空查询恢复首屏。默认不按 isAdmin 或 044 来源过滤。不依赖用户索引字段覆盖和全文分词。对候选和目录使用同一结果，046 自行维护直接成员集合。

**依据**。J/resources/teams/UserResource.java:348–423 的列表有游标但无姓名片段参数。J/resources/EntityResource.java:166–169,676–731 对授权后结果补读有限，可能 items 为空而仍有 after，total 也不代表可见人数。仅 after 消失才到尾。E/indexMapping.json:362–375 显示用户、团队不属于 all。J/util/EntityUtil.java:1365–1384 和 security/ActiveDomainContext.java:20–40 表明服务端保存领域不能靠省略查询参数解除。目录及权限列表需在 042 规则表登记定点不附加浏览域的例外，前后域对照实测。

**排除**。单页过滤会漏人，直接用通配符搜索会引入索引延迟、范围和语义差异。全流匹配在稀疏词上代价较高，先以真实夹具量测，超过请求预算返回明确失败，不许静默截断。G2、G3。

## D3 完整路径和成员汇总

**决定**。根标题不算可选节点。首层 `GET /v1/teams?parentTeam=Organization`，其后按已核验父团队 name 逐层游标取直接子团队。验证 path 必须从首层开始，每一段均为当前可见边，禁止仅凭末尾 UUID 打开。045 只传 teamId 时按同一可见边规则从首层查找第一条完整路径；不存在则不可用。仅对可见直接孩子显示展开能力，不读未裁剪计数。子树按路径保留节点，按 ID 记忆请求内已读邻接页。检测环、无进展游标或读取失败即停止受影响区域，不升格孤儿。汇总从可见下级 Group 各自读取 `/v1/users?team=<真实名称>&isBot=false`，复核成员与组关系，按 user.id 去重。同一 Group 的多路径只汇总一次。

**依据**。J/jdbi3/AccessControlDAOs.java:308–342 对顶层和直接父级分开处理。J/resources/teams/TeamResource.java:296–321,1223–1229 递归裁剪树及指定引用。J/jdbi3/TeamRepository.java:962–1036,1239–1267 支持多父，整树接口只读一次并有节点预算，父节点遗漏可能导致错误根。:474–509,1072–1104 的子树人数和直查部门成员不能证明全部路径及用户均对调用者可见。父引用为空也不能证明根身份。

**排除**。不用固定高 limit 的 hierarchy 充当完整树，不拆分 044 同步命名构树，不以 userCount、占位、原始页数展示隐藏用户。仅有团队权时不请求用户关系，摘要中的个人引用同样省略。G2、G3。

## D4 详情、角色和 Persona

**决定**。按 OM UUID 读非删除基础详情，分开读取 teams、roles、personas。User roles 带出 inheritedRoles，personas 带出 inheritedPersonas；Team defaultRoles 和 Group defaultPersona 另取。直接、继承分别按 ID 去重，继承来源仅连接已授权团队 defaultPersona.id 与 OM 返回的继承项。未拿到证据时不制造来源。每个引用仅在对应关系和目标可见时投影，优先按本人已授权的目标结果批次复用。关联 046 Q3 使用同一显示规则，固定名取 OM name。缺少足够的可见名称信息时提示该分区无法核实，禁止偷用管理员 Persona 列表。

**依据**。J/resources/teams/UserResource.java:248–252,2695–2699 与 TeamResource.java:136–141,1223–1229 的默认引用过滤没有覆盖所有关系。J/security/ViewOperations.java:23–36 未映射字段通常要求 ViewAll。J/jdbi3/UserRepository.java:548–580,838–878 及 PersonaRepository.java:219–246 分别定义字段保留、系统回退和直接关系。详见[对照表](om-parity.md)。

**排除**。不以 042 holdings、默认 Persona、团队角色或界面选择推算成员授权。不直接透传 user/profile/email 或含个人信息的上游错误。G1、G2。

## D5 资产归属、领域与摘要

**决定**。047 组列表使用本人 `GET /v1/search/query`，限定 006 dataAsset 类型白名单、有效记录、owners.id 为该组，排除 tableColumn。命中还须复核所有者 type=team 且 id 匹配同一引用，复核当前领域、删除及类型，缺少证据不得当作有效命中。以资产 ID 去重。与 048 共用条件语义和夹具，不并入本人资产或关注。读取摘要由 BFF 对当前结果中的 assetId 定位类型与 FQN，再用 006 AssetReader.summary，校验回读 ID、当前组所有权和可见性，防止同名替换。摘要本身按 042 单实体豁免。仅交付名称、标识、类型及可见领域、团队和个人负责人。禁止透传治理对象和导航写操作。

**依据**。B/adapters/om_search.py:26–52,309–333,423–448,615–665，B/adapters/om_assets.py:16–52,133–184。E/indexMapping.json:652–657 说明 page 在 dataAsset 下。B/adapters/om_client.py:65–76,91–166 中 dataAsset 别名不会触发页面专属分支，混入 knowledge_page_search_index 的无域分支本身也未限定类型。设计在 BFF 统一的领域逻辑增加 047/048 显式混合搜索策略，保留原过滤和 must_not，将域条件收为一个必须满足的析取，至少匹配一项：精确 D、前缀 D 加点、或 entityType=page 且领域不存在。仅纯标签/用户/团队组合豁免，047 混合搜索不能豁免。仅注入一次，保留现有 auto 行为，不能手拼后再次被通用过滤收窄。由 045 先交付 042 公共客户端规则表、实现与正反测试，047/048 提供用例。

**排除**。拒绝按名称或 ownerDisplayName 过滤，不读截断的 owns。不能只调用 /teams/{id}/assets，因为 UUID 子路径豁免领域，且 J/jdbi3/TeamRepository.java:669–692 搜索降级返回零。不能直接把 006 浏览器摘要发给仅团队可见者。G4。

## D6 分页、空结果可信度及降级

**决定**。目录使用 OM after，资产按固定排序和重复的 search_after 参数继续，from=0、track_total_hits=true。外部游标不透传 OM 排序值，见[模型](data-model.md)。只有实际执行检索、范围和结果结构可核实、timed_out=false、无失败分片、有效分片总数大于零且成功数覆盖全部、精确总量与遍历相符且可见集合为空，才报告确实空。可以是精确零命中，也可以是完整遍历后每个候选都有合法排除证据，按读取模型逐项核对。明确超时、分片失败、索引缺失对应失败；状态缺失、合成零分片、返回结构矛盾或结果不完整则不可核实。均不产生空状态和精确零值。非空命中仍需检查权限及范围，不信任被忽略的过滤条件。

**依据**。J/resources/search/SearchResource.java:176–203,254–279；J/search/opensearch/OpenSearchSearchManager.java:1843–1889,1915–1917,2484 和 J/search/SearchRankingHelper.java:803–810 提供续页及排序依据。J/search/SearchRepository.java:239–244,4807–4828 有禁列索引时合成零分片响应，不能据此断言每次零命中都降级。J/search/SearchShardFailures.java:50–69 和 J/search/SearchEntityTypeCounts.java:352–366 说明仍有命中的部分失败也要检查。B/adapters/om_search.py:615–665 的缺失 total 回退零不能直接作为 FR-018 依据。

**排除**。不把 048 Q6 浏览上限自行移植到 047。006 普通窗口为 10,000，047 需证明 search_after 能稳定续取并跨页去重。若有缺失 sort、重复游标、索引变化或无法证实权限范围，返回失效或不可核实，报告 FR-005 能力差异，阻止该场景放行。无跨请求快照保证。G3、G4。

## 联审核对

- B/adapters/om_client.py:38,66,137–166 和 specs/042-ai-shell/contracts/om-client-rules.md:23–33 仅有现行 auto/none 及有限例外。普通 /users、/teams 列表落入注入域的默认分支。045 必须登记并验证目录、成员关系及相关权限读取的定点策略，保留本人委托与 OM 服务端限制。若仍受保存领域影响而无法满足 FR-015，阻断相关验收。
- B/adapters/om_client.py:224–229 的 30 秒是 HTTP 客户端单次调用配置。B/adapters/om_sources.py:584–586 的单调时钟只示范其他操作的等待方式。两处均不能证明成员聚合已有端到端预算。采用模型规定的受信剩余时间，禁止把每页重试当成重置期限的理由。
- contracts/schemas/error.json:6–15 已提供 code、message、trace_id。公共 502 上游错误沿用 B/adapters/om_client.py:6，047 仅细分本区 503。错误文案不可用于判断权限和配置。

## 分区联验输入（真实验证均待预约）

G1 由 045 提供会话、公共规则和装配，046 提供完整判重及改成员通知。G2 比较四种授权及撤权的公共读与拒绝审计。G3 覆盖双父路径、稀疏搜索、深页重放和取消。G4 与 048 以同一 Group UUID、同一身份比对 D、D.child、D2 和无域样本，覆盖 006 各类、列、仅无域 page 例外、重复 ID、分片失败及 10,001 条窗口。047 排除列且必须续取，048 单独核完整统计。G5 保留离线红绿、覆盖率和真实验证证据，G6 全部验证完成后编写手验文档再独立评审及手验。

## D7 2026-12-21 用户五图与只读授权增量

- OM 锁定源码 openmetadata-spec/src/main/resources/json/schema/entity/teams/user.json 定义 email、isAdmin、roles、defaultPersona、domains。J/jdbi3/UserRepository.java 的 fetchAndSetDefaultPersona 和 updateDefaultPersona 涉及系统默认值，不能据此认定个人直接持有。B/app/member_user_fields.py 仅展示已验证、非技术联系邮箱及能与当前可见分配匹配的默认 Persona，缺少证据时按状态呈现。
- 同目录 team.json 的 profile、email、owners、domains 与 schema/type/profile.json 的 subscription 支持组织和团队投影。B/app/member_enrichment.py 只返回已核实的渠道名称，禁止传回端点和配置。childrenCount 和 userCount 不能证明当前身份下的可见数量。计数依赖完整可见范围和读取预算，组资产沿用 FR-015 和 FR-018。
- 图中管理操作没有获得授权。管理员分类使用 OM isAdmin 过滤目标成员，查看者仍走个人空间及用户查看权。正式契约见仓库 contracts/openapi/bff.yaml，分区契约 `contracts/members.yaml` 已在 `dbb8d4f` 同步全部 8 个只读操作。

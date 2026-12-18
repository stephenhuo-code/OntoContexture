# 048 对接约定

[OpenAPI 3.1 草案](my-data.yaml) 仅供设计评审。实施时先合并 paths 和 MyData* 至 `contracts/openapi/bff.yaml`，公共引用改为文件内引用，沿用 session、Error、WriteOutcome、EntityType、AssetRef、Ref。生成 `packages/ts-api`，禁止手写平行浏览器类型。保持 042、006 路径和返回兼容。

## 045 外壳

- 依同批 045 的 `apps/web/src/shell/settings/index.ts`，048 只导出 assets 适配器和 MyDataPanel，唯一由 045 在 App.tsx 注册和注销。由唯一 SettingsHost 接管 #assets，保留背景路径与查询，无设置侧栏。默认 owned。显式入口清栈。用 SectionContext 的 remember/back/close、pushLayer 管理焦点、选择、滚动和逐层返回。未注册或 getSettingsAccess 的 assets 非 visible 不预取。signal 取消请求，epoch 隔离晚到响应。
- 切域调用 `applyDomain(domainFqn 或 null, {tab, keyword, type})`，由 045 经 042 保存与重载。一次性意图仅限当前标签页、会话实例、租户、主体、预期域和这三项筛选。重载即消费删除，实际域和身份一致且重新核权后才用 restored。失败清意图并保留旧状态。禁止保存摘要、令牌、旧页和选择。普通菜单切域不恢复。
- 每个操作重新要求有效 Web 会话、现有角色准入和 045 的 `app/settings_access.py require_personal(ctx)`（OM 管理员或本人 ViewAll）。禁止仅 Bearer、前端传身份和服务端回调 access。委托同一身份，通过 042 OmClient 和 shell_scope 取实际 Persona、领域。共用客户端变化由 045 统筹。

## 047 与 006

共享同一组 typed owner 和领域判据及夹具。047 在 `/bff/v1/members/teams/{teamId}/assets` 按可见路径和指定 Group 查非列资产，只读。048 按本人实际成员身份，不把树可见性当成员证据。共同复用 006 搜索转义、类型、按名摘要和权限投影。跨区实体以类型和 OM UUID 核对，列例外见 [模型](../data-model.md)。两区不互调浏览器路由。

## Web → BFF

以下均以 `/bff/v1/my-data` 为前缀。同源 Cookie，执行既有来源和防跨站校验，响应 private, no-store。拒绝未声明参数、额外身份、任意过滤表达式及无正文操作携带的正文。POST 读操作无副作用。

|操作|契约补充|
|---|---|
|POST /search|例如 `{"tab":"owned","page":1,"type":"table"}`。省略 type 为全部。先 trim 再校验。续页按下文前缀校验，第 400 页 more 必为 false。仅 overflow=true 提示“仅可浏览前 10,000 条结果，请缩小检索范围。” issues 标明类型缺能力、暂不可核验或同步中，不能从不完整空页推断无记录|
|GET /stats|无筛选参数。例 `{"total":null,"table":5,"database":0}` 仅首项不可核实。已确认空集才报 0|
|POST /summary|携带原 search 与 asset。重新确认范围和引用，再取最小字段。列 id 必须等于 fqn，核对父 UUID。不可核字段列入 unavailable，不用默认值伪装。仅获准的表且已知本人关系可返回 canChangeFollow=true|
|GET /tables/{tableId}/follow|只读复核本人关系及按 ID 查索引。关系未知时 following=null、indexStatus=unknown，按下文核对边界拒绝越域、不可见和范围外对象|
|PUT、DELETE /tables/{tableId}/follow|无正文，分别设为关注、未关注。须重新验证本人、表未删除、域、ViewBasic 和直接关系。新增须有我的数据范围依据或已关注，取消须本人关系。目标状态已满足且仍可证明范围时只读确认，不重写。非拥有者取消前须满足下文核对门禁，禁止范围外摘要|

共用 Error 的 code、message、trace_id。401 清会话视图，403 清授权范围，404 对象不可用并移除，409 引用或关系已变须重读，422 校验失败清错误条件结果，502 上游失败，503 未配置或能力暂不可用，504 超时。按 code 区分未配置与暂时失败。仅部分成功时保留可验证字段。禁止向客户端透出上游错误原文。写入已发出且无确切结果时，含断连、超时及无法解析回执，一律进入待核对，禁止自动重试。所有读写、拒绝与未知按模型复用 045 公共审计，禁止记录请求头中的 Cookie、令牌或证明。

## BFF → OM 适配

1. 本人 loggedInUser 取 teams，关注需要时取 follows。GET /v1/search/query 复用 006 的 q 和排序白名单，默认 popularity 降序并验证唯一稳定次序。query_filter 合取未删除、有效类型、已核权限和归属或关注。owners 用 nested 子句在同一引用匹配 (type=user 且 id=本人) 或 (type=team 且 id 属于实际团队)，至少一个。非表关注匹配 followers 中本人 UUID，表按第 4 项，排除列和无能力类型。仅在授权、分片、关系和排序完整可证时返回连续页面，发现重复或漂移则停止续页提示重查。内部读取有界前缀，见下文。
2. 领域与索引组合严格按 [R3](../research.md)，与 047 共测混合目标中无域普通资产排除。GET /v1/search/entityTypeCounts 使用全混合非列范围及同一谓词，缺桶回查和完整性条件见 R4。计数请求也必须实证应用 042 条件。禁止通过直接访问 OpenSearch 补数。
3. 摘要按 R7 的路径和 006 字段读取，类型、UUID、全名和权限重新比对。表核对用 GET /v1/tables/{id}?fields=followers,owners,domains。PUT /v1/tables/{id}/followers 发送本人 UUID 的 JSON 字符串，DELETE /v1/tables/{id}/followers/{userId} 只填本人 UUID。只有 completed 且直接关系符合目标才报已生效。pending_approval、in_progress 用 042 WriteOutcomeNotice，未知结果只读核对。
4. 每次 following 请求（含重进、换副本、翻页、摘要复核）由 BFF 重新取同一委托下完整可证、未裁剪的 loggedInUser.follows，从中提取 table UUID 集合 F。分页前按 (table 且 ID 属于 F) 或 (非列非表且本人 followers 命中) 构造一个查询，仍合取可见、未删、域、检索条件和能力。F 确认为空则表分支恒假。表不再依赖旧 followers 命中，因此新关注能入选、取消自然排除。表本身尚未索引或与直接关系冲突时不得补造行。F 不完整、过滤超限或关系无法证实时中止受影响查询，非表独立查询仍可用。不可接受浏览器传入 F。星标和摘要以当前直接证据为准，另按 ID 查原始索引 followers 比较，不能用修正后的命中证明同步。

### 连续分页与中止（G1–G3）

- 先证明授权等价、索引范围无重叠、每个独立 UUID 在目标集合至多一个有效文档、列完整路径唯一，且 OM 实际返回稳定全序（popularity 降序，同值需验证稳定唯一补键）。仅有分桶文档数、样本无重复或页内 uniqueItems 均不够。缺少可靠保证时禁用受影响的连续分页、超限断言和相应精确计数，不能把第一页当完整结果。
- 对页 p 用一次受限检索 from=0、size=min(25×p,10000)，要求 exact total、有效完整分片、无超时、返回数与预期前缀长度相符。只读取证明顺序和安全投影所需字段。先核验全前缀按 UUID 唯一（列另以父 UUID 与完整 FQN），再截取该页。发现重复不跳行补位。以同一返回的准确唯一总数确定 more 及 overflow，二者分别判断是否还有窗口内页和是否超过 10,000。聚合统计单独验证，绝不累加前缀。
- prefix 是有序键数组的紧凑 JSON（UTF-8，无空白，非列键为小写 UUID 字符串，列键为 [父 UUID, 原始完整 FQN]）的 SHA-256 小写十六进制。页 1 禁传 priorPrefix，后续页及其摘要的 search 必传上一页 prefix。BFF 对本次前 25×(p−1) 项重算比较，不足或不一致视为 drift。摘要重核引用仍在对应页。prefix 只防前缀漂移，绝无授权用途。条件、身份、权限或关系改变作废续页，从首页重取。每次只证明该次结果，不能声称跨请求事务快照。
- next 才能续页并返回 prefix。end 仅表示已核实的窗口终点。interrupted 返回 more=false、空 items、无 prefix 和 stopReason（duplicate 重复、drift 漂移、incomplete 证据不足、syncing 关系未同步）。无独立证据时 overflow=null。界面不显示正常末页或空集，说明原因并允许首页重查。仅保留同范围仍获准的历史页，失权或失效项立即清除。授权本身不可证时拒绝整个请求，不泄露数量。验证大前缀大小、时延、稳定键与精确总数失败则阻断 G3，不回退裸 offset。

### 表核对边界（G4）

- GET 先重核会话、租户、本人资格、未删除、域与 ViewBasic。通常只允许本人当前拥有（含实际团队）或直接关注的表。仅持 UUID、ViewBasic 或索引旧命中均不足。其余对象统一不可区分的 404，资格撤销走通用拒绝，不回传存在性、摘要或索引状态。
- 非拥有者取消后只能凭此前有权且已直接关注时由受信端在该表摘要签发的短期防篡改 recheckProof 经 X-My-Data-Recheck 核对。绑定当前会话实例、租户、主体、域、表 UUID、只读用途与失效时间，只能证明原范围，不能代替当前权限或用于写入。重复核对仍逐次核权，仅返回 MyDataRelation。不在当前范围且证明过期、错绑、伪造或缺失时按范围外拒绝。Web 仅在当前会话内存保留至核对结束，清除查询缓存中的证明，禁止记入日志、历史或切域意图。刷新丢失证明后重新核权，按第 4 项重读真实本人关系并重新检索。仍拥有或直接关注时才可普通核对。两者皆无时移除不合格行，禁止越范围 GET、恢复旧行或凭缺席宣称取消成功，无法确认的结果保持未核实。
- **当前未证明存在符合要求的受信证明能力**。045 仅提供会话一致性比较及受信能力核实边界，不代签。loginInstance 只用于连续性比较，浏览器持有 Cookie，loginInstance、session_id、Cookie 均不得作签发密钥，不得复用登录、访问或委托令牌。仅在已证实独立、受信、用途隔离的签发验证能力及期限策略后才可启用。无能力时不签发，非拥有者 canChangeFollow=false，服务端同步拒绝该类 DELETE 和超范围 GET，G4 与对应 SC 保持阻塞。禁止自行引入密钥、状态库或将审计记录用作授权。其他写路径也须先验证关系完整性和安全复核可用。
- Web 按会话、租户、本人和表隔离待核状态，跨标签重取仍锁定。直接关系已确认而原索引滞后则保留反馈，未知时只读重试。重进重新取 F 和有权对象的关系，禁止凭旧请求或消失的行解除未知状态。

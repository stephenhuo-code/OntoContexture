# 048 对接约定

[OpenAPI 3.1 草案](my-data.yaml) 仅供设计评审。实施时先合并 paths 和 MyData* 至 `contracts/openapi/bff.yaml`，公共引用改为文件内引用，沿用 session、Error、WriteOutcome、EntityType、AssetRef、Ref。生成 `packages/ts-api`，禁止手写平行浏览器类型。保持 042、006 路径和返回兼容。

## 045 外壳

- 依同批 045 的 `apps/web/src/shell/settings/index.ts`，用 `registerSettingsSection("assets", MyDataPanel)` 注册并卸载注销。由唯一 SettingsHost 接管 #assets，保留背景路径与查询，无设置侧栏。默认 owned。显式入口清栈。用 SectionContext 的 remember/back/close、pushLayer 管理焦点、选择、滚动和逐层返回。未注册或 getSettingsAccess 的 assets 非 visible 不预取。signal 取消请求，epoch 隔离晚到响应。
- 切域调用 `applyDomain(domainFqn 或 null, {tab, keyword, type})`，由 045 经 042 保存与重载。一次性意图仅限当前标签页、会话实例、租户、主体、预期域和这三项筛选。重载即消费删除，实际域和身份一致且重新核权后才用 restored。失败清意图并保留旧状态。禁止保存摘要、令牌、旧页和选择。普通菜单切域不恢复。
- 每个操作重新要求有效 Web 会话、现有角色准入和 045 的 `app/settings_access.py require_personal(ctx)`（OM 管理员或本人 ViewAll）。禁止仅 Bearer、前端传身份和服务端回调 access。委托同一身份，通过 042 OmClient 和 shell_scope 取实际 Persona、领域。共用客户端变化由 045 统筹。

## 047 与 006

共享同一组 typed owner 和领域判据及夹具。047 在 `/bff/v1/members/teams/{teamId}/assets` 按可见路径和指定 Group 查非列资产，只读。048 按本人实际成员身份，不把树可见性当成员证据。共同复用 006 搜索转义、类型、按名摘要和权限投影。跨区实体以类型和 OM UUID 核对，列例外见 [模型](../data-model.md)。两区不互调浏览器路由。

## Web → BFF

以下均以 `/bff/v1/my-data` 为前缀。同源 Cookie，执行既有来源和防跨站校验，响应 private, no-store。拒绝未声明参数、额外身份、任意过滤表达式及无正文操作携带的正文。POST 读操作无副作用。

|操作|契约补充|
|---|---|
|POST /search|例如 `{"tab":"owned","page":1,"type":"table"}`。省略 type 为全部。先 trim 再校验。第 400 页 more 必为 false。仅 overflow=true 提示“仅可浏览前 10,000 条结果，请缩小检索范围。” issues 标明类型缺能力、暂不可核验或同步中，不能从不完整空页推断无记录|
|GET /stats|无筛选参数。例 `{"total":null,"table":5,"database":0}` 仅首项不可核实。已确认空集才报 0|
|POST /summary|携带原 search 与 asset。重新确认范围和引用，再取最小字段。列 id 必须等于 fqn，核对父 UUID。不可核字段列入 unavailable，不用默认值伪装。仅获准的表且已知本人关系可返回 canChangeFollow=true|
|GET /tables/{tableId}/follow|只读复核本人关系及按 ID 查索引。关系未知时 following=null、indexStatus=unknown，拒绝越域和不可见对象|
|PUT、DELETE /tables/{tableId}/follow|无正文，分别设为关注、未关注。须重新验证本人、表未删除、域、ViewBasic 和直接关系。新增须有我的数据范围依据或已关注，取消须本人关系。目标状态已满足且仍可证明范围时只读确认，不重写。取消后即便不再拥有，也允许本人在获准查看该表时只读核对，不返回范围外摘要|

共用 Error 的 code、message、trace_id。401 清会话视图，403 清授权范围，404 对象不可用并移除，409 引用或关系已变须重读，422 校验失败清错误条件结果，502 上游失败，503 未配置或能力暂不可用，504 超时。按 code 区分未配置与暂时失败。仅部分成功时保留可验证字段。禁止向客户端透出上游错误原文。写入已发出且无确切结果时，含断连、超时及无法解析回执，一律进入待核对，禁止自动重试。所有读写及拒绝按模型审计。

## BFF → OM 适配

1. 本人 loggedInUser 取 teams，关注需要时取 follows。GET /v1/search/query 复用 006 的 q 和排序白名单，默认 popularity 降序并验证唯一稳定次序。query_filter 合取未删除、有效类型、已核权限和归属或关注。owners 用 nested 子句在同一引用匹配 (type=user 且 id=本人) 或 (type=team 且 id 属于实际团队)，至少一个。关注匹配 followers 中本人 UUID，排除列和无能力类型。仅在授权、分片、关系和排序完整可证时返回连续页面，发现重复或漂移则停止续页提示重查。每次 from=(page−1)×25，size=25，不查询第 401 页。
2. 领域与索引组合严格按 [R3](../research.md)，与 047 共测混合目标中无域普通资产排除。GET /v1/search/entityTypeCounts 使用全混合非列范围及同一谓词，缺桶回查和完整性条件见 R4。计数请求也必须实证应用 042 条件。禁止通过直接访问 OpenSearch 补数。
3. 摘要按 R7 的路径和 006 字段读取，类型、UUID、全名和权限重新比对。表核对用 GET /v1/tables/{id}?fields=followers,owners,domains。PUT /v1/tables/{id}/followers 发送本人 UUID 的 JSON 字符串，DELETE /v1/tables/{id}/followers/{userId} 只填本人 UUID。只有 completed 且直接关系符合目标才报已生效。pending_approval、in_progress 用 042 WriteOutcomeNotice，未知结果只读核对。
4. 同步期以直接关系为准。对当前会话待核表及重进后本人可核实的 follows 表集合，用同一搜索条件下的表 ID 命中补充关注查询，复核直接关系排除旧命中。差异 ID 在分页前以包含或排除条件并入同一次稳定查询，仍受可见性、域、类型、关键词和窗口限制。单独查未修正的索引与直接关系作比较。无法完整取得差异、请求过大或顺序未证实时，保留已确认反馈、移除已取消行，标同步中或部分失败，禁用不可靠续页，不手工拼入不匹配行。重核只用 GET 和只读搜索。若无法可靠完成收敛验证，阻断 G4。

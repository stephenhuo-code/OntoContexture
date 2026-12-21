# 049 与 045、047、033 的接入约定

以 [OpenAPI 3.1 草案](custom-properties.yaml) 和 [数据模型](../data-model.md) 为准。已读相邻工作树 specs/045-personal-settings/contracts/integration.md（含 EntityTag 纠偏版）及 specs/047-members/contracts/integration.md。跨工作树路径表示未来同仓位置。实施时将路径与唯一命名组件并入 contracts/openapi/bff.yaml，转换外部引用为主契约现有 Ref、WriteOutcome、Error，生成 packages/ts-api。保留 042、006 原路径与公共安全定义。以下仅设计。

## 045 容器与用户生命周期

- 045 在 apps/web/src/shell/settings/index.ts 导出 SettingsHost 的注册协议。049 在 apps/web/src/features/custom-properties/index.ts 仅导出组件适配器，不在 main.tsx、App.tsx 或模块加载时注册。仅 045 在 App.tsx 组合处负责注册和注销，使用 registerSettingsSection("properties", CustomPropertiesSection) 与 registerProfileExtension(MyCustomPropertyValuesSection)，各注册一次，可撤回。未注册不挂载、不预取。045 维护公共代码，不在 049 重写菜单、历史、OmClient 或权限提供器。
- GET /bff/v1/settings/access 归 045。properties = personal 且 Type 可查看。仅 visible 挂载定义页，denied 拦截直达，unknown 提示重试。个人资料身份与访问区之后的值插槽仅依赖 personal 及本人定义和值授权，不要求 properties。无查看权不显示属性名称或旧值。正文或授权读取失败仅影响该区域。
- 定义页使用 SectionContext 的 remember/restored 保留类别、查询、筛选类型和滚动位置，恢复先核权。新入口为表、术语、用户分类卡片，选择后才取该类完整定义并本地筛选。详情内 Esc 或右上返回分类聚焦原卡片，宿主返回沿用分区历史。编辑器取消、Esc、遮罩、焦点恢复走 pushLayer，先关内层。禁止把输入内容放入历史或 URL。页面导航使用 #properties 与 #profile，无锚点行为归 045。
- 值组件只收 ProfileExtensionProps 的 signal、epoch、pushLayer、invalidateSelf。独立读取本人扩展，禁止任意用户参数。成功后失效本人、资料与值的版本快照，调用 invalidateSelf。简介更新也使值快照失效，两侧保留仍获权的在编草稿，禁止后台刷新替换编辑基线。简介冲突归 045，文本属性按 Q7。定义写成功后失效相应类别和关联的本人或创建读取。注册入口切换、身份或权限变更时取消请求，抛弃过期 epoch，清空旧身份缓存。047 MemberDetailDialog 保持只读，绝不挂本人插槽。
- BFF 在 WebContext 基础上强制 session_row，拒绝无会话直调，沿用现有同源、防跨站与审计要求。每个设置和资料请求均在进程内调用 045 app/settings_access.py 的 require_personal(ctx)。入口判定走 resolve_access(ctx) 的 properties 语义，不经 HTTP 回调。设置还要 Type 查看权及目标分类权限。创建定义 GET 的上下文仅由受信 WebContext、session_row 和目标枚举确定。使用本人委托，由 OM 定义读取接口核验 Type.ViewBasic。无会话 401，明确拒绝 403，无法确认权限或依赖异常按第 5 项失败且不返回定义。不另查 personal、Create、表单权或 033 页面状态，不接受浏览器声称的创建资格。所有请求复用同一登录身份和委托，不用服务账号。

## 路由与上游映射

浏览器前缀为 /bff/v1/custom-properties。上游仅限现有 OM /api/v1，以下省略前缀。无任意路径、fields、JSON Patch、操作者、权限、领域或 Persona 入参，不接受浏览器提供的 If-Match。URL 类别严格枚举。名称始终通过正文传递。

| 浏览器请求 | OM 请求及结果 |
| --- | --- |
| GET /definitions/{category} | 类别 user、table、glossaryTerm。GET /metadata/types/name/{category}?fields=customProperties 取得完整数组和 Type id，再 GET /permissions/type/{id}。入口按 /permissions/type 的 ViewBasic 或 ViewAll。typeRef.type 固定 type，id 必须对得上类别。支持性独立于编辑权 |
| POST /definitions/{category} | 重新核 Type.Create、基线、全量同名、field 引用。当前 PUT 路径禁用。仅 G2 通过后按下节实施安全追加。不能把已存在的定义当成功，也不开放通用 Type 创建 |
| PATCH /definitions/{category} | 重核 Type.EditAll，按 name 精确找到唯一原定义，复核类型。条件 PATCH /metadata/types/{id}，先 test 对应 /customProperties/{index}/name，再只对变化的 displayName、description 作 add、replace 或清除显示名。清除后确认回退。不得移除定义或变更 config |
| GET /me/values | 由 045 核实本人 UUID，GET /permissions/user/{id}，按字段优先判定查看与写入。按名称读取 user 类型定义。已核权且定义明确为空数组时直接返回空行列表，不取扩展。存在定义时 GET /users/{id}?fields=extension 读取本人完整值。缺失投影不能当作已确认空值。用户定义读取与设置入口分权 |
| PATCH /me/values | 同上重核本人、定义与值。条件 PATCH /users/{id}。只改 /extension/{escapedName}。父级确实不存在时按已核实形态 add /extension 单项对象。清空已有项 remove 该键，最后一项重读可为空对象或已确认无扩展。原本未填的清空直接确认无变更。禁止用 PUT 或整个 extension 替换 |
| GET /creation/{target} | 仅 glossary、glossaryTerm，GET /metadata/types/name/{target}/customProperties。200 数组有效才投影，空数组成功。403 明确拒绝，404 与畸形响应按依赖异常处理。无表单含义、无编辑权。033 自行读取 OM 已有表单并决定必填性。050 暂缓 |

新增候选按 T:253–295 的 GET /metadata/types?category=field&limit=100 逐页取 after，按 id 去重，检测重复游标、同名多 ID、缺失、已删除和非 field，禁止用展示标签猜 id。服务端只映射 string、integer，核实后以 {id,type:"type"} 作为 propertyType。失败则停用新增，保留可读列表。canCreate、canEdit 和 editable 都是权限与能力门禁的交集。canEdit 仅作用于 supported 项。不能新增时 createTypes 为空。权限未知时拒绝写入，配置或能力未就绪用 unavailable 指出。每个写请求重新计算，绝不相信界面标志。

统一经 042 OmClient，按会话注入 Persona，除 045 本人身份引导外不关闭。沿用 domain_rule="auto"。写操作、单体以及 /permissions/type 和 field 类型目录均由 045 公共规则保证不注入领域，混合搜索的无域页面策略也归 045。类别与定义不由资产领域决定。如有冲突交 045 统一登记例外，049 不改公共规则。

## 条件写与失败反馈

1. 使用 045 的 request_versioned(ctx, path, params=...) 获取 (body, EntityTag 或 None)。EntityTag 包含 entity_type、entity_id、version、response_etag、if_match。由 045 验证返回的同一单体数值 version 并生成 `W/"<version>"`，1 → W/"1.0"，1.25 → W/"1.25"。格式须与 Java Double.toString 一致，布尔、字符串、负数、非有限、不可复现数值都不可用。响应强 ETag 只作读取元数据，强标签缺失但受信版本可用仍可按门禁写入。不得转发客户端头、猜版本、用通配符、标签列表或降级无条件写。
2. 初次读取返回独立 revision。保存时先核权，再按同身份重读，核对类别、UUID、目标、完整性和基线。拒绝旧稿，不能把刷新得到的新版本直接套到旧稿上。禁止以类别名称取得的其他实体版本代替写目标。即使比较通过也必须走 045 的 request_write_if_match(ctx, "PATCH", path, etag=同一受信单体的EntityTag, patch=由BFF构建的操作)。写后独立读取，禁止回传上游原始实体。
3. 追加仅作为 G2 受限候选。先证明原数组可保护且可追加，存在数组用 /customProperties/-，属性根确实不存在时仅在可证明不会覆盖时 add /customProperties。必须同时具备 Create 和该 PATCH 所需 EditAll。缺少可验证的原子只增能力时对仅 Create 的主体保留原产品要求、禁用对应路径并记录验收缺口。绝不向 PUT 回退。
4. 200 写响应复用 WriteOutcome。pending_approval、in_progress、正 pendingChangeCount 用 042 WriteOutcomeNotice。仅 completed 且无待决并读回一致才报告已保存。超时、空 202、缺少待审批标识或读回不一致归结果未确认，不能自动重放。普通错误保留原始输入。失权时清受限内容。
5. 错误沿用 contracts/schemas/error.json。401 沿用会话恢复，403 auth.om_forbidden，目标失效 404 upstream.not_found，重复键 409 properties.name_conflict，基线过期或 OM 412 / 已证实的版本冲突由 045 om.precondition_failed 转 409 properties.conflict。其他 409 不冒充版本冲突。422 properties.invalid_input，503 om.conditional_write_unavailable 表示安全写能力缺失，503 upstream.unavailable 表示读取不可用，502 properties.invalid_response 表示契约异常，结果未确认 502 properties.unconfirmed。禁止输出上游正文或错误中的敏感值。
6. 日志和错误只含允许的上下文，不保留 revision、EntityTag、草稿和个人原值。响应禁止共享缓存。允许重试读取，未知写入结果先查证，冲突需用户主动重新读取。

## 审计与回归

services/bff/src/contexture_bff/audit.py:21–37 的现成写事件只记录方法和路径，049 的键不在 URL。由 045 先交付覆盖三类动作的公共能力，049 仅在本区接入并验证，不用旧写事件冒充读取或拒绝。真实请求及测试专用探测均须先具备审计。遵循 contracts/schemas/audit-event.json，以 read、write、authz_deny 区分动作，resource.kind 取 api，ref 记录操作及获准审计的目标类型、UUID 与字段标识，关联 trace_id 和受信主体。受信主体、调用方（含适用的 Agent）、租户、令牌来源、授权依据、目标范围及结果通过事件与关联的结构化日志共同记录，禁止记录凭据，不给封闭事件结构任意加字段。不记录字段值或原始错误。校验日志与追踪对读取失败、写入拒绝、超时和冲突同样可追溯。

验证 rolesCode 等特殊键触发 OM 额外授权时不重试其他写路径。对 045 的 request、request_write 旧签名和原 WriteOutcome 行为跑 042 回归。字段请求与 045 简介必须共享版本失效通知，不能共用可互相覆盖的提交正文。

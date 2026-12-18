# 049 · Phase 0 设计依据与能力核对

2026-12-18。范围按规格提交 14c66fc 与公共决定 741ff97。仅核对本地源码。下述证据前缀沿用 [对照表](om-parity.md#证据坐标)，J 为 OM 2.1.1（69b4f421）openmetadata-service/src/main/java/org/openmetadata/service，E 为 J/jdbi3/EntityRepository.java，R 为同目录 TypeRepository.java，T 为 J/resources/types/TypeResource.java。门禁表示实现需验证的条件，未声称运行成功。

## 1. 管理范围与授权

**决定** 浏览器仅访问 Web BFF，先用 045 的本人资格，再对具体操作授权。类型入口、类型详情、定义新增、定义编辑、本人值、创建表单读取六个判断独立。类型实例与本人只使用 OM UUID，不接受浏览器指定主体。主体来自当前会话，OM 决定最终授权。

**依据** 741ff97 的 specs/Phase2-个人中心与工作空间设置实施建议.md:19,40,54 及 docs/adr/0003-前端架构与管理端策略.md:141–149。ADR 区分租户内管理和平台运维，未逐项授权 Type 管理。产品已允许工作空间业务配置，实施前须由架构评审确认其归属和非管理员 Type 授权是否落在既有决定内。若超出先修订 ADR，未通过前禁用相关配置操作并记录未达范围。不能把织境管理员或 OM 管理员直接映射成所有字段权限。

J/resources/permissions/PermissionsResource.java:53,96–154 提供 /permissions/type、/permissions/type/{id}、/permissions/user/{id}，不传 user 查询参数。T:342–391 的 /metadata/types/name/{name}?fields=customProperties 对支持扩展的类别按实体类型 ViewCustomFields 检查。T:689–739 的 /metadata/types/name/{entityType}/customProperties 按 Type.ViewBasic 检查，查询异常可返回 404。二者不互相降级。U/utils/PermissionsUtils.ts:186–213 与 U/utils/PermissionDerivation.ts:65–86,108 支持字段键优先，仅完整权限结果中确实缺键时回退。拒绝、条件未决、读取失败都不等于缺键。

**舍弃** 用设置入口决定资料写权，或让 033 借用设置读取。两者都会错误合并不同授权上下文。

## 2. 新增定义存在独立阻断项

**校正** [原对照表](om-parity.md) 的“新增定义”行将重复拒绝条件概括得过宽。T:610–634 公开 PUT /metadata/types/{id} 取 Type.Create，调用 R:173–175 的 addCustomProperty，实际 updateExisting=true。R:178–180 的 createCustomProperty 才传 false，调用者见 J/rdf/GlossaryRdfImporter.java:1740–1752。R:183–214 在进程内按 Type 加锁，按精确字符串比较，同名时仅 false 分支拒绝。公开 PUT 没有把 If-Match 传给该方法。不能拿 RDF 导入当新增接口。S/type/basic.json:129–135 和 U/constants/regex.constants.ts:41–42 限制键，UI 的忽略大小写查重比底座严格。

**决定 G2** 现有公开 PUT 无法证明只新增，禁用。仅有 Create 的路径目前阻断，SC-002 仅新增组不通过，SC-001/004/007 的新增结果须按实际身份分开举证，不能用禁写断言代替成功。对同时具有 Create 和 EditAll 的主体，唯一拟验证的替代是同一 Type 的条件 PATCH，完整读取、按规格规范化查重、校验 field 类型引用及客户端配置，保护原集合再追加一项。必须验证 OM 接受空集合与非空集合、校验等价、名称大小写并发、注册缓存更新与回滚。R:355–438 按名称计算成员变化，不能推断可跳过 PUT 校验。缺少任一保障则该路径同样禁写。绝不自动把 Create 要求改成必须有 EditAll，向负责人报告能力缺口。只要未能兑现原权限矩阵，就不能签完整验收。

**舍弃** 查重后无条件 PUT、单副本锁、跨请求凭据缓存、失败退回 PUT、提升权限、额外服务或补丁。它们不能满足跨窗口保护或超出授权范围。

## 3. 定义及本人值并发

**决定 G3** 仅复用 045 负责的 OmClient 条件读写适配。编辑基线绑定原主体、资源、目标键和版本。写前重读用于重新授权、判断目标是否变化及构建最小补丁，最终写必须由 OM 原子检查版本。目标已变拒绝并保留草稿。其他字段变化可在能证明安全时基于最新副本只改目标，否则要求重读重填。提交后的冲突不自动重放。

**依据** T:477–501、J/resources/teams/UserResource.java:1280–1344 都进入 patchInternal。J/resources/filters/ETagRequestFilter.java:40–46、J/resources/EntityResource.java:1341–1378、E:5170–5200,5554–5569 确认非空 If-Match 才进入条件路径。J/resources/filters/ETagResponseFilter.java:60–94 与 J/util/EntityETag.java:74–108,135–173 表明强标签受投影影响，OM 明确支持弱版本形式，通配符会跳过匹配。联审决定与官方 ingestion/src/metadata/ingestion/ometa/mixins/patch_mixin.py:79–111 及 J/util/EntityETag.java:91–124,199–204 一致。045 单独生成 W/"<version>"，049 只交回受信的同一实体 EntityTag。读取响应的强 ETag 仅供元数据，不能回显作写条件。缺失有效数值版本、格式不可复现或未通过实体门禁时禁写。E:11432–11475,13251–13256,948–958,7183–7234 的版本存储默认按版本比较，不能由 updatedAt 参数推断始终比较时间。E:13386–13391 条件更新关闭变更合并，不代表其他写者也使用条件更新。必须验证普通写者同版本合并、相同会话、不同投影与跨副本交错。测试不通过时禁用对应写路径。

R:116–125 的普通 storeEntity 更新类型映射，条件存储可能走不同路径。重读须核对定义、运行中字段验证和引用，不能只看响应。U/rest/metadataTypeAPI.ts:143–174,190–208 中数组按名重定位和 test 只防错位，不保证目标内容没变。J/ResourceRegistry.java:52–62 和 J/util/JsonPatchUtils.java:63–120,336–356 按触及路径推导权限。给本人补丁加全实体 test 可能扩大所需权限，禁止用它代替版本保护。

**舍弃** 仅比较读取时间、直接转发用户 ETag、自动按新索引强行重试、无条件整包覆盖。Type 和 User 各自验证，二者之间没有跨实体事务，定义并发变化导致值无法核实须停止并重读，不承诺跨资源原子性。

## 4. 值完整性与数据最小化

**决定 G4** 资料值区读取同一主体的完整、获权 extension，Web 只收白名单行。BFF 不回送任意扩展对象、认证字段或其他人的值。对单项修改以原键构建 JSON Pointer，点号是键的一部分，转义顺序为 ~ 再 /。首次写入缺失的父对象时须先证明确实为空，清空最后一项需核对 remove 与重读。E:794–798,12338–12406 的扩展比较、E:7349–7426 的全部扩展校验意味着其他无效历史值也可能阻止保存，不得删除它们换取成功。U/utils/CustomProperty.utils.ts:235–257 的全量空值清理不适合 FR-008。

S/type/basic.json:7–11 没有整数上下限。U/components/common/CustomPropertyTable/CustomPropertyCard/renderers/TextPropertyValue.tsx:31–52,115–128 规定安全整数并在提交时 trim。采用十进制字符串传递草稿，校验后才向 OM 写数字。HTTP JSON 在 BFF 解析时须保持整数精度，禁止先转浮点。历史超限只读，不能准确表达则隐藏原值并标明原因。对照表 Q7 已确定文本空白语义。

services/bff/src/contexture_bff/adapters/om_client.py:198–203,306–333 递归遮罩 password 且会把上游消息放进异常。合法键可能恰为 password，遮罩串绝不能当真实原值。对无法证明完整的项只显示不可准确展示，阻止相关写入并报告差异，不放宽公共遮罩。发往 Web 的错误统一脱敏，追踪只记类型、授权依据、脱敏目标、结果和 trace_id，不记明文或令牌。

**授权边界样例** J/resources/teams/UserResource.java:1314–1345,1372–1378 使用 path.contains("/roles") 识别受限字段。合法自定义键 roles 或 rolesCode 也可能触发管理员检查。即使字段编辑权为真，仍以实际 OM 拒绝为准，保持原值、提示无权并记录差异，绝不能改写整个父对象规避。J/jdbi3/UserRepository.java:379–396 与 E:7183–7234 还有带副作用的存储准备与版本校验，须验证同事务回滚。

**舍弃** 把未知当空、浏览器 Number 先转型、用对象属性名直接保存动态键、回传全量 User。均有误清空、精度损失或泄露风险。

## 5. 依赖与交付

**决定** 049 交付三类管理、本人值区和仅供术语及术语库创建的定义读取。按 741ff97 的 specs/Phase2-数据治理实施建议.md:7,20,29，033 自行读取 OM 既有表单，050 暂缓。U/utils/IntakeFormUtils.ts:50–61 与 J/util/IntakeFormUtil.java:29–34,58–69 的旧必填回退由 033 验证。定义空数组、被拒、异常不能推断表单状态。术语库只读不进管理页。未扩至指标或列。

**依据与替代** apps/web/src/shell/UserMenu.tsx:1–10、services/bff/src/contexture_bff/adapters/om_shell.py:16,190–198 的旧资料没有完整扩展。复用 045 外层和生命周期，不让 047 目录承担编辑。沿用 042 的 Persona、领域及 WriteOutcome 规则，见 specs/042-ai-shell/contracts/om-client-rules.md §1–5。现有 OmClient.request 只回正文，request_write 返回正文和结果，均缺条件写参数（om_client.py:231–305）。由 045 统一扩展并验证兼容，未具备前不发送条件写。拒绝自建第二套认证、数据表或公共客户端。

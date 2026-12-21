# 049 自定义属性任务清单

2026-12-21 收尾以[只读交付与逐项遗留](closeout.md)为准。46/60 不变。下列阶段和历轮记录描述原完整计划及当时证据，管理写、隔离授权与审批另验。
2026-12-21，产品负责人确认 049 自定义属性验收通过。T059 的[负责人手验](acceptance.md#负责人记录)已登记。独立评审、CI 和隔离环境验证仍按各自证据核收。

依据 [规格](spec.md)、[方案](plan.md)、[研究](research.md)、[模型](data-model.md)、[接口](contracts/custom-properties.yaml)、[接入协议](contracts/integration.md)、[验证指南](quickstart.md) 与本树 [技术方案联审](../Phase2-第一批技术方案联审.md)。所有路径相对仓库根目录，跨分支文件按合入位置描述。按本树联审与第六轮授权，以 0991a13 为本轮共同基线，045–049 五路并行开展本地开发与离线测试，公共基础优先。各分支仅准备本区增量，主协调串行集成，第一批合为一个 PR。第七轮仅获准共享站点非破坏性只读联调和登录退出，部署由主协调负责，隔离窗口另约。

## Phase 1 准备

ADR-0003 §5 的 2026-12-19 补充已确认管理范围。G1 真实授权与 G2 原子新增仍待验证。045 的宿主、资格、目录策略、审计与条件写已在共同基线合入。049 已接入只读路径，写入仍关闭。

- [X] T001 [P] 对照 docs/adr/0003-前端架构与管理端策略.md §5 与 specs/049-custom-properties/plan.md G1 核定管理写边界，按路径保留脱敏测试证据，超界先交架构决策，未确认不得实施管理写。
- [X] T002 [P] 核对 specs/045-personal-settings/contracts/integration.md 和 specs/047-members/contracts/integration.md 的实际交付，检查 apps/web/src/shell/settings/index.ts、services/bff/src/contexture_bff/app/settings_access.py、services/bff/src/contexture_bff/adapters/om_client.py 的签名和所有权，确认 045 先提供读写与拒绝审计、目录不注入领域及混合搜索无域页面策略，缺口退给 045，047 成员详情只读。
- [X] T003 按 specs/049-custom-properties/quickstart.md §1 离线解析 specs/049-custom-properties/contracts/custom-properties.yaml 全部引用和六个操作，核对 Ref、WriteOutcome、Error 及根契约冲突，由主协调按 045 → 047 → 046 → 048 → 049 串行集成公共 OpenAPI、生成客户端及 main.py，合并后重生成。此顺序不限制各区并行开发。

## Phase 2 公共前置

- [X] T004 本分支在 contracts/openapi/bff.yaml 增量合入 /bff/v1/custom-properties 六操作，逐操作仅允许会话，重定位引用并核对路径、operationId、封闭字段与错误码，保留 042/006 和其他分区，先提交契约。
- [X] T005 [P] 在 services/bff/tests/contract/test_custom_properties_definitions.py 分别为 listCustomPropertyDefinitions、createCustomPropertyDefinition、editCustomPropertyDefinition 写 GET/POST/PATCH /definitions/{category} 正反契约测试，覆盖三类别、只读能力、缺字段、额外配置、重复、过期、禁写及 WriteOutcome。
- [X] T006 [P] 在 services/bff/tests/contract/test_custom_properties_values.py 分别为 getMyCustomPropertyValues、updateMyCustomPropertyValue 写 GET/PATCH /me/values 正反契约测试，拒绝 userId、数值 JSON、整对象和伪造权限，核对三态、清空、冲突及结果未确认。
- [X] T007 [P] 在 services/bff/tests/contract/test_custom_properties_creation.py 为 listCreationCustomProperties 写 GET /creation/{target} 正反契约测试，断言目标枚举、空数组、拒绝、畸形响应和无管理字段。
- [X] T008 在 services/bff/tests/contract/test_custom_properties.py 对六操作比较 FastAPI 与正式契约，测试无会话、纯 Bearer、跨站、任意头与补丁注入、响应脱敏和错误形状，逐项确认因路由缺失失败，连同 T005–T007 先提交红测。
- [X] T009 本分支用 pnpm --filter @contexture/ts-api generate 生成 packages/ts-api/src/bff.d.ts，执行 pnpm --filter @contexture/ts-api check，合并冲突从合并后契约重新生成，单独提交生成结果。
- [X] T010 [P] 在 services/bff/tests/unit/test_custom_properties_common.py 先写失败测试，覆盖 045 公共规则下 Type 目录和权限路径不注入领域、保留受信 Persona、定义键、身份绑定、同 UUID 条件写、版本 1 与 1.25、强标签缺失或投影不同、错实体、布尔/字符串/负数/非有限版本、通配符、审批、空 202、超时及日志泄露。
- [X] T011 [P] 在 apps/web/src/__tests__/custom-properties-lifecycle.test.tsx 先写失败测试，覆盖未注册不预取、未授权分区正文请求零次、撤销注册、退出重登、撤权、迟到响应、取消恢复焦点、重复提交、冲突不重放和未确认不报成功，待 T010、T011 都完成后统一提交红测再实现。
- [X] T012 在 services/bff/src/contexture_bff/app/custom_properties.py 建立共享定义和编辑基线投影。name、fieldType 非空，supported 必填。「类型名严格为 string 或 integer 时才支持维护。」「显示名回退 name，原键区分大小写且点号不拆分。」保留可选 displayName、description，按 type 与 OM UUID 识别主体对象，仅可写时给非空 revision，绑定主体、租户、用途、类别、UUID、版本、编辑投影摘要及目标定义，不含正文、不授权。
- [X] T013 在 services/bff/src/contexture_bff/adapters/om_custom_properties.py 复用 045 request_versioned 和 request_write_if_match，固定路径、会话委托、Persona 与 domain_rule="auto"，仅用本请求受信同实体 EntityTag 的 `W/"<version>"`，1 编码为 W/"1.0"。拒绝不可复现版本、跨对象、浏览器标签、通配和无条件重试，保留原 request、request_write。
- [X] T014 在 services/bff/src/contexture_bff/app/custom_properties.py 实现核权后重读比对、目标消失 404、陈旧或已证实 412/om.precondition_failed 转 409 properties.conflict，其他 409 不误判。未证明原子性返回 503 om.conditional_write_unavailable。相同内容不重写，completed 无待决且独立读回匹配才成功，未知结果 502 properties.unconfirmed 不重放。
- [X] T015 在 services/bff/src/contexture_bff/api/custom_properties.py 建立路由和会话守卫，复用 services/bff/src/contexture_bff/api/deps.py WebContext 和 session_row、同源防护，拒绝额外字段和任意上游参数，按接入协议处理 401/403/404/409/422/502/503，禁止共享缓存和透传上游正文。
- [X] T016 由 045 独占 services/bff/src/contexture_bff/main.py 最终装配，049 在 services/bff/src/contexture_bff/app/custom_properties.py 提供读取工厂和接入测试，复用 045 进程内资格判定，禁止回调 access HTTP 或另建账户、权限库。
- [X] T017 在 apps/web/src/features/custom-properties/usePropertyEditor.ts 实现受控草稿、signal/epoch、提交锁、取消、失权清除、普通失败保留原文、冲突主动放弃后重读重编、待决查证和单区失效，接入 apps/web/src/features/custom-properties/PropertyWriteFeedback.tsx 复用 WriteOutcomeNotice 区分 pending_approval、in_progress、正 pendingChangeCount。
- [X] T018 在 apps/web/src/features/custom-properties/index.ts 先定义两个符合 SettingsHost 协议的适配器的导出边界，T033、T045 分别提供实际组件，模块无注册副作用。外壳和 App.tsx 组合注册、注销、047 可见性注入归 045，049 不改 main.tsx 或 App.tsx。跑通 services/bff/tests/unit/test_custom_properties_common.py 与 apps/web/src/__tests__/custom-properties-lifecycle.test.tsx，提交公共绿测实现，再独立重构重复清理逻辑并复测。

- [X] T019 在 services/bff/tests/unit/test_custom_properties_audit.py 先提交失败测试，按 contracts/schemas/audit-event.json 验 read、write、authz_deny 及拒绝、超时、冲突、读回失败，验证上游耗时、分页页数、读回耗时可观测，检查 trace_id、tenant_id、受信主体、调用方、令牌来源、授权依据、目标范围、结果齐全且无敏感原文或凭据。
- [X] T020 在 services/bff/src/contexture_bff/api/custom_properties.py 仅接入 045 先行交付的 services/bff/src/contexture_bff/audit.py 公共读写与拒绝审计，测试专用入口也须复用，逐项核验 T019 的受信上下文与结果，resource.kind 取 api，ref 仅含获准标识，关联脱敏日志与追踪，按操作和结果统计上游耗时、页数、读回耗时与失败，不以用户或键作标签，不记草稿、原值、revision、EntityTag。离线确认审计测试通过，提交实现后重构复测。未通过不得发起任何真实验证。

**检查点** 045 公共审计已接入且测试通过，公共测试通过，六操作红测按故事追踪，未实现的路由不得假成功。045 基础接入就绪后开始故事，G1–G4 未证明的写能力保持关闭。

## Phase 3 US1 在工作空间维护属性定义（P1，MVP）

**目标与独立测试** 只挂载 #properties。用独立的三类别定义、历史类型、既有值和表单引用夹具跑六组合及六组权限，搜索、修改、重开后原键、类型、值与引用零误改。无需本人插槽或 033。安全禁写可独验，不能替代新增成功。

### 先提交红测

- [X] T021 [P] [US1] 在 services/bff/tests/unit/test_custom_properties_definitions.py 测原长 0/1/256/257、前后空格、允许及非法字符、同类大小写重复、跨类同名、历史键、分页异常、空描述、清显示名、权限组合和禁止 PUT、删除、改名、换类型。
- [X] T022 [P] [US1] 在 apps/web/src/__tests__/custom-properties-definitions.test.tsx 测菜单与直达、用户默认、切类清旧数据且仅请求所选类别、搜索及清筛选新增上游请求为零、无匹配清筛选、空列表、待配置、局部失败重试、历史只读、焦点和保存前撤权。
- [X] T023 [P] [US1] 在 services/bff/tests/integration/test_custom_properties_definitions.py 编写真实委托测试，断言搜索与清除均不增加 OM 调用，覆盖入口缺失、类别受限、只读、仅 Create、仅 EditAll、双权，按 quickstart.md §3 编写独立 upstream_gate 用例，分别对编辑与追加设置并发同步点、事务失败及缓存重读断言。
- [X] T024 [P] [US1] 在 tests/e2e/custom-properties.spec.ts 和 tests/e2e/custom-properties-edit.spec.ts 写 US1 六组合、两条保存失败重试与取消、同定义同字段及异字段、同名并发新增场景。编辑中列表重排后检查按原键定位或提示冲突，删除目标的情形用切换预置快照模拟并断言不写邻项，不执行定义删除，核对旧稿保留、最多一次有效变更和相邻数据不变。待 T021–T024 汇合后确认预期失败并提交红测。

### 实现与验证

- [X] T025 [US1] 在 services/bff/src/contexture_bff/app/custom_properties.py 定义新增、编辑白名单。新增必传 revision、name、fieldType、description。「新增校验原名 1–256 个 ASCII 字符，首位字母或数字，后续名单见 FR-005。」之后只允许英文字母、数字、半角空格及这些半角符号 `` _ - . , ; % # @ ! ' ( ) { } [ ] | = + ? ` ``。「去尾空格后同类型忽略大小写查重，包含不支持的历史定义。」「描述修剪后必填。显示名修剪为空即回退，编辑用显式 null 清除，缺字段不动。」编辑必传 revision、非空原键 name 和至少一个说明字段，禁止改名、换类型、删定义或重建。重复报 409 properties.name_conflict，非法输入报 422 properties.invalid_input。
- [X] T026 [US1] 在 services/bff/src/contexture_bff/adapters/om_custom_properties.py 读取 /metadata/types/name/{category}?fields=customProperties 与 /permissions/type/{id}，核对类别及 typeRef。按 /metadata/types?category=field&limit=100 翻 after，按 UUID 去重，缺失、删除、非 field、重复游标或同名多 ID 停用新增，类型引用只用已核实的 id 和 type。
- [X] T027 [US1] 在 services/bff/src/contexture_bff/app/custom_properties.py 用 require_personal 与 resolve_access 核对 OM 管理员或本人 User.ViewAll、Type.ViewBasic 或 ViewAll、类别 ViewCustomFields。按 user/table/glossaryTerm 返回 category、typeRef、items、canCreate、canEdit、createTypes，分别取 Create/EditAll 与能力交集。不可新增时类型数组为空，标明 unavailable 原因，历史不支持项始终只读。
- [ ] T028 [US1] 待预约且 G1 核定后，在 services/bff/tests/integration/test_custom_properties_definitions.py 中仅经 045 受审计的条件写适配运行 upstream_gate，不调用 049 写路由，先逐路径验证 G1–G3。编辑、双权条件追加各验版本推进、相同基线并行落库仅一次、回滚、跨副本、关系和缓存、空数组与缺根、大小写同名及 field 校验。仅 Create 无安全路径保持阻断，按身份留存脱敏测试结果并向负责人报告 SC-002 仅新增组缺口，仅核实不发上游写，503 留待 T034 复验，双权通过不可销项，不用 PUT 探试。
- [ ] T029 [US1] 在 services/bff/src/contexture_bff/adapters/om_custom_properties.py 仅放行 T028 已证明的 Type UUID 条件 PATCH。编辑先 test /customProperties/{index}/name 再仅改 displayName、description。追加须 Create 加 EditAll 且证实只增，使用 /customProperties/-，缺根时仅证实无覆盖才 add 根。未过门禁只实现拒绝，禁止借权。
- [ ] T030 [US1] 在 services/bff/src/contexture_bff/app/custom_properties.py 保存时重核权、基线、精确唯一原键、原类型和配置、全量重名及 field 身份，不可安全定位则拒绝。读回核对显示名回退、描述、类型与其他定义。
- [X] T031 [US1] 在 services/bff/src/contexture_bff/api/custom_properties.py 提供定义 GET/POST/PATCH 并复测 services/bff/tests/contract/test_custom_properties_definitions.py，禁止 glossary 管理、删除及任意配置。
- [X] T032 [US1] 在 apps/web/src/features/custom-properties/CustomPropertiesSection.tsx 实现用户、表、术语分列，展示属性名、显示名、描述、原类型和只读标识，完整集合按名与显示名忽略大小写搜索，区分空、无匹配、失败、无权和未配置，用安全 Map 和转义处理 constructor、点号与空格。
- [X] T033 [US1] 在 apps/web/src/features/custom-properties/DefinitionEditor.tsx 对齐 T025 校验及文本、整数选择，编辑锁定原名和类型。从 apps/web/src/features/custom-properties/index.ts 导出 CustomPropertiesSection 供 045 注册 properties，visible 才加载，unknown 可重试，denied 拦截。remember/restored 只存类别、查询与滚动，pushLayer 处理 Esc、遮罩和焦点，读回成功后失效关联资料与创建读取。
- [ ] T034 [US1] 待预约，独立运行 services/bff/tests/integration/test_custom_properties_definitions.py 和 tests/e2e/custom-properties.spec.ts 的 US1，复验仅 Create 禁写、有效请求返回 503 且上游零写入，核验 SC-001/002/004/006/007。提交通过的最小实现，再重构 apps/web/src/features/custom-properties/DefinitionEditor.tsx 公共校验并复跑，未放行用例逐条记阻断。

**检查点** 仅 Create 的 SC-002 持续阻断。SC-001、SC-004、SC-007 的新增场景须独立举证，双权追加未证明则对应项也阻断，不能用禁写测试替代成功路径。

## Phase 4 US2 在个人资料维护本人的值（P1）

**目标与独立测试** 只挂载 #profile，使用预置用户定义、本人和另一用户。隐藏 Type 菜单后验不可见、只读、可编辑，逐项保存、清空、重填后只改变本人目标键。无需 US1 新建定义。

### 先提交红测

- [X] T035 [P] [US2] 在 services/bff/tests/unit/test_custom_properties_values.py 写 Q7、Unicode 空白、前导零、-0、空与 null 测试。九组中 -9007199254740991、9007199254740991、0 精确通过，±9007199254740992、9007199254740993、1.00000000000000001、1e3、+1 六组拒绝且不写。
- [X] T036 [P] [US2] 在 apps/web/src/__tests__/custom-properties-values.test.tsx 断言每次加载只发一次本人值请求且行数增长无逐行请求，测三组权限、隐藏 Type 入口仍能按权填写、零与未填、超限和复杂只读、连续空格、清空说明、可恢复失败逐字符保留输入、切身份销毁草稿及失权先清敏感内容。
- [X] T037 [P] [US2] 在 services/bff/tests/integration/test_custom_properties_values.py 断言加载时本人 extension 完整读取一次且不会逐键请求，按 quickstart.md §3 编写独立 upstream_gate 用例，覆盖真实本人权限、缺字段与明确拒绝、已删除、遮罩 password、额外授权 rolesCode、含点和转义键、最后项清空、并行修改、回滚与超限邻项不变断言。
- [X] T038 [P] [US2] 在 tests/e2e/custom-properties.spec.ts 和 tests/e2e/custom-properties-edit.spec.ts 写 US2 文本、零、清单项、清最后项、重填、失败后再试、取消、同值覆盖与清空、不同值、简介与值双窗测试，核对另一人及 047 详情无写入。待 T035–T038 汇合后确认预期失败并提交红测。

### 实现与验证

- [X] T039 [US2] 在 services/bff/src/contexture_bff/app/custom_properties.py 实现 revision、非空 name、value 必传。「本人值输入仅用字符串或 null。空串、纯空白或显式 null 清空单项。文本两端按 OM 的 trim 语义移除空白，内部连续空格保留，界面保持其可见。」「整数按相同首尾处理后先验证 ^-?[0-9]+$，再比较绝对值数字长度与 9007199254740991，精确转为十进制整数，允许负号、前导零，−0 读回 0。严拒小数、指数、加号和近似值。禁止把失败输入转换为空值。」去前导零后比较，拒绝非 ASCII 数字，不舍入。
- [X] T040 [US2] 在 services/bff/src/contexture_bff/adapters/om_custom_properties.py 只取 045 会话核实的本人 UUID，读 /permissions/user/{id}、user 类型定义与 /users/{id}?fields=extension，保证 JSON 整数无损。拒绝任意用户参数，不将缺投影当空。
- [X] T041 [US2] 在 services/bff/src/contexture_bff/app/custom_properties.py 先 require_personal，再分别判 ViewCustomFields、EditCustomFields，仅完整结果缺对应项时回退 ViewAll、EditAll，拒绝或未决不回退。返回 items，每行必含 definition、state、editable。「absent 表示确认未填，present 表示有准确的可见值，unrepresentable 表示无法准确展示。授权失败不返回行。」「所有 displayValue 均为字符串。」仅 present 带非空 displayValue。「未填行无 displayValue，0 和文本“0”均属于 present。」历史其他类型与超限准确原文只读，复杂或遮罩值不可准确展示，未读全、已删除或授权不明禁写。
- [ ] T042 [US2] 待预约，在 services/bff/tests/integration/test_custom_properties_values.py 中仅经 045 受审计的条件写适配运行 upstream_gate，不调用 049 写路由，先验证 G1/G3/G4。单独证明 User.extension 版本推进、条件原子入库、事务回滚、跨副本、审批、精度、遮罩、清空及邻项完整性，含同会话与普通非条件写者，保留脱敏测试证据，不能沿用简介验证结论。
- [ ] T043 [US2] 在 services/bff/src/contexture_bff/adapters/om_custom_properties.py 仅对 T042 证明安全的 User UUID 条件 PATCH，按 JSON Pointer 转义原键，只 add/replace/remove /extension/{escapedName}，确认缺根才 add 单项对象，未填清空不写。禁整份替换、写简介或绕过特殊键额外授权。
- [ ] T044 [US2] 在 services/bff/src/contexture_bff/app/custom_properties.py 写前复核本人、定义身份与类型、字段权限、基线及完整性，保护历史非支持项、超限和遮罩，读回确认单键及最后一项已清空或值精确匹配。在 services/bff/src/contexture_bff/api/custom_properties.py 暴露本人 GET/PATCH，复跑 services/bff/tests/contract/test_custom_properties_values.py。
- [X] T045 [US2] 在 apps/web/src/features/custom-properties/MyCustomPropertyValuesSection.tsx 展示字段、原类型、描述、值状态与不可准确显示提示，保留文本空格，局部失败不清其他资料。由 apps/web/src/features/custom-properties/index.ts 导出 MyCustomPropertyValuesSection 供 045 注册本人插槽，身份与访问后独立加载，仅接收 signal、epoch、pushLayer、invalidateSelf。
- [X] T046 [US2] 在 apps/web/src/features/custom-properties/ValueEditor.tsx 按 T039 共用测试向量做原文校验与范围提示，不经浮点，说明清空只影响本项，保存失败保留原始输入，冲突重读前不得覆盖。确认后 invalidateSelf，简介与值双向失效但不刷新编辑中基线，不扩展表、术语或成员写入口。
- [ ] T047 [US2] 待预约，运行 services/bff/tests/integration/test_custom_properties_values.py 和 tests/e2e/custom-properties.spec.ts 的 US2，核验 SC-002/003/004/006/007/008。提交通过的最小实现，再重构 apps/web/src/features/custom-properties/ValueEditor.tsx 的校验和展示分离并复测。

**检查点** 九组输入三通过六拒绝，异字段必要时重读重填后全部保留。不能证明 G4 的字段不得签收写能力。

## Phase 5 US3 独立提供创建表单所需的属性定义（P1）

**目标与独立测试** 无设置管理权、无表单服务、无 050 时，以受信会话与本人委托的 Type.ViewBasic对术语和术语库分别验证有定义、成功为空、拒绝、失败八组。033 消费结果另验。

### 先提交红测

- [X] T048 [P] [US3] 在 services/bff/tests/unit/test_custom_properties_creation.py 测目标白名单、同名跨类、含点完整键、未知类型、错误数组、空数组、拒绝与 404 不降级为空，以两份预置快照改变一类显示名后重读，断言完整引用键、原类型与另一类不变，不要求测试主体写权，不读表单和管理接口。
- [X] T049 [P] [US3] 在 services/bff/tests/integration/test_custom_properties_creation.py 编写两类别四结果真实契约测试，验证仅持 Type.ViewBasic 且无管理、创建写权和表单权仍能读取，无会话 401、仅有表单权但定义拒绝 403、权限未确认不返回数据，失权无泄露，未调用写路径。待 T048–T049 汇合后确认预期失败并提交红测。

### 实现与验证

- [X] T050 [US3] 在 services/bff/src/contexture_bff/app/custom_properties.py 定义创建投影。「仅返回类别与定义数组。无管理动作、版本标记或表单必填标记。」必传 target 与 items，target 仅 glossary、glossaryTerm，复用 T012 原类型、完整键、显示信息和 supported。
- [X] T051 [US3] 在 services/bff/src/contexture_bff/adapters/om_custom_properties.py 限定 GET /metadata/types/name/{target}/customProperties，只有合法 200 数组可判空，403 拒绝，404 依赖异常，畸形报 502，读取不可用报 503。
- [X] T052 [US3] 在 services/bff/src/contexture_bff/app/custom_properties.py 仅由受信 WebContext 与 session_row 确定身份，目标只取枚举，由 OM 定义接口按本人委托核 Type.ViewBasic，拒绝及未知均不返回定义，不接受自报资格，不依赖 personal、033 页面、创建写权、定义写权或表单。在 services/bff/src/contexture_bff/api/custom_properties.py 暴露 GET /creation/{target}，复测 services/bff/tests/contract/test_custom_properties_creation.py，无创建抽屉。
- [ ] T053 [US3] 待预约，单独运行 services/bff/tests/integration/test_custom_properties_creation.py，SC-005 八组可辨且跨类误配为零，提交通过的实现，再重构 services/bff/src/contexture_bff/app/custom_properties.py 定义投影复用并回归本故事，跨故事回归由 T054 执行。

**检查点** 049 独立读路径可单验。033 联合结果另记，050 配置管理暂缓。

## Phase 6 横向验证与交付

- [X] T054 [P] 按 specs/049-custom-properties/quickstart.md §2 跑 ts-api 检查、BFF 单元和契约、Web 测试与构建、make lint，复核 contracts/openapi/bff.yaml 六操作与 FastAPI 一致，回归 042 委托、Persona、领域、WriteOutcome 和 006 原路径。
- [X] T055 [P] 按 specs/049-custom-properties/prototype/index.html 和 specs/phase2-prototypes/batch-1/review.html 对照 tests/e2e/custom-properties.spec.ts 和 tests/e2e/custom-properties-edit.spec.ts 的桌面与 390px 布局、键盘、焦点、Esc、加载、失败、禁写、冲突和返回断言，测试只引用夹具，禁止评审栏、示例数值和模拟首次失败进入产品。缺口先补红测再修复。
- [ ] T056 待预约，按 specs/049-custom-properties/quickstart.md §3 与 045 串行跑 tests/e2e/custom-properties.spec.ts 两视口及真实集成，四类公共身份按菜单、直达、返回、撤权、退出重登核验。复验 SC-007 七场景与跨窗口真正并发、审批及结果不明，核对旧历史和在途数据不泄露。
- [ ] T057 待预约，按 specs/049-custom-properties/quickstart.md 执行 make test、Web/UI test:coverage、`make coverage-check DIFF_BASE="$(git merge-base HEAD main)"`（按实际 PR 目标分支核对基点）和完整 CI，审核变更行覆盖率 ≥80%、非空收集、未跳过真实依赖及红绿重构历史，失败阻止合并。

- [ ] T058 已按第七轮要求提前交付只读验收单，待 T057 全部自动化验证结束后补全 specs/049-custom-properties/acceptance.md。逐项记录隔离数据准备、预计用时、可复制命令、步骤和预期、US 与 FR/SC、G1–G5、版本来源、自动化结果与覆盖率、脱敏证据、偏差及已知限制、环境阻塞原因和处理方式，预留日期、验收人、结果与问题记录。明确仅 Create 新增能力缺口，不把禁写当通过。
- [ ] T059 共享只读手验已登记。待核联合 PR 自动验证、版本、原型证据及独立评审，未开放专项解除阻断后另约指定版本并补充 specs/049-custom-properties/acceptance.md，问题先提交失败测试、修复复验，在第一批联合 PR 中单列本特性评审结论，全部通过后才可非 squash 合并。

### 033 后续联合回归（独立排期）

- [ ] T060 待 033 就绪另行预约，按 specs/049-custom-properties/spec.md US3 场景 4–5 与 033 联验其独立核权读取 OM 启用表单，formFields 缺失或 [] 回退非空 requiredFields，非空现行项优先含选填，两者空与无表单分开。按类别和完整名匹配，核对提示、拒绝、失败、缺引用、不支持类型均不漏必填，按 specs/049-custom-properties/quickstart.md §4 单列联合证据与未决项，后续同步验收记录。

## B1-R2-049 离线证据与交接

- 8e9b96c 新增工厂、目录与编辑器测试，BFF 16 项失败，Web 13 项失败。0981522 与 e7ca135 分别转绿。5525cfc 的审计统计 4 项、宿主重绘及身份撤销 2 项失败，775a295 修复，3194a4c 分离校验。fbdacb5 补齐宿主直达、三类定义禁写、条件写信号及只读预约脚本。T011、T022、T036 的宿主与编辑场景还见 apps/web/src/__tests__/custom-properties-{host,editors}.test.tsx。T021 分页和三类读写权限组合还见 services/bff/tests/unit/test_custom_properties_common.py 和相应 contract 测试。
- 049 BFF 单元与契约加 test_om_client_conditional.py、test_om_client_rules.py、test_settings_domain_scope.py 共 204 项通过。定向覆盖统计在补测前为 370/385 条语句。049 Web 与 045 的 batch、SettingsHost 共 53 项通过，属性目录行覆盖 214/226。另跑真实宿主直达 3 项通过。均为内存依赖，不代表全套或变更行覆盖。Web tsc、ts-api 专项类型、ESLint、Prettier、Ruff 通过，定向 Pyright 0 错误、42 警告。独立 E2E tsc 缺 Node 全局类型，未安装外部依赖。Playwright 离线收集 26 项，未执行。
- 045 组合点可从 contexture_bff.app.custom_properties 导入 build_custom_properties(om, *, member_visibility=None)，将结果赋给 Services.custom_properties。未注入时沿用 shell.om 和 deps.settings_access，缺少依赖或审计拒绝。045 负责最终装配复核，T016 保留。049 继续导出 CustomPropertiesSection 和 MyCustomPropertyValuesSection。注册宿主不传写适配器，测试单独注入，真实 BFF 不发 revision、不暴露写能力。
- T019–T020 的读取、禁写、拒绝、冲突与超时已有审计及脱敏关联统计，耗时范围为 PropertyReader 调用。未发生真实写后读回，readback_ms 为 null。T033、T046 的离线控件已完成，待验证实际读回、跨区域失效与简介联动。空 202 无实体即使公共结果给出 completed 也不能判定保存成功。保留 G1–G5、仅 Create 阻断、T057 全套验证及手验。未修改或跳过 006 空白建议词既有失败。T060 独立预约，不阻塞 049 读取交接。

## B1-R3-049 离线复核

以 214d645 为基线，按[第二轮集成与任务审核](../Phase2-第一批第二轮集成与任务审核.md)推进。本轮勾选 T005、T006、T016、T019、T020、T046，累计 34/60。契约用例以测试替身注入应用结果，编辑器用例仅在测试中提供写回调。真实分区不装配写入，BFF 继续禁写。

| 提交顺序 | 离线证据 |
| --- | --- |
| 99ce93a → a989bac | 7 项失败后编辑器 33 项通过。冲突、待审批和未确认时，从 Esc、遮罩或取消退出均重读。零值清空用 null，列表重排后按大小写敏感的原键定位，保留点号、斜杠和波浪号。 |
| 11d1219 → 5277a1a | 契约 34 项与版本 2 项失败，补齐比对和读回后连同逐请求核权共 37 项通过。三类定义及本人值覆盖旧稿、结果不明和待决。测试使用公共审计，统计核对见 unit/test_custom_properties_audit.py 与 contract/test_custom_properties_values.py。 |
| 9065bd2 → 209e491 | 9 项失败后相关 45 项通过。使用 EntityTag.belongs_to 确认签发客户端和同一请求，拒绝错实体。读回检查相邻超限整数、嵌套布尔值、空对象、缺失投影、文本内部空格和最后项移除。 |
| b8d20ab → 07caaa2 | 三类权限依据断言失败后，14 项审计通过。按类别记录 ViewCustomFields，目标记录 Type UUID。两页目录只记次数和耗时，读回时记录实际耗时，无读回保持 null。 |
| 8f37f42、f04dfc0 → 053f1ea | 提取读取统计与结果一致性检查。补测发现已确认的 409 和 412 映射失败，修复后 43 项通过，普通 409 不误判。真实宿主重聚焦保留原基线，值确认后重读资料，反向刷新由 045 JointSections.test.tsx 验证。 |

- T016 使用共同基线的 main.py 路由及逐请求 deps.settings_access，未动共享装配。无服务注入时连续请求重新检查本人，已删除和字段明确拒绝均不返回原内容。049 不依赖管理入口读取本人值。T046 仅指界面和宿主回调验证，现场写入与联验仍归 T042–T044、T047。
- T012–T014 已有内部基线摘要、UUID 版本读取、旧稿判定和结果确认函数。未开放向客户端签发可写 revision，未走真实条件写、原子提交与读回，不勾选。T033 待关联创建读取失效验证。T001、G1–G5、仅 Create 覆盖风险及其他写入路径仍阻断。T060 的 033 既有表单联验独立排期。
- 最终 049 BFF 单元和契约 184 项通过，按 BFF 源目录采集后筛选三个模块，覆盖 437/461 条语句。含公共条件及领域规则的前轮回归 254 项通过。Web 049 和 045 的 JointSections、SettingsHost、batch 共 74 项通过，049 覆盖 227/236 行。新增反向刷新后单跑 host 文件 4 项通过，其中 3 项与前一组重复。
- 按 git diff -U0 214d645 的新增行与 coverage JSON、Vitest lcov 可执行行相交，BFF 77/86，Web 19/20，共 96/106（90.57%）。仅为本轮定向证据，不替代 T057。Ruff、ESLint、Prettier、Web tsc 通过，定向 Pyright 0 错误、47 警告。
- 本轮未运行现场、集群、完整 CI、负责人手验或 006 全套回归。上轮 E2E 缺 Node 类型的限制仍在。T054–T059 继续待办。

## B1-R4-049 离线复核

按[第三轮审核](../Phase2-第一批第三轮集成与功能可用性审核.md)从 c4f4f2a 开始。本轮勾选 T012、T037、T055，累计 37/60，仅对应投影、脚本编写与离线检查。真实写入、现场验证及手验均未批准。五个 Web 测试文件原已位于 apps/web/src/__tests__/，无待迁移文件。

| 范围 | 本地证据 |
| --- | --- |
| T012 内部投影 | 43f063b 的 7 项失败由 8d4c588 修复，0ce632a 重构后公共测试 56 项通过。Type 单体绑定类别、UUID、版本和含配置的全量定义，User 追加本人版本与完整扩展。定义读回按精确原键比较，允许顺序变化，配置、类型和邻项须保持。受限 roles 前缀和文本原值类型错配拒绝。仅在测试中使用核权基线，禁写响应不发 revision。 |
| T033 分区交接 | bdb0a45 的 9 项失败由 a55f291 修复。5e12e49 的 3 项失败由 1533cc5 修复。编辑器 45 项通过，权限与 unavailable 矛盾时按动作收紧，异常 revision 禁用。完成读回后测试适配器只对 user 触发 invalidateSelf，并以 invalidateDefinitions(category) 通知对应定义消费者。生产未挂写入及关联回调，尚待接入验证。 |
| T023、T037、T049 预约脚本 | 3a594ba 的 8 项失败由 5856d91 修复。73501e5 三组脚本首次收集因缺少驱动接口失败，a00de20 补齐接口和双副本判定。281b671 的 7 项重复读取审计失败由 63e2d82 修复。afd33aa 补充两类创建读取同会话撤权、授权未知 4 项通过。pytest -m cluster --collect-only 收集定义 12、本人 20、创建 12 项。按 quickstart §3 提供外部 cp049 后方可取证，收集失败不作产品红测。 |
| T024、T038、T055 浏览器 | b7a8f4b、2d0c9bd 分离只读与写入预约。对照单项和联合原型的属性分区、编辑弹窗、失败留稿、冲突重读与本人清空。1280 和 390 两视口检查键盘进入、加载、焦点、Esc、返回、禁写和旧稿。成员详情不挂值编辑，另一人独立上下文只读核验。Playwright 收集 26 条读取、26 条编辑，独立 tsc 与 ESLint 通过。未实际启动浏览器。 |

- 定向 BFF 297 项通过，包含 049、公共 OmClient、领域和 WriteOutcome。后续公共文件单测 56 项和失权 4 项另跑，存在重叠不累加。049 与 045 联合 Web 8 个文件 103 项通过。冻结锁离线安装、生成客户端一致性检查、Web 构建、定向 Ruff 和 Prettier 通过。
- 以 git diff -U0 c4f4f2a 的生产变更行与 coverage JSON 和 Vitest V8 lcov 行号相交，BFF 41/41、Web 8/8。多行表达式中工具没有单列的行不计入分母。不能替代 T057 的 PR 全量门禁。
- T054 交叉复跑通过 295 项，范围为 049 单元和契约、042 shell 契约与 Persona 单元、006 浏览和搜索契约，包含六操作与 FastAPI 对照。此前沙箱中 006 suggestions 在 Starlette TestClient 跨线程等待挂起，已停止本树对应进程，用同一组内存夹具在沙箱外加超时复跑。未运行完整随机生成契约，未调整空白关键词断言。Web 全套 74 文件 560 项通过，独立 pnpm lint 通过。
- make lint 改用工作树 UV_CACHE_DIR、禁同步与版本检查，主仓解释器按本树 PYTHONPATH 解析。Ruff 检查与格式通过，Pyright 全库 2 错误、1031 警告。services/bff/tests/contract/test_members_api.py:324、362 访问 members.session_row 触发 reportPrivateImportUsage，services/bff/src/contexture_bff/api/members.py:23 从 deps 导入该符号。两份文件均与 c4f4f2a 相同，交 047 与主协调复核。本区未修改跨区文件或规则，T054 不勾选。
- T013、T014、T029、T030、T043、T044 保留阻断。真实生产只读，条件写只在测试目录。T001 待 ADR 裁定，禁止覆盖式新增、借权和缺根追加。T023 待核对真实搜索清除的 OM 次数。T024、T038、T049 的现场产品红测仍待专用窗口，T028、T034、T042、T047、T053、T056–T059 未验。T060 与 033 另约，不以 050 交付为前提。

## B1-R5-049 离线证据与交接

按[第五轮分工](../Phase2-第一批第四轮集成与第五轮分工.md)与追加授权，本轮增加 T013、T014、T023、T024、T033、T038、T049，累计 44/60。前两项只交付封闭的内部校验与传输，T033 是编辑器与宿主交接。T023、T024、T038、T049 只核销脚本编写与离线红测，实际执行和现场产品失败证据分别属于 T028、T034、T042、T047、T053、T056。未装配生产写适配器，不签发可写基线。

| 任务 | 提交与验证 |
| --- | --- |
| T013 | 471794f → 72f8b7a，18 项失败后修复，连同公共条件写 33 项通过。Type 编辑、追加与 User 值三条准入独立且为空。仅内存测试放行 test /id，按请求生成弱版本，核对会话、Persona、领域、错误签发方、跨对象及单次委托。 |
| T014 | 3f2a4ac → 2a215a8，28 项失败后 46 项通过。02e78ba → 2050085，7 项失败后 126 项通过。按原键重核权限、定义与版本，再判断相同值。普通拒绝与条件冲突分开审计。确认要求独立读回、版本前进与邻项无损，不明结果不重放。 |
| T033、T024、T038 | 8c22404 → 970c3f2，2 项失败后编辑器 50 项通过。4d8e64e 的 045 宿主 5 项通过。定义读回前不失效，完成后调用对应类别失效回调，用户类另失效本人资料，返回资料后重取本人和扩展。创建端无缓存的读取保持独立，033 未实测。延续 8e9b96c、99ce93a 的离线失败场景，515cf9a、9db861b 补齐两视口三路径取消、失败重试、撤权、冲突和七组交错，含超限邻项和九组整数。 |
| T023、T037、T049 | 延续 73501e5 驱动收集红测。7e278ef → d3ad678、c2c9d49 → e10b88b、280148d → 54ca7f9、2053a31 → ff65df4 分别复现 6、3、4、3 项失败。28 项夹具自测通过。请求钩子直接核对类别、权限及本人 extension 次数，搜索操作现场 DOM。仅 Create 不发 OM 写，缺根、大小写同名和空数组只读判定，拒绝跨类别预约及遮罩原值。 |

**验证范围** 按 [quickstart §3](quickstart.md) 仅收集 47 项 cluster（定义 15、值 20、创建 12），Playwright chromium 86 项（只读 26、编辑 60）。均未实跑。专用 cp049 插件、隔离会话、审计证据和故障控制由现场提供，仓内没有这些设施，不接受预录结果。定向 Ruff 检查与格式 17 个 Python 文件、专项 ESLint、Prettier、E2E 严格 TypeScript 和 ts-api check 通过。离线契约解析 14 个引用、6 个操作。

**T054 本区回归** 使用本树 PYTHONPATH、锁文件依赖和共享重测锁。BFF 468 项通过，含 049 单元与六操作 FastAPI 契约、045 OmClient、领域、WriteOutcome、042 外壳与 Persona、006 浏览与搜索契约。联合 Web 定向 custom-properties、JointSections、batch、SettingsHost 共 8 文件 135 项通过，属性目录行覆盖 234/243。Web tsc 与 Vite 构建通过，保留 Vite 对公共配置原生加载的兼容警告。定向 Pyright 含 047 的 test_members_api.py，0 错误、79 警告（78 条未知类型、1 条弃用），第四轮两处错误未复现。

以 git diff -U0 9f492f5 的生产变更行与 coverage JSON 及 V8 lcov 的可执行行相交，BFF 84/87，Web 3/3，合计 87/90（96.67%）。未覆盖的是 app/custom_properties.py 第 402、410、447 行的拒绝分支。仅计覆盖工具独立列出的行，不替代 T057。

### T055 联审追加实跑（2026-12-19）

基于 07e1972 的本树构建，按 [quickstart §2](quickstart.md) 实际执行 tests/e2e/custom-properties.offline.mjs。补齐本机动态库、在允许浏览器进程通信的本地上下文使用 Chromium 156.0.8078.4。首次运行两视口通过，再补可见直达、入口焦点和 WebSocket 拦截后复跑通过。ESLint、Prettier 通过。核验文件 SHA-256 前 12 位为联合稿 e7298ff621ff、分项原型 b4d65213f4a7、构建入口 fe9fbbea93b0、属性 JS 289757e5f89a、属性 CSS c4199c2a5c3f。

- 390×844 和 1280×844 均运行两份原型，核对面板宽度、三类别切换、搜索与清除，打开新增弹窗后 Esc 取消。
- 两视口的构建版均核对隐藏入口、拒绝直达、未知重试、加载期间禁写、可见直达与菜单键盘进入、文本整数及枚举只读、搜索零追加请求、表拒绝、术语空态。无管理入口时本人值仍按独立授权展示，核对原文、零、枚举、未填、无法准确显示和超限整数原文，再以拒绝夹具重开资料确认不展示旧值。
- 每视口实际拦截 049 GET 共 7 次，其中 definitions/user 3 次、definitions/table 和 definitions/glossaryTerm 各 1 次、me/values 2 次。写尝试、外部请求及页面异常均为 0。未发现需修复的生产缺陷。仅追加 T055 证据，未改变 T054、T056 或其他现场任务状态。

### T054 第五轮联合核验（2026-12-19）

本树 HEAD f2b0e8f，bcbe651 相对该基线仅涉及 046 文档。按 quickstart §2、Makefile 的 lint 目标与 .github/workflows/ci.yml 核对主协调提供的 /tmp/b1r5.MbGTCk/results 及同目录最终日志。本次仅复核证据和静态契约，未重跑全量。T054 完成，累计 45/60。

| 要求 | 最终证据（下列日志退出码均为 0） |
| --- | --- |
| 客户端与接口 | tscheck 通过 openapi-typescript --check。本树静态比对 contracts/openapi/bff.yaml 与 services/bff/src/contexture_bff/api/custom_properties.py，定义 GET、POST、PATCH，本人值 GET、PATCH，创建读取 GET 的方法、路径和 6 个唯一 operationId 一致。沿用上文 468 项定向测试中的 FastAPI、会话与拒绝契约断言。 |
| BFF 单元、契约与兼容性 | bfffinal 1770 通过、28 未选、10 警告。结合前述定向回归，覆盖 042 委托、Persona、领域、WriteOutcome、006 浏览与搜索原路径及 049 本区。pycorefinal 56 通过，取代早期 pycore 非零结果。未选用例不计通过，真实依赖单列。 |
| Web 测试与构建 | web6 75 文件 651 项通过，build6 执行 tsc --noEmit 与 vite build 成功，tsc6 退出 0。ui5 4 文件 24 项通过，uibuild 成功。custom-properties-final 复验 390 与 1280 两视口的两份原型和禁写构建，每个视口 7 次属性 GET。 |
| make lint 等价步骤 | ruff6 检查通过，fmt6 核对 562 文件，pyright6 为 0 错误、1119 警告，lint6 的 ESLint 和 Prettier 通过。 |

联合覆盖率仅作参考。核对 web6cov/lcov.info 和 snapcov.json 包含 049，delta.json 只涉及两个其他模块。主协调按 main 汇报 Web 1691/1765、BFF 3053/3230，合计 94.97%，按 9f492f5 为 267/274。T057 仍需实际 PR 基点的完整覆盖率门禁、真实依赖和完整 CI。主树组件和补丁检查不替代本区现场证据，未据此认定镜像、离线交付、实际 CI 或手验通过。

### T001 管理写范围核定（2026-12-19）

依据 [负责人确认记录](om-parity.md#产品确认记录) 与 ADR-0003 补充 `2c3a274`，对照 [计划 G1–G4](plan.md) 完成架构范围核定，累计 46/60。下表引用既有离线脱敏证据，本次未执行实测或调整写入口。

| 路径 | 离线证据与剩余门禁 |
| --- | --- |
| 定义新增 | services/bff/tests/contract/test_custom_properties_definitions.py 第 68–80 行验证无 Create 返回 403，仅 Create 有效请求返回 503，上游只有 GET。T028 须分开核验仅 Create 和双权追加。禁止覆盖式新增，双权成功不能关闭仅 Create 的 SC-002 缺口。 |
| 定义编辑 | services/bff/tests/unit/test_custom_properties_conditional.py 的 test_recheck_existing 覆盖按类别拒绝、撤权和读回拒绝。EditAll 仅限已核准类别与字段。T028 仍需真实委托和 Type 条件写证据。 |
| 本人值 | 同组 value 用例及 280148d → 54ca7f9 的遮罩拒绝证据。T042 独立核实本人字段权限、User.extension 条件写与完整性，不能沿用定义或简介的结论。 |

### 第六轮离线工作与剩余条件（0991a13 起）

G1 架构范围已核准。按 plan.md 的 G2–G4 顺序，先用独立验证脚本取得上游证据，再实现对应生产写分支。浏览器默认不装配写操作，BFF 准入集为空。下表所有行仍未完成，46/60 不变。

| 任务 | 可离线部分与证据 | 仍须完成 |
| --- | --- | --- |
| T028 | Type 脚本核对预约范围、字段目录身份、空数组与缺根、撤权、回滚、显示名单改和双副本同名竞争。 | 隔离委托验证版本、条件落库、关系、缓存、回滚和已有引用。仅 Create 无安全路径，单列 SC-002 缺口，禁止 PUT。 |
| T029 | 受控条件适配默认拒绝。测试目录单独验证 test 原键后编辑、向已有数组追加。 | T028 对应路径通过后再实现生产 Type 补丁。缺根另证安全才可新增。 |
| T030 | 已核验授权与未知状态、精确原键、类型、全量重名、基线和相邻定义比较。追加目录绑定在独立脚本核验。 | T028 后将追加配置、field 身份和写后核验接入正式路径，逐类实测。 |
| T034 | 禁写版拒绝及双权编辑器脚本、契约和 Web 夹具就绪。 | 真实 US1 验证，含仅 Create 有效请求 503、零上游写。通过后再按任务重构复测。 |
| T042 | User 脚本覆盖撤权、双窗、末项清空、简介交错、普通写者、审批、未知结果、精度与回滚。 | 独立核实 User.extension 的条件原子性、版本、跨副本、事务、遮罩、邻项和审批。不能沿用简介结论。 |
| T043 | 单键转义及增改清空在验证脚本核对，正式适配禁写。 | 待 T042 后才可实现生产单键 PATCH，缺根须另证，不整份替换。 |
| T044 | GET/PATCH 契约、授权优先级、原键与遮罩、精度和无变化判定、结果确认及审计已离线核验。 | T042 后接通正式提交和重核读回，复验真实单项及末项清空。 |
| T047 | US2 请求、草稿、冲突、未确认及重读失效离线回归。 | 真实身份与 045 简介、047 详情联验，转绿后再重构复测。 |
| T053 | US3 两类八组及匿名、撤权脚本已收集。 | 真实委托核实分类隔离、八组结果并重构复验。 |
| T056 | 两视口离线对照及交错脚本具备。 | 与 045 串行复验四身份历史、退出、在途隔离及七场景真实并发和审批。 |
| T057 | 本轮定向回归、收集及变更覆盖见下。 | 集成方全量、真实依赖、实际 PR 基点覆盖率和完整 CI，审核非空收集及红绿历史。 |
| T058 | quickstart.md 已记录验证步骤及隔离条件。 | 只读手验单已交付，T057 后补全自动化及隔离证据。 |
| T059 | 已保留本地红绿提交和阻塞清单。 | 负责人手验已登记，待阻断解除、指定版本流水线及独立评审留档。 |
| T060 | 创建定义读取独立。quickstart.md §4 列出 033 匹配与缺失场景。 | 待 033 联验空数组兼容、现行优先、权限与必填完整性。050 暂缓，均非 049 独立交付前置。 |

#### 第六轮测试先行记录

| 红测 → 修复 | 复核重点 |
| --- | --- |
| 648c229 → 1991208 | 受信授权依据、空白版本、浏览器条件头、未经当前请求确认的写结果不得成功。 |
| ed3c14d → 93c0e3e → b8f5c3a | 生成客户端三种操作、保留草稿、未知结果和跨操作拒绝。按操作限制与请求适配分离。 |
| 35d05ab → f400998 | 追加字段引用漂移、共用客户端、普通写交错、审批与结果未知。 |
| 1ac0a8d → 48b1464 | 双副本同名竞争胜者精确读回、邻项类型、重复成功拒绝、只改显示名。 |
| 56002eb → 22edfc6 | 非数组导致渲染异常及误报两项红测。按正式契约 PropertyCatalog 和 MyPropertyValues 区分数组与单个限制，未知值只读，配置不可用禁新增和编辑。 |
| bd3eb46 → fcff264 | 预约操作与动作不匹配时零请求。传输返回与最终读回分开审计。 |
| b1c77cc → 0e01a85 | 两项权限复查红测。沿用 045 的权限未知 503 和明确拒绝 403。 |

**定向复核**（2026-12-19，锁文件依赖，重测串行）

- BFF 单元与契约 custom_properties、test_om_client_conditional、test_write_outcome 共 348 项通过。联合及本地 Pyright 均复现授权集合比较类型错误，e2bd8aa 将脚本和夹具统一为 frozenset，随后复跑受影响的 37 项通过，两个文件 Pyright 为 0 错误、14 警告，049 定向套件重跑为 0 错误、69 警告。变更文件 Ruff 和格式检查通过。
- 345bac2 补测原键清空、200 审批、202 未确认、401、403、422、503 和取消不重试。Vitest custom-properties 5 文件 89 项通过，属性目录行覆盖 258/267。Web tsc、ESLint、Prettier 与 Vite 构建通过，保留公共 Vite 配置兼容警告。断网 Chromium 在 390 和 1280 宽度核对联合原型、分项原型和禁写构建版，分类、搜索、拒绝、重试、只读与撤权均通过。
- 以 git diff -U0 0991a13 对本区生产增量与 V8 LCOV、Python coverage JSON 的可执行行取交集，Web 27/27，BFF 38/38，合计 65/65。此为分支定向数据，未执行全量 CI。cluster 只收集 52 项，具体夹具约束见 quickstart.md §3。未运行真实依赖、浏览器现场验收或任何部署。

### 第七轮首窗准备（9155e31 起）

- T034、T047、T053、T056 追加匿名边界验证。afb4ee4 的 14 项红测后，2566adb 的 15 项离线测试通过，含移除身份覆盖的 FastAPI 内存路由核验。三个测试文件 Ruff 通过，Pyright 0 错误、9 警告。
- 第七轮仅离线收集 cluster 58 项（独立匿名 6、依赖 cp049 插件 52），Playwright 86 项，单独筛选 HIDDEN 2 项。现场执行与恢复见 quickstart.md §3。该阶段只做准备。后续只读结果单列。

### 第七轮共享只读验证（2026-12-19）

- 9155e31 双账号本人值 GET 均 502。1b86889 的两项红测 → 0bf2085 在核权且用户定义明确为空后停止取扩展，原键不存在时拒绝旧稿。存在定义时缺投影仍拒绝。本人值契约 31 项通过，包含在本区 BFF 单元与契约 337 项内。生产变更可执行行 4/4，修复相关 Pyright 0 错误、31 警告，Ruff 与格式通过。
- 主协调部署 1d894e7 后，以 e9d58ab 独立共享只读脚本完成 T034、T047、T053、T056 中获准的部分。双账号每人 6 项 GET 均 200，本人值空态、定义分类、筛选恢复和退出通过。首轮本人值 502 及复验数据见[手验单](acceptance.md)。脚本通过 ESLint、Prettier 和未授权拒绝检查。无真实写入、拒绝写测试、故障或部署操作。
- T028–030、T042–044 的生产写门禁未解除。T034、T047、T053、T056 尚缺专用权限与数据矩阵、真实并发和审批，未执行 T057 完整 CI。依负责人第七轮指令提前提供 T058 的只读手验材料，完整验收仍待全量自动化，T059 负责人记录见文首。T060 仍单列。任务保持 46/60。

### 第八轮配色复核（2026-12-19，基线 a4170a7）

- 对照 specs/phase2-prototypes/batch-1/review.html 与主仓 test-results/phase2-batch1-colors-90c88cd.html。红测 1afcf57 以 Chromium 156.0.8078.4 的 getComputedStyle 复现每视口 65 处差异。原本选中和未选均为 #295bc0、底线宽度 0，搜索边框为 #dfe5ee。首次修复后两个视口的取消按钮悬停文字仍受宿主影响，纠正后提交 8754998。
- 生产仅修改 apps/web/src/features/custom-properties/properties.css。按 quickstart.md §2 重建 Web 并执行 tests/e2e/custom-properties.offline.mjs，390×844、1280×844 的样式差异均为 0。联合原型实测颜色，分项与联合原型保留分类、搜索、清除和 Esc 检查。构建版保留原先权限、只读、分类、本人值和撤权断言，每视口仍只有 7 次 049 GET。无写入、无外部请求、无页面异常。专项 ESLint、Prettier 和 git diff --check 通过。
- 本区独立使用 --b1-* 回退值，未合入 045 公共样式。错误色在 --ctx-danger 未定义时沿用项目 sources.css 的 #c0392b。禁用保存仅由离线脚本设定 DOM 状态核色，不作为真实保存验证。未访问现场，联合构建与全量回归交主协调，未调整任务完成状态。

## 依赖与并行示例

1. T001 与 T002 可并行，随后 T003 → T004 → T005–T007 → T008 → T009 → T010–T011 → T012–T018 → T019 → T020。共享契约、生成文件、main.py 按主协调顺序串行。045 负责公共条件写与容器，049 不改公共客户端。
2. 公共交付未到位可先进行独立逻辑和离线测试，受阻任务不勾选。公共阶段后 US1、US2、US3 无相互交付依赖。每组 [P] 表示前置完成后可在组内并行，跨组同文件必须串行，包括两个故事共享的 E2E 文件。BFF 三层和 Web 注册导出按故事排队。未通过门禁只交付安全读取与禁写，阻断的正向任务保持未勾选。
3. **US1 并行示例** 同时分派 T021、T022、T023、T024，汇合后 T025–T034。T028 必须早于写能力放行。
4. **US2 并行示例** 同时分派 T035、T036、T037、T038，汇合后 T039–T047。T042 独立于 Type 证据。
5. **US3 并行示例** 同时分派 T048 与 T049，随后 T050–T053，不等待新增解禁。三故事汇合后 T054 与 T055 → T056 → T057 → T058 → T059。T053 → T060 为单独分支，不作为 049 独验、全套回归、手验或合并前置，未执行时 SC-005 联合部分保持待验。

## 增量交付策略

首个 MVP 为 US1 三类定义维护。先验读取、搜索与权限，再按 G1–G3 逐路径放行，未证明安全新增时只能演示部分范围。US2 用既有定义独立验，US3 可先交独立读取。每个切片先确认预期失败并提交测试，故事绿测仅指本故事实际通过的用例，阻断项保留未通过状态，再提交最小实现，最后独立重构复测。契约红测按操作转绿，全套转绿前不合并。上游能力验证属于独立证据，不要求底座故意失败。真实测试编写可离线，真实依赖验证仍待授权预约。不得通过改 OM、扩权或新增存储规避限制。

## 追踪矩阵

T001–T004、T008–T009、T019–T020 和 T054–T059 横跨三故事，分别承担准入、公共契约、审计和工程验收。T060 仅对应 FR-012 与 SC-005 后续联合部分。

| 需求 | 成功标准 | 任务 |
| --- | --- | --- |
| FR-001、FR-002 | SC-002 | T011、T015–T018、T022、T027、T033、T045、T056 |
| FR-003、FR-004 | SC-001、SC-002、SC-007 | T005、T021–T034 |
| FR-005、FR-006 | SC-001、SC-004、SC-007 | T021、T024–T025、T028–T034 |
| FR-007、FR-008 | SC-002、SC-003、SC-006、SC-008 | T006、T035–T047 |
| FR-009、FR-010 | SC-002、SC-004、SC-007 | T010–T018、T022–T024、T033–T034、T036–T038、T045–T047、T055–T056 |
| FR-011、FR-012 | SC-005 | T007、T048–T053、T060 |
| FR-013 | SC-006 | T021–T023、T027、T032、T036–T037、T041–T044 |
| FR-014 | SC-007 | T010、T013–T014、T023–T024、T028–T030、T037–T038、T042–T044、T056 |
| FR-015 | SC-008 | T035–T037、T039–T043、T046–T047 |

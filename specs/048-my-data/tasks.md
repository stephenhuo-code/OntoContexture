# Tasks: 我的数据与关注

**分支** `048-my-data` · **方案** `a077d9c` · **规格** `9ddf4db` · **状态** 产品负责人验收通过，剩余技术验证按证据核收

2026-12-21，已完成 T061 中共享只读范围的[负责人手验登记](acceptance.md#验收记录)。独立 PR 评审、CI 和隔离验证仍按各自证据登记。见[第一批收尾核对](closeout.md)，16 项保持未勾。

依据 [规格](spec.md)、[计划](plan.md)、[研究](research.md)、[数据模型](data-model.md)、[浏览器契约](contracts/my-data.yaml)、[对接约定](contracts/integration.md)、[验证指南](quickstart.md) 和主仓 `specs/Phase2-第一批技术方案联审.md`。以下路径均相对项目根。新增文件为拟实施路径。三个故事均为 P1。

**执行规则** 先在本区增量合入正式契约，失败契约测试先于生成和实现。所有前期证据仅写入实施期 test-evidence.md。红灯须观察到预期业务断言失败，记录命令、原因并先提交测试。T008 生成客户端，此后仅契约变更时重复该流程。最小实现通过后提交绿灯，再独立重构并复测。缺陷同样先提交复现，保留历史，禁止 squash。所有真实依赖、真实身份、真实写入和部署态 E2E 均为**待预约**，仅在另行授权的隔离环境串行执行。预约前只写用例，使用离线单元、组件、契约测试证明红绿，真实结果保持未验。每个故事的原型对照均覆盖桌面与窄屏，示例数字不作夹具。

## Phase 1 · Setup 准备

- [X] T001 在 `specs/048-my-data/test-evidence.md` 建立 G1–G5 证据表，记录方案、规格、公共基线 741ff97、锁定 OM 69b4f421 及角色分工，对照 `specs/045-personal-settings/contracts/integration.md` 和 `specs/047-members/contracts/integration.md` 确认 045 基础接入点就绪及 047 共用夹具口径。缺接入点先阻断装配。 确认 045 公共审计、会话比较及混合域规则可用。按 R9 登记全局唯一、关系完整性与受信证明三项未证实能力，默认关闭受影响路径。
- [X] T002 [P] 在 `services/bff/tests/my_data_samples.py` 准备独立期望清单生成器，按 R1–R4、R7 覆盖 24 类、本人和团队同名异 ID、共同拥有、无组占位、撤权、删除、列继承、纯标签、无域页及 9,999/10,000/10,001 边界。与 047 共用同一 Group 的输入，不调用被测算法计算期望。
- [X] T003 [P] 在 `tests/e2e/helpers/my-data.ts` 定义用例引用、桌面与窄屏检查点及隔离数据清理约定，按 `specs/048-my-data/prototype/index.html` 和 `specs/phase2-prototypes/batch-1/review.html` 的 #assets 对照入口、两标签、统计、摘要、写反馈和切域。凭证和原型示例不得入库。

## Phase 2 · Foundational 共用门禁

- [X] T004 在 `contracts/openapi/bff.yaml` 按草案增量合入六个操作及 MyData*，重定位公共引用，逐操作指定 security 为 session 单选，拒绝根级 Bearer 备选。核对 operationId、权限错误、Error 与 WriteOutcome，保持 042/006 兼容，单独提交契约。各故事按下列顺序接通路由。
- [X] T005 [P] 在 `services/bff/tests/contract/test_my_data_schema.py` 分开编写六操作静态契约校验和 FastAPI 路由行为失败断言。静态组核对引用、session 单选、枚举与前缀/中断互斥。行为组分为 owned、summary、follow，分别对应 T023、T036、T051。
- [X] T006 [P] 在 `services/bff/tests/unit/test_my_data_access.py` 写 WebContext、仅 Bearer、伪造身份、跨租户、错把织境管理员当 OM 管理员、资格未知、字段失权与审计脱敏失败测试。 先断言 045 公共审计对读取、写入、拒绝和未知均记录受信主体、tenant_id、调用方、令牌来源、授权依据、实际目标范围和结果，凭据及证明不落日志。
- [X] T007 [P] 在 `apps/web/src/features/my-data/__tests__/scope.test.ts` 写访问范围键、请求取消、身份切换清理缓存、在途响应、提示与返回历史的失败测试。
- [X] T008 先按 T004 验证 T005 静态组通过，记录其行为组及 T006–T007 预期失败，先提交失败测试。在 `packages/ts-api/src/bff.d.ts` 通过 `pnpm --filter @contexture/ts-api generate` 重新生成，执行 `pnpm --filter @contexture/ts-api check`，冲突时从合并后的正式契约重生成。后续故事如契约变更须重走此顺序。
- [X] T009 在 `services/bff/src/contexture_bff/app/my_data.py` 定义“tenant_id、会话代次、主体、OM user UUID、0..n 个实际 team UUID、shell_scope、授权代次”，复用 WebContext、045 require_personal 和 042 本人委托，限定签名租户、有效会话、Web 角色及 OM 管理员或本人 ViewAll，拒绝不确定资格。
- [ ] T010 在 `services/bff/src/contexture_bff/api/my_data.py` 实现统一请求准入、无正文操作校验、同源防跨站、private/no-store 及 401/403/404/409/422/502/503/504 映射。先接入 045 公共审计，逐次记录受信主体、tenant_id、调用方及 Agent 身份（适用时）、令牌来源类别、授权依据、目标 ID 或查询范围与实际字段范围、动作、结果、时间和 trace_id。拒绝和未知同样记录，未认证主体标未知，禁记凭据、查询原文和证明。
- [X] T011 在 `apps/web/src/features/my-data/scope.ts` 以会话、租户、主体、授权、领域和归属代次隔离查询，绑定 045 signal/epoch，退出、换人、失权时终止读取并销毁旧状态。通过 T006–T007 后提交最小实现，提取公共守卫并回归。

**检查点** T005 静态组先绿，行为组独立执行。T027 只认拥有分组，T039 加入只读摘要及双标签，T054 提交绿灯前重跑全部行为组，T056 执行全套离线验证。任何阶段不得以局部结果宣称全套通过或跳过后续组。045 提供 SettingsHost、准入及恢复约定，公共 OmClient 扩展仅由 045 统筹。T005 分组随各故事转绿，全部通过前不可合并。

## Phase 3 · User Story 1 核对我和团队拥有的资产（P1，MVP）

**目标与独立测试** V1、V2、V4、V6。无需关注数据，按已知 ID 比较本人、团队与共同拥有资产、完整统计及切域前后状态。拥有页空值与真实零可区分。列摘要、纯标签筛选和关注联动在 US2、US3 补齐。

### 测试先行

- [X] T012 [P] [US1] 在 `services/bff/tests/contract/test_my_data_search.py` 写 POST /bff/v1/my-data/search（searchMyData）失败测试，覆盖两个 tab、页界、非法关键词与类型、注入身份、items 上限、more、overflow 三态、issues 及权限和上游错误。 覆盖 priorPrefix 缺失、漂移和 next/end/interrupted 互斥及 stopReason。
- [X] T013 [P] [US1] 在 `services/bff/tests/contract/test_my_data_stats.py` 写 GET /bff/v1/my-data/stats（getMyDataStats）失败测试，拒绝局部参数，校验三个必填字段、独立 null、负数拒绝、失权和超时。
- [X] T014 [P] [US1] 在 `services/bff/tests/unit/test_my_data_owned.py` 写归属、领域与统计失败测试，覆盖 nested 同一引用、同名错配、组织占位、成员读取失败、无域例外、零分片、缺桶、重复文档及超窗排序。 构造第 25/26、9,999/10,000 项重复、窗口外跨索引重复、相同排序值、插删及前缀不足。
- [X] T015 [P] [US1] 在 `apps/web/src/features/my-data/__tests__/MyDataPanel.test.tsx` 写菜单和 #assets、逐层 Esc、加载/配置/空/拒绝、后页失败、独立统计重试、旧请求及切域成功/失败/失权失败测试。 断言中断不显示末页或空集，保留可见有效页并从首页重查。
- [X] T016 [P] [US1] 在 `services/bff/tests/integration/test_my_data_owned.py` 编写真实委托与计数对账用例，验证本人、团队、角色交叉、全部/父/子域、授权差异及窗口外精确值，执行待预约。
- [X] T017 [P] [US1] 在 `tests/e2e/my-data-owned.spec.ts` 编写 V1、V2、V6 拥有页进入、返回、清域、切域和身份切换路径，执行待预约。

**红灯检查点** 汇合 T012–T017 后确认离线红灯并提交测试。

### 最小实现与复测

- [X] T018 [US1] 在 `services/bff/src/contexture_bff/api/my_data.py` 定义搜索及统计模型，约束“owned 或 following，去端空白，按 Unicode 码点最多 200，空为全部，类型限 006，页 1..400。固定 25 条”。total、table、database 必填，“三项分别为精确非负整数或 null”。 续页和对应摘要必须带 priorPrefix，首页禁传，限制 64 位小写十六进制。
- [X] T019 [US1] 在 `services/bff/src/contexture_bff/adapters/om_my_data.py` 从 loggedInUser 获取实际团队，识别 Organization 占位。区分无团队和未知。复用 006 转义与类型白名单，query_filter 合取未删除、可见性及本人或当前团队 type+UUID，禁止扩展祖先。按 R3 组合精确域与点前缀，纯 tag 豁免，混合仅 page 允许无域。
- [X] T020 [US1] 在 `services/bff/src/contexture_bff/adapters/om_my_data.py` 按 contracts/integration.md 连续分页约定先核全局唯一、授权、稳定补键，单次取至多 10,000 项前缀，验证分片、精确总数、键唯一和前缀摘要再切页。禁止裸 offset、重复跳行及估算 overflow。无证据时关闭受影响能力，返回 interrupted 和原因或按权限拒绝。
- [X] T021 [US1] 在 `services/bff/src/contexture_bff/adapters/om_my_data.py` 以 entityTypeCounts 查询全混合 23 个非列目标，排除局部筛选，检查超时、分片、权限一致与跨索引唯一性。缺桶按 R4 独立精确回查，无法证明的项返回 null，不用窗口或近似值。
- [X] T022 [US1] 在 `services/bff/src/contexture_bff/app/my_data.py` 组合授权、拥有检索与独立统计，处理关系未知、部分失败和不可证范围。仅向当前身份返回安全投影，未接入的关系不得伪造为空。
- [X] T023 [US1] 在 `services/bff/src/contexture_bff/api/my_data.py` 接通 searchMyData 和 getMyDataStats，仅提供 `services/bff/src/contexture_bff/main.py` 所需的 048 增量装配供主协调串行集成，复用现有会话和 OM 客户端。
- [X] T024 [US1] 在 `apps/web/src/features/my-data/MyDataPanel.tsx` 用生成客户端展示默认拥有列表、首选项、翻页及三卡。统计键排除搜索、类型、页和关注。区分“暂时无法核实”、零、部分失败与失权，保留后页失败前的有效行，超限按 FR-012 原文提示。 仅 next 传 prefix 为下一页 priorPrefix，end 显示正常终点。interrupted 解释重复、漂移、证据不足或同步中，禁止续页，重查从首页开始。
- [X] T025 [US1] 在 `apps/web/src/features/my-data/section.ts` 只导出 assets 分区适配器和 MyDataPanel，使用 045 的 SectionContext、remember/back/close、pushLayer 和焦点约定，未获准不预取。唯一由 045 在 App.tsx 注册注销，048 不改外壳、main.tsx 或 App.tsx。
- [X] T026 [US1] 在 `apps/web/src/features/my-data/MyDataPanel.tsx` 接入 045 applyDomain，仅传 tab、keyword、type。重载后核验会话、租户、身份、预期域及权限，消费一次意图、从首页重选。失败保留原状态，普通菜单和重放不得恢复。
- [X] T027 [US1] 对照 `specs/048-my-data/prototype/index.html` 的默认列表、统计、切域与异常，复跑 T005 owned、T006–T007 及 T012–T015 的拥有分组。先提交绿灯，再在 `services/bff/src/contexture_bff/adapters/om_my_data.py` 提取领域与计数共用谓词，回归后独立提交重构，在 `specs/048-my-data/test-evidence.md` 留证。

## Phase 4 · User Story 2 筛选资产并核对摘要（P1）

**目标与独立测试** V2–V4。以表、数据库、其他有依据类型及无描述项切换条件和摘要。用预置关注关系测试另一标签，无需写关注。两标签分别验证缩小条件后可命中原第 10,001 项，统计保持不变。

### 测试先行

- [X] T028 [P] [US2] 在 `services/bff/tests/contract/test_my_data_summary.py` 写 POST /bff/v1/my-data/summary（getMyDataSummary）失败测试，覆盖 search 与 asset 必填、UUID/FQN 错配、列父引用、权限、不可用字段、可写标志与上游异常。 验证非拥有表证明不可用时 canChangeFollow=false 及摘要前缀重验。
- [X] T029 [P] [US2] 在 `services/bff/tests/unit/test_my_data_summary.py` 写 24 类投影、截断与无能力、引号和同末段嵌套列、父改名、继承关注排除、纯 tag 和混合域失败测试。
- [X] T030 [P] [US2] 在 `apps/web/src/features/my-data/__tests__/AssetBrowser.test.tsx` 写空白、200/201 码点、组合筛选、切标签、乱序、清除、摘要重试及超窗提示失败测试。
- [X] T031 [P] [US2] 在 `services/bff/tests/integration/test_my_data_types.py` 逐 R7 行编写真实映射、检索、摘要、归属、关注读取正反例及领域测试，分别验证 047 同组结果与多列父表，执行待预约。
- [X] T032 [P] [US2] 在 `tests/e2e/my-data-filter.spec.ts` 编写双标签窗口、同末段列、筛选与统计独立及部分失败场景，执行待预约。

**红灯检查点** 汇合 T028–T032 后记录离线红灯并提交。

### 最小实现与复测

- [X] T033 [US2] 在 `services/bff/src/contexture_bff/api/my_data.py` 约束资产“entityType、id、fqn、name、可选 displayName”，name、id、fqn 非空，列为“tableColumn、完整列 FQN 作 id、父 table UUID”，非列仅用 OM UUID 且禁止 parentTableId。摘要含“一项资产、0..n 个领域、0..n 个可见 owner、可选 description”。
- [X] T034 [US2] 在 `services/bff/src/contexture_bff/adapters/om_my_data.py` 按 R7 区分 24 类检索、归属和关注证据。实现 following 的本人直接 UUID 过滤，按每次完整重读的 F 过滤表，非表按本人 followers，禁止使用会话待核列表替代，排除列与无依据类型，不要求拥有。区分 unsupported、unavailable 与真实空集，沿用同一窗口和域规则。
- [X] T035 [US2] 在 `services/bff/src/contexture_bff/adapters/om_my_data.py` 复用 006 按名摘要，校验类型、UUID、全名与父表完整路径。只投影可见字段，多 owner 按 type+id 保留，缺权限标 unavailable，不返回原始 HTML、联系方式或 followers。
- [X] T036 [US2] 在 `services/bff/src/contexture_bff/app/my_data.py` 重新核对 search 范围和选中引用，阻止旧页、越域与任意引用绕过。于 `services/bff/src/contexture_bff/api/my_data.py` 接通 getMyDataSummary，未核实写资格保持只读。 对照 priorPrefix 重新核验目标仍在该页。
- [X] T037 [US2] 在 `apps/web/src/features/my-data/AssetBrowser.tsx` 实现两标签、搜索资产、单类型、清除、页重置及全范围重新检索。切标签清条件和选择，超长清旧结果，纯 tag 提示统计口径，关注隐藏三卡。区分暂无记录、无匹配和能力不足。
- [X] T038 [US2] 在 `apps/web/src/features/my-data/AssetSummary.tsx` 展示名称、显示名、类型、领域、团队、个人负责人和描述，缺描述显示“暂无描述”。保留有效选择或选首项，空时清摘要，失败独立重试。通过 `apps/web/src/features/my-data/MyDataPanel.tsx` 接入列表与摘要，切域恢复两标签条件并丢弃过期响应。
- [X] T039 [US2] 对照 `specs/048-my-data/prototype/index.html` 的筛选、列摘要、只读及局部失败，复跑 T005 owned/summary、T012、T028–T030，提交绿灯。在 `apps/web/src/features/my-data/AssetBrowser.tsx` 提取统一重置逻辑，回归并独立提交重构，在 `specs/048-my-data/test-evidence.md` 记录差异。

## Phase 5 · User Story 3 管理我本人关注的表（P1）

**目标与独立测试** V5。两名同组用户各自完成找到表、关注、从关注取消、重进核对。预置非自有关注与非表关注，另一个人的关系和资产所有权不变。延迟时不重复写、不重复列、不恢复已取消项。

### 测试先行

- [ ] T040 [P] [US3] 在 `services/bff/tests/contract/test_my_data_follow_read.py` 写 GET /bff/v1/my-data/tables/{tableId}/follow（getMyDataFollow）失败测试，覆盖关系未知、同步三态、非 UUID、失权、越域及异常。 覆盖任意 UUID、过期、伪造、错绑、换人、缺证明和撤权均不泄露范围外关系，验证有据核对只读。
- [X] T041 [P] [US3] 在 `services/bff/tests/contract/test_my_data_follow_put.py` 写 PUT /bff/v1/my-data/tables/{tableId}/follow（followMyDataTable）失败测试，拒绝正文和代办，覆盖仅本人、ViewBasic、重复目标、审批和超时。
- [X] T042 [P] [US3] 在 `services/bff/tests/contract/test_my_data_follow_delete.py` 写 DELETE /bff/v1/my-data/tables/{tableId}/follow（unfollowMyDataTable）失败测试，覆盖本人无所有权但已关注、删错主体、重复取消、失权与未知回执。 未证实受信证明能力时必须拒绝非拥有表取消，禁止仅凭 ViewBasic 放行。
- [ ] T043 [P] [US3] 在 `services/bff/tests/unit/test_my_data_follow.py` 写写前核权、直接关系裁剪、超时已写/未写、变更后旧索引、过滤和分页前差异合并、权限收回及审计失败测试。 增加 F 缺失、裁剪、超限、取消后换副本和刷新丢失证明的正反用例。
- [X] T044 [P] [US3] 在 `apps/web/src/features/my-data/__tests__/TableFollow.test.tsx` 写双击互斥、非表禁写、审批提示、待核对、同步中、最后一项移除、重新进入与切人清理失败测试。 禁用时无非拥有表取消入口，刷新只按真实本人关系重取。
- [X] T045 [P] [US3] 在 `services/bff/tests/integration/test_my_data_follow.py` 编写真实 OM 两主体委托、本人直接关系与索引双向收敛、拒绝审计及夹具恢复测试，执行待预约。
- [X] T046 [P] [US3] 在 `tests/e2e/my-data-follow.spec.ts` 编写两用户独立闭环、非表 23 类和 047 只读、切标签后核对与统计不变路径，执行待预约。

**红灯检查点** 汇合 T040–T046 后确认离线红灯并提交。

### 最小实现与复测

- [X] T047 [US3] 在 `services/bff/src/contexture_bff/api/my_data.py` 定义表 UUID、关系和回执模型。“本人和非列资产之间至多一条关系”，列表 follow 限 following/absent/unknown/unsupported，following 为布尔或 null，indexStatus 限 synced/lagging/unknown，回执必含 outcome、relation。 声明可选 recheckProof 及仅 GET 的 X-My-Data-Recheck，不允许写路径接受证明。
- [ ] T048 [US3] 在 `services/bff/src/contexture_bff/adapters/om_my_data.py` 读取表 followers、owners、domains 并按 ID 独立查索引，必要时对照本人 follows。确证字段完整才认定未关注。用 042 委托 PUT followers 发送本人 UUID 的 JSON 字符串，DELETE 路径只带本人 UUID，禁止自动重发。
- [ ] T049 [US3] 在 `services/bff/src/contexture_bff/app/my_data.py` 重新验证范围、未删除、ViewBasic 与直接关系。仅表且资格明确开放 canChangeFollow。已满足目标且仍有范围依据时只读确认，写后仅 completed 且关系一致判生效。结果不明时只读复核，取消后按剩余查看权核对，禁止泄露摘要。 GET 仅当前拥有或直接关注，例外仅限按契约验证会话、租户、主体、域、表、用途和期限的受信只读证明，失败统一隐藏范围外对象。045 不代签，禁用 loginInstance、session_id、Cookie 或令牌签发。未证明受信能力时禁止非拥有者取消及超范围核对，保留 G4 阻塞。
- [ ] T050 [US3] 在 `services/bff/src/contexture_bff/adapters/om_my_data.py` 对 T034 的直接表集合 F 实施写后交叉核对。按表 ID 查未修正索引和本人实际关系，不能从 F 修正后的结果证明同步。F 缺失、被裁剪、过滤超限或证据冲突时中止相关分页，不伪造空集或补行。
- [ ] T051 [US3] 在 `services/bff/src/contexture_bff/api/my_data.py` 接通 getMyDataFollow、followMyDataTable、unfollowMyDataTable，禁止非表写入口。沿用 T010 全量公共审计字段记录每次读写、拒绝与未知，按 T005 对齐全部操作响应。
- [ ] T052 [US3] 在 `apps/web/src/features/my-data/TableFollow.tsx` 实现本人表按钮、按范围和表互斥、WriteOutcomeNotice、明确失败不翻转、未知禁重写及只读重新核对。已生效而索引滞后显示“关注变更已保存，列表同步中”，读失败保留提示直到一致。 仅在已批准能力下于会话内存短留核对证明，结束清除，禁止写入日志、持久缓存与恢复意图。
- [ ] T053 [US3] 在 `apps/web/src/features/my-data/MyDataPanel.tsx` 与 `apps/web/src/features/my-data/AssetSummary.tsx` 接入按钮、列表星标和核对状态。保留筛选，取消立即移除、重选或清空。跨标签保留已确认反馈，重进重读，失权或切人清除，不影响拥有统计。 刷新后重新核权和读取完整 F，证明丢失且已无当前范围时不发范围外 GET，不因行消失报成功。
- [ ] T054 [US3] 对照 `specs/048-my-data/prototype/index.html` 的关注、取消、同步与异常，复测 T005 全部行为组和 T040–T044，提交绿灯。在 `apps/web/src/features/my-data/TableFollow.tsx` 分离回执状态转换，回归并独立提交重构，在 `specs/048-my-data/test-evidence.md` 记录结果。

## Phase 6 · Polish 与跨故事验证

- [X] T055 在 `services/bff/tests/unit/test_my_data_access.py` 先补日志、指标和 trace 关联失败断言并提交，再于 `services/bff/src/contexture_bff/app/my_data.py` 补齐 OTel 分页、计数、授权、同步耗时与错误指标，验证结构化日志无原始关键词、凭证或高基数主体标签，绿灯后重构。
- [ ] T056 在 `specs/048-my-data/test-evidence.md` 按 `specs/048-my-data/quickstart.md` 记录离线单元、六操作契约、FastAPI 一致性、组件、生成校验、lint 与变更行覆盖率。核对 042/006 旧客户端、045 入口和 047 只读回归。覆盖率以实施前基线计算，新增修改行至少 80%。合并后重新生成客户端并 check，重跑 T005 全部组和 T006、T043、T055，确认六操作成功、拒绝与未知结果审计齐全且无敏感字段后才能开始真实验证。
- [ ] T057 待预约串行执行 `services/bff/tests/integration/test_my_data_owned.py`、`services/bff/tests/integration/test_my_data_types.py`，在 `specs/048-my-data/test-evidence.md` 逐项登记 G1–G3。两人三域两标签共 12 组，逐类验证 24 行并标无权限、缺能力、无样本和真实空。对账 9,999、10,000、10,001 的有序前缀、跨索引去重和完整统计，单项及全部不可核均不得误报。
- [ ] T058 待预约串行执行 `services/bff/tests/integration/test_my_data_follow.py` 和 `tests/e2e/my-data-owned.spec.ts`、`tests/e2e/my-data-filter.spec.ts`、`tests/e2e/my-data-follow.spec.ts`。在 `specs/048-my-data/test-evidence.md` 登记 G4 的两个闭环、两向索引延迟、两标签各三种切域结果、普通菜单、身份切换、审计链路与清理结果。
- [ ] T059 在 `specs/048-my-data/test-evidence.md` 逐场景记录桌面及窄屏与 `specs/048-my-data/prototype/index.html`、`specs/phase2-prototypes/batch-1/review.html` 的差异和证据。按 G5 核对自动化部分的真实依赖、性能分布、全量 CI、SBOM、许可漏洞扫描、红绿重构历史，汇总全部自动化验证命令、结果和阻塞。任何跳过或未证实能力保持阻塞，报告主协调，禁止提权、新建底座接口或伪成功。

- [ ] T060 仅在 T056–T059 全部自动化验证完成后单独编写 `specs/048-my-data/acceptance.md`。从测试证据整理前置条件、数据准备、预计用时、逐步操作、每步预期和故事/SC 对应关系、可复制命令、lint/test/覆盖率/E2E 结果、已知限制及环境阻塞原因和处理方式、验收日期/验收人/结果/问题栏。保证负责人无需读代码或另装工具即可独立执行。
- [ ] T061 在 `specs/048-my-data/acceptance.md` 核实自动化门禁与 PR 独立评审记录，全部通过后交负责人按文档手验。填写结果，失败项先提交复现再修复并重新验证，阻塞未清不得合并。

## Dependencies & Execution Order

`T001 → (T002 ∥ T003) → T004 → (T005 ∥ T006 ∥ T007) → T008–T011 → US1 → US2 → US3 → T055–T061`。

- 本批五路并行，公共基础优先。独立逻辑先按契约开发，045 提供基础接入点后再联接。047 的完成不阻塞 048 使用同组夹具，联合实测需双方就绪。仅主协调按 045→047→046→048→049 串行集成共享 OpenAPI、生成客户端及 main.py，各区提供本区路由增量，合并后重生成并校验。045 独占 Web 外壳、App.tsx 组合、047 可见性注入、公共 OM 条件写、目录和混合领域策略，048 只提供适配器、内部逻辑和领域用例。真实环境由主协调串行预约。
- US1 先提供拥有页和查询基础。US2 依赖 US1 入口与分页，补齐只读双标签和列摘要。US3 依赖 US2 的选中引用与关注读取。各故事仅依赖先前能力，不依赖上个故事的测试运行数据。接口共用文件按编号串行修改。
- 同一并行组只写各自文件，全部结束再提交红灯测试。实现按模型、适配与业务、入口、界面顺序推进。红灯、绿灯、重构分别保留提交和运行证据，真实用例按 T057–T058 预约验证，不以替身通过替代实测。

### Parallel Examples

|故事|同组并行示例|汇合点|
|---|---|---|
|US1|T012 搜索契约 ∥ T013 统计契约 ∥ T014 归属单元 ∥ T015 面板组件 ∥ T016 集成用例 ∥ T017 E2E 用例|T018 前|
|US2|T028 摘要契约 ∥ T029 投影单元 ∥ T030 筛选组件 ∥ T031 类型集成用例 ∥ T032 E2E 用例|T033 前|
|US3|T040 只读契约 ∥ T041 关注契约 ∥ T042 取消契约 ∥ T043 状态单元 ∥ T044 按钮组件 ∥ T045 集成用例 ∥ T046 E2E 用例|T047 前|

## 追溯矩阵

|规格|任务|成功标准与复验|
|---|---|---|
|FR-001|T003、T007、T011、T015、T017、T025、T027|SC-005，V1|
|FR-002|T004–T006、T009–T010、T015–T017、T022|SC-005，V1|
|FR-003|T002、T014、T016、T019、T021、T029、T031、T034、T057|SC-001、SC-006，V2|
|FR-004|T002、T014、T019、T022、T034、T043、T050|SC-001，V2/V5|
|FR-005|T012、T014、T018、T020、T029、T031–T035、T050、T057|SC-001、SC-002、SC-006，V2/V4|
|FR-006|T013–T016、T021–T024、T037、T057|SC-002，V2/V4|
|FR-007|T012、T018、T030、T032、T037–T039|SC-005，V3|
|FR-008|T002、T029、T031、T033–T035、T057|SC-003，V3|
|FR-009|T024、T028–T030、T033、T035–T038、T053|SC-003、SC-005，V3|
|FR-010|T028、T036、T040–T049、T051–T053、T058|SC-003、SC-004，V3/V5|
|FR-011|T040–T054、T058|SC-004、SC-006，V5|
|FR-012|T012–T015、T020–T024、T030、T037–T039、T052–T053|SC-001、SC-002、SC-005，V3/V4/V5|
|FR-013|T006、T009–T011、T022、T043、T045、T051、T055–T056、T058|SC-005，V1/V5|
|FR-014|T007、T011、T015、T017、T025–T026、T038、T058|SC-006，V6|
|共用门禁|T001、T008、T056–T061|SC-001 至 SC-006，V1–V6|

## Implementation Strategy

**MVP** 完成 T001–T027，演示本人和当前团队拥有范围、去重、完整统计、浏览上限与切域恢复，仅验拥有页读路径。后续故事共用契约尚未全部接通，禁止据此发布完整特性。

**增量交付** T039 后以预置关系独立验证筛选、两标签只读及摘要，T054 后验证本人表关注闭环。T055–T061 完成跨故事回归和放行审查。出现授权、索引或精确性缺口时按计划 G1–G5 停止相应验收，记录影响和待决事项。

## 第六轮逐项拆分（0991a13）

本表按第五轮遗留 ID 核对，复跑范围和提交见 [第六轮证据](test-evidence.md#第六轮--0991a13--关注操作的离线核验)。测试编写与真实委托分别计入对应任务，共用 PUT、DELETE 正反例位于 test_my_data_follow_flow.py，按方法参数化。

|ID|离线部分|剩余条件|
|---|---|---|
|T006|经 ASGI 与公共审计核实受信身份、资格、读取、成功写、拒绝、未知、取消和脱敏|测试编写完成，现场审计留 T056、T058|
|T010|同源、无正文、请求与响应会话复核、错误映射和公共审计覆盖实际路由|需 G4 生产委托与未知结果审计闭环|
|T040|当前范围 GET 三态、拒绝越域、无效证明、换人及换副本|无独立受信签发与核验能力，合法证明只读正例待定|
|T041|本人 PUT、ViewBasic、重复、拒绝代办、审批、超时已写及未写|契约测试完成，真实执行留 T058|
|T042|本人 DELETE、重复取消、他人关系保留、失权、未知和非拥有拒绝|契约测试完成，真实执行留 T058|
|T043|写前核验、裁剪、集合超限、旧索引、前缀漂移、换副本失去范围、异常审计|无可验证的合法证明，无法比较持证与丢失后的例外路径|
|T048|适配层按已核实本人生成路径与正文，042 内存传输验证无重发|未将任何真实上游写入接入生产工厂|
|T049|有权表复核、重复目标只读、提交后重取范围并核对、拒绝非拥有者取消|待 ViewBasic、完整 F、条件写和取消后受信复核实证|
|T050|原始索引独立查 ID，完整 F 在过滤分页前生效，缺失冲突不报成功|待生产完整性、预算与两向延迟实证|
|T051|三个关注操作经同一 API、身份及审计，生产拒写|待安全委托装配与真实审计|
|T052|表按钮互斥、审批、同步、未知只读核对、失权清理|待批准证明能力和生命周期核实，当前无证明留存|
|T053|生成客户端、列表回退、过滤保留、切标签恢复提示和撤权清理|待真实完整 F、重进及证明丢失后核权联验|
|T054|按原型复核回执和重读转换、跨标签及撤权，既有 e0d4e74 分离状态转换|T040、T043 合法证明分组尚不完整|
|T056|本区契约、单元、组件、静态检查、覆盖率和既有联合证据|待本轮联合套件和真实写结果审计，禁止提前放行|
|T057|已编写两人三域窗口及逐类型脚本|待授权 G1–G3 样本、真实映射和完整计数对账|
|T058|已编写两人闭环、索引延迟、清理和六组切域脚本|待 G4 批准、隔离窗口、真实审计与恢复|
|T059|断网双宽度对照、红绿历史及局部覆盖率|待真实场景、性能、全量 CI、SBOM、许可和漏洞检查|
|T060|第六轮仅在 quickstart 和证据文档中准备，第七轮已提前出具只读文档|完整验收仍缺 T056–T059 证据|
|T061|保留手验入口条件|负责人手验已登记，T060 和独立评审按各自证据核收|

## 第七轮 · 共享只读窗口

- T056、T057、T059 的增量见 [现场核验](test-evidence.md)。9155e31 初始读失败。351cf88 在全部领域下通过两账号拥有混合、分页、表与列抽样摘要、表集合和部分统计检查。T057 缺其余类型的独立样本、拒绝主体、三域和大窗口，T059 缺完整性能与交付检查，T056 缺联合门禁和真实委托审计。90c88cd 已补核两个演示账号的真实面板、数据库零和关注空态。阶段结果不能替代专用集成测试。
- T010、T040、T043、T048–T054、T058 保留第六轮所列写入、受信证明及现场要求。仅补充无域只读能力，不引入签发能力，不把空态验证当作真实写后收敛。
- 按第七轮负责人要求提前提供 [只读验收记录](acceptance.md)，供核实已部署的只读子集。该安排更新了第六轮 T060 的文档准备时点。T060、T061 的正式完成条件不变，未发出整体放行结论。

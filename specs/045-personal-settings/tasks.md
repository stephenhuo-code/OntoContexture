# Tasks · 045 个人中心与设置

**输入** [规格](spec.md)、[方案](plan.md)、[数据模型](data-model.md)、[调研](research.md)、[接入协议](contracts/integration.md)、[接口草案](contracts/settings.yaml)、[验证指南](quickstart.md)。按主仓 `specs/Phase2-第一批技术方案联审.md` 调度。全部五个故事均为 P1。当前仅安排任务，实施和真实验证尚未授权。

## 格式与路径

路径相对仓库根。编号为推荐执行顺序，P 仅允许在所列并行组内分文件并行。US 标签对应规格故事。每阶段先按正式契约写测试，运行并确认因目标行为缺失失败，**先提交红测，再提交最小实现，复验通过后单独重构**。不得用缺环境、缺依赖或跳过测试充当红测或通过。真实验证统一待预约，未验证的写路径保持禁用。失败修复同样先提交复现测试。保留提交历史。

## Phase 1 · Setup

- [ ] T001 核对 `.specify/feature.json`、实际工作树和分支、`.specify/memory/constitution.md`、方案提交 525d5cc 及 `specs/045-personal-settings/quickstart.md` 的工具与依赖版本，确认仅在实施授权后初始化锁定依赖。
- [ ] T002 对照 `specs/phase2-prototypes/batch-1/review.html`、`specs/phase2-prototypes/batch-1/review.md`、`specs/045-personal-settings/prototype/index.html` 和 `specs/045-personal-settings/om-parity.md` 核实 741ff97 联合基线，按五个故事列出视觉、文案、权限、焦点与错误状态检查点，排除评审工具和示例值。
- [ ] T003 对照 `specs/045-personal-settings/contracts/integration.md` 和 047 工作树的 `specs/047-members/contracts/integration.md` 核定注册、用户及团队分权和详情接口。确认 042 会话、044 本人映射、046 游标和消歧分工，预约共享文件编辑窗口与后续真实验证时段。

## Phase 2 · Foundational

**前置门禁** 正式契约先行。T004 经评审才可 T005–T009。T010 等待红测提交，T011–T013 不得先于生成校验。

- [ ] T004 将 `specs/045-personal-settings/contracts/settings.yaml` 的四个操作逐项合入 `contracts/openapi/bff.yaml`，解析相对引用，复用 Ref、Error、WriteOutcome。逐操作显式限定 session，禁止继承根级 Bearer。为 042 PersonaRef 添加可选 fixedName、disambiguate，保留 id、fqn、name，回归 042/006 原路径、状态码和旧客户端。评审并单独提交契约。
- [ ] T005 [P] 在 `services/bff/tests/contract/test_settings_contract.py` 写红测，逐操作比对 OpenAPI 与 FastAPI 的路径、operationId、请求和响应、错误、纯 Bearer 401、冲突主体与跨站写拒绝，校验旧 PersonaRef 仍合法。
- [ ] T006 [P] 在 `services/bff/tests/unit/test_settings_access.py` 写红测，覆盖登录主体与 OM 用户映射不符、本人 ViewAll、OM 管理员、织境管理员、未知或失权、047 分权注入及未注入时默认拒绝。
- [ ] T007 [P] 在 `services/bff/tests/unit/test_om_client_conditional.py` 写红测，验证 request、request_write 和 WriteOutcome 兼容。不同投影下版本 1、1.25 分别生成 `W/"1.0"`、`W/"1.25"`。拒绝缺失、负值、非有限、布尔、字符串、越主体或越实体版本、任意头、星号及无条件重试。
- [ ] T008 [P] 在 `apps/web/src/shell/settings/registry.test.tsx` 写红测，验证八类 Target、互斥 initialTeamId 和 userId、重复注册与撤回、未注册不加载、个人值插槽无主体参数、epoch 与 AbortSignal 失效。
- [ ] T009 [P] 在 `services/bff/tests/integration/test_om_conditional.py` 编写 V7 真实依赖测试，区分预检 412 与条件入库零命中，覆盖版本变化、同时写入、失败回滚及审批延后。仅使用授权测试设施与公开接口，实跑待预约。
- [ ] T010 提交 T005–T009 后运行 `pnpm --filter @contexture/ts-api generate` 和 `pnpm --filter @contexture/ts-api check`，验证 `packages/ts-api/src/bff.d.ts` 新类型和旧调用兼容。按需在 `packages/ts-api/src/index.ts` 导出，冲突时以合并后契约重生成。
- [ ] T011 在 `services/bff/src/contexture_bff/adapters/om_client.py` 实现 request_versioned 和 request_write_if_match，EntityTag 仅绑定当次本人 GET 的类型、UUID、版本、response_etag、if_match。仅从受信数值按 OM 格式生成 `W/"<version>"`，强标签只作元数据。限定获准单体 PATCH，保持委托及写结果语义，412 转 om.precondition_failed，缺保护返回 503 om.conditional_write_unavailable。
- [ ] T012 在 `services/bff/src/contexture_bff/app/settings_access.py` 和 `services/bff/src/contexture_bff/adapters/om_settings.py` 实现 require_personal(ctx)、resolve_access(ctx) 与本人解析。沿用 `services/bff/src/contexture_bff/api/deps.py` 的会话和准入，每次核实本人委托，无个人权仍单算导航。047 规则经注入使用。身份请求不附加领域和 Persona，不建授权库。
- [ ] T013 在 `apps/web/src/shell/settings/index.ts`、`apps/web/src/shell/settings/registry.ts` 导出 Section、Target、SectionContext、registerSettingsSection 和 registerProfileExtension，限定实体 type 与 OM UUID，列按 006 例外。实现撤回和按需加载，复测基础模块并发布接入约定。路由红测随对应故事转绿，全部通过前不得宣称接口已交付。

## Phase 3 · US1 从当前工作进入设置并安全返回（P1，MVP）

**目标与独立测试** FR-001、FR-002、FR-003、FR-004、FR-005、FR-006、FR-007、FR-018、FR-021。按 V1、V2、V6 对带筛选和选择的 006 背景，用三种资格及四种管理员组合测试菜单、直达、返回和撤权。测试专用注册器可验证宿主，无相邻分区时生产不提供假页。SC-001、SC-002、SC-007、SC-008、SC-009、SC-010 的完整实测留到已接入时。

### 先提交失败测试

- [ ] T014 [P] [US1] 在 `services/bff/tests/contract/test_settings_access_contract.py` 验证 GET /bff/v1/settings/access（getSettingsAccess）无参数，personal、navigation、personas、members、memberUsers、memberTeams、properties、assets 必填且仅 visible、denied、unknown，禁止操作权、详情或名单。
- [ ] T015 [P] [US1] 在 `apps/web/src/shell/settings/SettingsHost.test.tsx` 覆盖八个锚点、未知目标、选择与编辑四种取消、Esc 顺序、遮罩不穿透、移动导航、直达换人、撤权重返、迟到响应及关闭恢复焦点。
- [ ] T016 [P] [US1] 在 `apps/web/src/shell/settings/domainResume.test.ts` 验证两个资产标签各自切域成功、失败、失权，另测同账号重新登录、跨标签注销、存储失败、重放和普通菜单切域不恢复。
- [ ] T017 [P] [US1] 在 `tests/e2e/settings-host.spec.ts` 写入口点击预算、四项背景恢复、键盘退出重试、双管理员预选、仅织境管理员无 ViewAll 直达其余七区受拒及导航读写分离用例，实跑待预约。

### 实现与复验

- [ ] T018 [US1] 在 `services/bff/src/contexture_bff/api/settings.py` 实现 access，强制 WebContext 加 session_row 和一致身份。按协议三态与或合成、unknown 不放行、no-store。于 `services/bff/src/contexture_bff/main.py` 追加依赖和路由，保留原装配，接入已有审计。
- [ ] T019 [US1] 在 `apps/web/src/shell/settings/history.ts` 建立 BrowseFrame 页内栈，replaceState 保留背景路径、查询与 history.state。显式入口清栈，未知设置目标回资料核权，不改其他合法锚点。返回仅恢复已核权的目标、标签、搜索、类型、页码、选中、焦点和滚动。
- [ ] T020 [US1] 在 `apps/web/src/shell/settings/SettingsHost.tsx`、`apps/web/src/shell/ShellLayout.tsx` 和 `apps/web/src/shell/shell.css` 挂载唯一宿主，保留 Outlet 和资产上下文。按联合稿实现账户、工作空间、功能分组、禁用 050、空组隐藏、当前位置、窄屏导航及无侧栏 assets。
- [ ] T021 [US1] 在 `apps/web/src/shell/settings/layers.tsx` 与 `apps/web/src/shell/settings/SettingsHost.tsx` 实现 pushLayer、焦点圈定与恢复，Esc 逐层消费，编辑阻断外层操作，取消、子关闭、子遮罩或 Esc 清稿，失败留稿。042 首选对话框只允许确认或稍后。
- [ ] T022 [US1] 在 `apps/web/src/auth/SessionProvider.tsx`、`apps/web/src/shell/settings/scope.ts` 按租户、主体、登录实例、视图代次和请求序号隔离缓存。401、换人、关闭、直达或失权清理对应状态、在途请求、提示和草稿，禁止旧结果回填。
- [ ] T023 [US1] 在 `apps/web/src/shell/UserMenu.tsx` 接入生成客户端，按原型排列资料头、领域、Persona、我的数据与关注、设置和退出，保留待办。支持键盘、子菜单、外部关闭及仅退出织境会话的失败重试，普通设置进偏好，仅导航可用时进导航。
- [ ] T024 [US1] 在 `apps/web/src/shell/PersonaNavEditor.tsx` 和 `apps/web/src/shell/settings/NavigationSection.tsx` 复用 042 独立编辑器，织境管理员单独准入，046 详情双管理员才预选。按本人 OM 目标读写权显隐、拒绝留稿、成功读回，不加载管理信息。
- [ ] T025 [US1] 在 `apps/web/src/shell/settings/domainResume.ts`、`apps/web/src/shell/DomainPicker.tsx` 与 `apps/web/src/shell/browser.ts` 复用 042 层级搜索、预选、未变禁用、应用和清除。成功重载一次性消费同标签页同登录实例与预期域的 tab、keyword、type，重核后从第一页重查，删除旧分页、选择、摘要。失败保留旧域与浏览状态，身份不明不恢复。
- [ ] T026 [US1] 在 `apps/web/src/App.tsx` 和 `apps/web/src/shell/settings/SettingsHost.tsx` 接入已交付的注册器与 openMember(userId)，允许团队定位及成员详情逐层返回。未注册不挂载或预取。运行 `apps/web/src/shell/settings/SettingsHost.test.tsx` 及 T014–T016、042/006 回归，转绿后重构宿主边界。

## Phase 4 · US2 核对个人资料并只修改简介（P1）

**目标与独立测试** FR-008、FR-009、FR-010、FR-011。按 V3、V7 检查登录姓名与首选名不同的用户、五组邮箱、七类编辑结果及两窗口冲突，核实 SC-003、SC-009。无需 049 编辑器即可验收简介，未证明原子保护前只能验证只读降级。

### 先提交失败测试

- [ ] T027 [P] [US2] 在 `services/bff/tests/contract/test_settings_profile_contract.py` 覆盖 GET /bff/v1/settings/profile（getSettingsProfile）及 PATCH /bff/v1/settings/profile/bio（updateSettingsBio），必填 originalDescription 可为 null 或字符串，description 仅字符串，额外键、目标和补丁拒绝。断言 200、202、401、403、409、422、502、503。
- [ ] T028 [P] [US2] 在 `services/bff/tests/unit/test_settings_profile.py` 覆盖身份错配、验证状态不明、已验证技术邮箱、未知简介、字段白名单、清空、过期基线、净化和读回失败，确保不泄露邮箱、不误报成功。
- [ ] T029 [P] [US2] 在 `apps/web/src/shell/settings/ProfileSection.test.tsx` 验证只读头、所属团队和领域、Persona、权限入口、插槽独立失败、纯文本多行、未改禁保存、四种取消、失败留稿与冲突重读。
- [ ] T030 [P] [US2] 在 `services/bff/tests/integration/test_settings_bio.py` 写真实本人委托的新增、修改、清空、同版本双写、旧稿覆盖、旧稿清空、扩展并发和失败回滚断言。校验无关字段和他人不变，实跑待预约。
- [ ] T031 [P] [US2] 在 `tests/e2e/settings-profile.spec.ts` 写双窗口和重登验证，冲突时保留输入、禁止直接覆盖，主动重读须提示放弃草稿。检查 049 扩展与简介分别保存和撤权清理，实跑待预约。

### 实现与复验

- [ ] T032 [US2] 在 `services/bff/src/contexture_bff/adapters/om_settings.py` 投影本人 core 和 affiliations。preferredName、contactEmail、description 各为字符串或 null，canEditDescription 为布尔值。仅 isEmailVerified 严格为 true 且排除技术地址时返回邮箱，contexture.local 忽略大小写，未知字段不推为空可写。
- [ ] T033 [US2] 在 `services/bff/src/contexture_bff/app/settings_profile.py` 核对本人、目标操作权和原文。仅构造 /description 的 add 或 replace，空值语义须验证。调用 T011 条件适配，门禁未通过拒写。过期原文和条件失败映射 409 settings.bio_conflict，无盲重试。
- [ ] T034 [US2] 在 `services/bff/src/contexture_bff/api/settings.py` 接入资料与简介操作，严格校验输入，completed 且独立读回一致才返回 200，pending_approval 或 in_progress 返回 202，结果不明或读回不符返回 502 settings.write_unconfirmed，错误脱敏并保留 trace_id。
- [ ] T035 [US2] 在 `apps/web/src/shell/settings/ProfileSection.tsx` 注册资料分区。展示登录身份、只读 OM 信息、团队与所属领域、持有与本人默认、权限链接。缺名显示“未设置”，邮箱不可展示时显示“未提供联系邮箱”。团队跳转仅传授权 UUID，049 值插槽置于身份与访问后。
- [ ] T036 [US2] 在 `apps/web/src/shell/settings/BioEditor.tsx` 实现“原文 originalDescription 保留 null 与空串差别，输入 description 为纯文本”。不裁剪、不截断、无原型长度上限，转义并保留换行。无变化、提交中及冲突态禁保存，清空与取消独立处理。
- [ ] T037 [US2] 在 `apps/web/src/shell/settings/ProfileSection.tsx` 和 `apps/web/src/shell/settings/BioEditor.tsx` 处理普通失败留稿重试、冲突主动重读、仅写权丧失禁提交、未确认重读与 WriteOutcomeNotice。成功后双向失效本人和扩展快照，不覆盖其他编辑草稿。
- [ ] T038 [US2] 复跑 `services/bff/tests/contract/test_settings_profile_contract.py` 与 T028–T029，转绿后重构投影和错误处理。按 `specs/045-personal-settings/quickstart.md` V7 待预约执行 T009、T030、T031，实证版本递增、条件入库、仅一方成功、失败回滚和延迟审批安全后方可开放对应写入，否则保留 503 和只读限制。

## Phase 5 · US3 理解本人权限来源（P1）

**目标与独立测试** FR-012、FR-013。按 V4 使用直接、团队、重叠来源和摘要失败夹具，独立直达权限页核实 SC-004、SC-011，无需成员管理或访问资产。

### 先提交失败测试

- [ ] T039 [P] [US3] 在 `services/bff/tests/contract/test_settings_permissions_contract.py` 验证 GET /bff/v1/settings/permissions（getSettingsPermissions）仅本人，membership、digest 都必填。“ready 的空数组为已知空，非 ready 仅 status”，后者仅 denied、failed、unconfigured，拒绝混入旧统计。
- [ ] T040 [P] [US3] 在 `services/bff/tests/unit/test_settings_permissions.py` 验证角色、策略、团队按 OM 摘要计数，规则沿来源累计，允许与拒绝重叠，团队直接策略角色可空。摘要缺字段时整块失效，不以零填充。
- [ ] T041 [P] [US3] 在 `apps/web/src/shell/settings/PermissionsSection.test.tsx` 覆盖两块独立加载、空数据、部分与完整失败、待配置、仅摘要撤权、外层失权、换人、重试及迟到回填。
- [ ] T042 [P] [US3] 在 `tests/e2e/settings-permissions.spec.ts` 写真实直接与继承来源、撤权、恢复和浏览返回测试，断言旧统计与受限关系残留为零，实跑待预约。

### 实现与复验

- [ ] T043 [US3] 在 `services/bff/src/contexture_bff/adapters/om_settings.py` 分别读取本人 teams、roles、inheritedRoles 和 /v1/permissions/debug/me。保留 source、teamPath 子到父、role、policies 和 ruleCount。各计数为非负整数，禁止反推资产权限、透传条件或拼装遗漏计数。
- [ ] T044 [US3] 在 `services/bff/src/contexture_bff/api/settings.py` 返回独立 Membership 与 PermissionDigest 结果，资格失败清全部，摘要拒绝区分临时失败，保留独立可读关系。禁用跨主体缓存并审计读取。
- [ ] T045 [US3] 在 `apps/web/src/shell/settings/PermissionsSection.tsx` 注册只读权限页，分路径展示直接、继承、策略、规则和两组操作，明确实际目标另核。刷新立即清旧摘要，部分失败只显示独立可用块，外层撤权清内容及历史。
- [ ] T046 [US3] 运行 `apps/web/src/shell/settings/PermissionsSection.test.tsx` 及 T039–T040，转绿后重构来源展示，复验资料入口和直接定位等价，T042 待预约。

## Phase 6 · US4 区分当前 Persona 与本人默认（P1）

**目标与独立测试** FR-014、FR-015、FR-016、FR-017、FR-018。使用现有 042 持有关系按 V5、V6 验证七类选择、同名项、系统值变动与切域，不要求创建 Persona。覆盖 SC-005、SC-007、SC-010、SC-011。

### 先提交失败测试

- [ ] T047 [P] [US4] 在 `services/bff/tests/contract/test_shell_contract.py` 补 042 PersonaRef 新旧形状与本人切换响应测试，name 保持展示含义，可选 fixedName、disambiguate 不丢失，原路径兼容。
- [ ] T048 [P] [US4] 在 `services/bff/tests/unit/test_settings_persona.py` 测直接与团队 UUID 并集、本人默认失效、系统值未知、由 A 切系统 B、系统变 A 后重登、离组、无法核实及保存失败不撤回有效当前项。
- [ ] T049 [P] [US4] 在 `apps/web/src/shell/settings/persona.test.tsx` 验证零项、唯一项、多项、首次稍后、等待、三类反馈和两重名选项。检查菜单、资料、导航及确认框同一 UUID 标签一致，不因过滤翻页改变。
- [ ] T050 [P] [US4] 在 `tests/e2e/settings-persona.spec.ts` 写重登、切域保留有效当前项、目标失效拒绝、默认变化及两项同名分别选择测试，含 042 独立入口无个人权反例，实跑待预约。

### 实现与复验

- [ ] T051 [US4] 在 `services/bff/src/contexture_bff/adapters/om_shell.py` 按 042 FR-031、FR-033、FR-036 复核持有、本人详情默认及最新系统值，初始化与切换失败不提交。默认等于系统或已失效均无有效本人默认，自动采用不写。与 046 串行合入其游标和判重结果，不另写分页。
- [ ] T052 [US4] 在 `services/bff/src/contexture_bff/api/shell.py` 保留有效会话选择和稍后规则，选择前再核权，仅读回目标仍持有且不同于已核实系统值才报保存。输出可选固定名与消歧标记，无完整授权集合不猜测。
- [ ] T053 [US4] 在 `apps/web/src/shell/ShellSessionProvider.tsx`、`apps/web/src/shell/PersonaPicker.tsx` 实现首次未选禁确认、稍后限本会话、切换不跳页不改权、导航等待和“已切换并保存为默认 Persona”“已切换”“已切换，默认 Persona 保存失败”三种反馈。
- [ ] T054 [US4] 在 `apps/web/src/shell/settings/PersonaLabel.tsx`、`apps/web/src/shell/UserMenu.tsx`、`apps/web/src/shell/settings/ProfileSection.tsx` 与 `apps/web/src/shell/PersonaNavEditor.tsx` 消费 046 重名规则。重复显示名并列固定名，相同只列一次，唯一时简洁，按 UUID 选取。仅织境管理员不借用管理目录。
- [ ] T055 [US4] 运行 `apps/web/src/shell/settings/persona.test.tsx` 及 T047–T048，转绿后重构选择逻辑，复验已设 A 改选系统 B 仅“已切换”，重登重算。系统改 A 后仅仍持有且读回 B 才默认 B。T050 与 046/047 重名联验待预约。

## Phase 7 · US5 设置紧凑侧栏（P1）

**目标与独立测试** FR-019、FR-020。按 V6 用同浏览器两用户、允许与禁止存储、850 和 851 像素验证 SC-006，不依赖其他工作空间分区。

### 先提交失败测试

- [ ] T056 [P] [US5] 在 `apps/web/src/shell/settings/compact.test.ts` 验证分用户和租户键、非法值与读取失败回常规、写入失败仅当前页生效、切换身份无串用。
- [ ] T057 [P] [US5] 在 `apps/web/src/shell/settings/PreferencesSection.test.tsx` 测唯一紧凑开关、临时展开、显式导航、模块初始化与断点互斥。
- [ ] T058 [P] [US5] 在 `tests/e2e/settings-preferences.spec.ts` 写双账号、切域、刷新和存储受限用例，断言每次保存失败均提示且双栏同时展开零次，实跑待预约。

### 实现与复验

- [ ] T059 [US5] 在 `apps/web/src/shell/settings/compact.ts` 实现“localStorage 按版本、租户、登录人分段编码键，仅保存布尔值”。读失败或非法值按常规初态，写失败仅本页生效并提示。
- [ ] T060 [US5] 在 `apps/web/src/shell/settings/PreferencesSection.tsx` 注册偏好页并连接 `apps/web/src/shell/useCollapse.ts`，即时应用开关。宽度 ≤850px 两栏初始仅图标，宽屏有二级时仅二级展开，无二级按偏好，临时开合不改存储。
- [ ] T061 [US5] 复跑 `apps/web/src/shell/settings/compact.test.ts` 与 T057，转绿后重构初始化和互斥处理，检查刷新、切模块和跨断点重算及原 042 显式导航，T058 待预约。

## Phase 8 · Polish 与联合验收

- [ ] T062 在 `tests/e2e/settings-integration.spec.ts` 和 `services/bff/tests/integration/test_settings_scope.py` 先提交跨区接入红测，覆盖跨身份缓存、重复注册、成员详情、扩展与简介互不覆盖、两种管理员和资产切域；真实部分待预约。
- [ ] T063 在 `services/bff/src/contexture_bff/main.py` 注入 047 用户和团队可见性判定，在 `apps/web/src/App.tsx` 逐项接入已交付的 046–049 注册器。验 MemberCandidateList、openMember、团队完整路径、048 无侧栏、049 本人插槽和共同注销，缺失分区继续关闭。复测 T062 后重构。
- [ ] T064 对照 `specs/phase2-prototypes/batch-1/review.html` 与 `specs/045-personal-settings/prototype/index.html` 复核菜单顺序、分组、点击预算、焦点、键盘、布局、反馈和权限显隐。差异先在 `apps/web/src/shell/settings/SettingsHost.test.tsx` 补失败断言，再按归属修正，禁止复用原型代码。
- [ ] T065 在 `services/bff/tests/contract/test_settings_contract.py` 回归合并后的四项操作、FastAPI、生成客户端及旧调用。核对 `services/bff/src/contexture_bff/audit.py` 记录授权依据、字段、结果和 trace_id，OTel 日志、指标、追踪不得含凭据、正文、邮箱或条件标签，发现差异先红测。
- [ ] T066 依据 `specs/045-personal-settings/quickstart.md` 运行生成校验、make lint、组件和补丁检查、Python 与 Web 单元和契约测试、Web 及 UI test:coverage。核查 CI 构建、SBOM、许可和漏洞扫描要求，失败先修复再复测。
- [ ] T067 待预约串行运行 `services/bff/tests/integration/test_om_conditional.py` 和 `services/bff/tests/integration/test_settings_bio.py`，与 046、049 分别确认简介、扩展值、成员关系、定义的升版、条件落库与回滚。不能证明跨记录默认、新增定义只增及唯一性时不得放开。保留失败证据，禁用不能替代验收。
- [ ] T068 待预约串行完成 `specs/045-personal-settings/quickstart.md` 的 make test、真实依赖集成、make coverage-check DIFF_BASE=219153a8b42bf65c5d83cf119ff91176bb07620f、make e2e 与 V1–V7。验证变更行 ≥80%，记录测试版本、管理员矩阵、重登、撤权与并发结果。
- [ ] T069 待预约联跑 `tests/e2e/settings-integration.spec.ts`，验证 046 移除直接成员仍保留团队来源，047 目录不缩小和组资产只读，048 两标签切域六例、普通域及子域排除前缀兄弟、纯标签、混合索引、无领域知识页、列继承不增统计，仅有权表可关注。10,000 条只限浏览，统计完整性未知不得报零。049 清空与整数零分开。
- [ ] T070 自动化验证结束后编写 `specs/045-personal-settings/acceptance.md`，列前提、夹具、时长、可复制步骤、每步预期、US 与 SC、实测版本及结果、未通过项和原因。交负责人手验并登记日期、验收人、发现与复验，核对独立 PR 评审记录、CI 全绿和保留红绿重构提交，未通过不得合并。

## 依赖与执行顺序

- T001–T003 → T004 → T005–T009 → T010–T013 → US1。T005–T009 的依赖点是测试编写、可执行红测与提交，真实实跑另行预约。集成测试须使用真实依赖，夹具仅用于单元、契约和宿主隔离检查。
- US1 → US2、US3、US4、US5 各自独立测试。US3 可直达，资料链接联验等 US2。US4 使用 042 独立测试，T054 在 T035 后接入资料，完整判重等待 046。US1 的资产恢复协议可先测，完整 SC-010 等 047、048。US5 不依赖业务分区。五故事汇合 → T062–T070。
- 对同一文件串行落地，尤其 `services/bff/src/contexture_bff/api/settings.py` 的 T018 → T034 → T044，`services/bff/src/contexture_bff/adapters/om_settings.py` 的 T012 → T032 → T043。早期只注册已有分区，账户各页在自己的实现任务完成时接入。正式契约、生成文件与组合点由主协调排期，冲突重生成。
- 045 提供基础门禁和宿主后，047、048、049 依约并行接入，046 分页可独立推进，候选与详情等 047。每次最多三个特性同时编码与测试，真实环境串行预约。046、049 管理写入另需 ADR-0003 第 5 节 边界核定。当前不许可进入实施、真实环境或部署。

## 各故事并行示例

各组仅并行编写独立测试文件，共用前置完成后启动，汇合提交红测再开始该阶段实现。真实实跑均不并行。

| 范围 | 可并行任务 | 独立产出 |
| --- | --- | --- |
| 基础 | T005、T006、T007、T008、T009 | 正式契约、身份、条件客户端、注册、存储竞争用例 |
| US1 | T014、T015、T016、T017 | 入口契约、宿主、恢复、入口端到端 |
| US2 | T027、T028、T029、T030、T031 | 资料契约、投影、编辑、条件写、两窗口 |
| US3 | T039、T040、T041、T042 | 权限契约、统计、部分失败、撤权 |
| US4 | T047、T048、T049、T050 | 兼容性、持有与默认、选择、重登 |
| US5 | T056、T057、T058 | 存储、布局、跨账号 |

## 交付策略

MVP 为 Phase 1–3 的安全入口、宿主、独立导航和返回协议，使用测试注册分区独立验收，不发布空壳。接入首个可用账户页后再做真实入口演示。按 US2 → US3 → US4 → US5 逐步增加可验范围，各增量复验既有行为。待预约的证据缺失时维持相应门禁并标明尚未通过，不能以先读后写、进程锁、升权、新增底座接口或虚假成功补足。

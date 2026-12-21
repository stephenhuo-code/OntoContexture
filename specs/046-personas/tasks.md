# Tasks: 046 Persona 管理

2026-12-21，产品负责人确认共享环境只读验收通过，已登记 [T069 只读手验结果](acceptance.md#负责人记录)。管理写入、导航保存、隔离验证和独立 PR 评审仍待核收。

[第一批收尾](closeout.md) 逐项列出 22 个未勾任务。下文各轮均为当时进度，当前只读签收不解除 G2/G3。

输入为 [规格及澄清](spec.md)、[方案](plan.md)、[数据模型](data-model.md)、[研究](research.md)、[OpenAPI](contracts/personas.yaml)、[接入约定](contracts/integration.md)、[验证指南](quickstart.md) 和主仓 `specs/Phase2-第一批技术方案联审.md`。已授权本地开发和离线测试，真实环境仍需另行授权，路径相对仓库根。新文件为拟建位置。

**执行规则** 每项生产变更先评审契约并提交失败测试，记录预期失败，再单独提交最小通过实现，最后在绿测下重构并复跑。缺陷先提交复现测试。每组 [P] 仅表示同组不同文件可并行，按编号串行合入共享文件。真实依赖、写能力证明和浏览器联验全部待预约，须获准后串行使用隔离环境。门禁未通过保持拒绝，挂起相应正向任务，继续独立工作，不得用禁写通过代替功能验收。

## B1-R2-046 离线进度

- 按共同基线 `fead068` 执行。045 独占 App、外壳、main.py 组合注册，046 使用现成装配。T011、T018、T061 通过本区定向测试核对。T014 使用 PersonaOM 子类及 test_persona_navigation.py 验证相同路径，保留共享 om_fake.py。T035 的组件联验分布在 PersonaForm.test.tsx、PersonasSection.test.tsx、DirectMembers.test.tsx。
- T025、T032、T035、T042、T046 完成的是组件及内存交互。没有启用浏览器管理写传输。G1–G3、候选状态通知、在线授权、变更后的全部活动投影重取及真实冲突仍须按原任务验证。T060 已核读回与失败分支，缺失 FQN 时 042 仍回退到 name，交 045 核对。见 [本轮证据](test-evidence.md#b1-r2-046--2026-12-18)。

### B1-R3-046 · 2026-12-18

- 基线 214d645。新增完成 T040 的直接集合与候选校验、T057 的编辑器离线回归，累计 29/69。排序复用 042 的 shell-nav-editor.test.tsx，与 navigation.test.tsx 同组复验。见[第三轮证据](test-evidence.md#b1-r3-046--2026-12-18)。
- T012 已验证读、代次隔离和注入式结果展示，生产写客户端未接入。T043 仍缺活动名单、候选全链路和真实持有重取。T045 仍缺受保护写入的服务端 409。T060 目录已拒绝缺失 FQN，单体定位由 045 处理。T062 未核实他人后续会话。G1–G3、实测和验收继续待办。

## B1-R4-046 · 2026-12-19

- 起点 c4f4f2a。新增完成 T062 的编辑器与后续会话离线复验，累计 30/69。T060 单体缺 FQN 已拒绝，空文档与错目标仍有三项红测，须由 045 修复，不能放行导航验收。见[本轮证据](test-evidence.md#b1-r4-046--2026-12-19)。
- T051 本人重判已导出，沿用 042 的同一实现，T052 重名与默认规则已验证，均已交接 045，尚未改动宿主。T043 只验证到详情作废、046 名单重读及重开候选。T010、T012、T020 未经许可的正向写、审计结果及可写能力未验。T026、T036、T048 测试已编写并离线收集，待双主体隔离夹具和真实依赖核验。G1–G3 仍关闭。
- 7 个 Web 测试文件迁入 __tests__，测试命令见 [quickstart](quickstart.md#第四轮离线复验)。历史证据的旧路径仅适用于当时基线。

## B1-R5-046 · 2026-12-19

- 基线 9f492f5。T016、T026、T027、T036、T037、T038、T048、T049、T058、T059 仅勾脚本编写，真实依赖与浏览器验收待预约。T058 单列文件，避免触发 042 的真实夹具钩子。T051 通过 045 隔离副本联验，T060 已在基线复跑。T065 断网 Chromium 双宽度通过。本轮新增 13 项，累计 43/69。逐项前置与缺口见[第五轮证据](test-evidence.md#第五轮逐项核验)。
- 2026-12-19 按 ADR-0003 补充修订 2c3a274 完成 [T002 四项 G1 核定](test-evidence.md#t002-管理写范围核定)。G2、G3 尚未实测，管理写入继续关闭。T043 活动投影仍需跨区复核。
- 5bde15b 合入 045 反馈修复后，T052 菜单、资料、首次选择和重登核验通过，累计 44/69。T066 仅完成定向契约与 CI 要求核对，见[补充证据](test-evidence.md#t052-与-t066-补充复验)。

## B1-R6-046 · 2026-12-19

- 0991a13 起，新增完成 T012 浏览器客户端与 T043 成员刷新组件接入，累计 47/69。045 宿主通过 1f6dbdc 隔离副本联验，未合并。每项离线成果与剩余条件见[第六轮逐项证据](test-evidence.md#b1-r6-046-离线分项复核)。
- G1 仅确认范围。T028、T039、T053 未实测，T030、T031、T041、T054 的受保护写服务尚未接通。浏览器生产放行列表为空，BFF 不允许管理写。T010、T020、T024、T034、T045、T064 尚缺获准路径的行为证据。
- T023、T033、T044、T055、T063 保留真实 V1–V6 联验。T066–T069 仍须联合检查、隔离实测、验收文档和负责人验收。

## Phase 1 · Setup

- [X] T001 在 specs/046-personas/test-evidence.md 建立仅用于测试的证据索引，核对分支指针、规格 ed6862a、方案 f3c1faf、联合稿 741ff97 与 specs/046-personas/prototype/index.html，按 V1–V7 登记夹具、预期、实测、阻塞、证据和红绿提交号。原型仅对照交互和状态。
- [x] T002 [P] 在 specs/046-personas/test-evidence.md 记录架构负责人依 docs/adr/0003-前端架构与管理端策略.md §5 对创建、编辑、成员及默认的逐项 G1 结论。越界先修订架构决定，未确认不实施相应写路径。
- [X] T003 [P] 在 services/bff/tests/persona_fixtures.py 准备授权身份矩阵、独立目录与关系夹具，按 045、047 的 contracts/integration.md 核对入口和用户引用形状，包含跨页同名、权限撤回和默认变化，禁止取原型示例值。

## Phase 2 · Foundational

- [X] T004 评审 specs/046-personas/contracts/personas.yaml 四路径七操作的增量，逐操作限定 session，复用 PersonaFailure、WriteOutcome 与统一错误，检查路径及命名冲突。045 负责 042 可选 fixedName、disambiguate，本区不直接修改公共文件。
- [X] T005 [P] 在 services/bff/tests/contract/test_personas_contract.py 先提交针对正式契约缺失增量的失败测试，覆盖七操作结构、operationId、UUID、必填、额外字段、session、错误及响应形状。运行时行为断言留到各故事先红后绿。
- [X] T006 [P] 在 services/bff/tests/unit/test_persona_access.py 提交 WebContext、本人委托、管理员交叉、权限未知、操作越权、审计脱敏、条件不可用和伪造请求头的失败测试。
- [X] T007 [P] 在 apps/web/src/features/personas/__tests__/api.test.ts 先提交客户端失败测试，覆盖换人、迟到响应、失效、审批、异步、读回不确定、拒绝及仅核实后提示成功。
- [X] T008 [P] 在 services/bff/tests/unit/test_persona_audit.py 先提交读、写、拒绝、校验失败及未知结果的 045 审计接入红测，断言主体、调用方、令牌来源类别、授权依据、目标范围、动作、结果、trace_id 完整且无凭据。
- [X] T009 本分支只将本区增量汇入 contracts/openapi/bff.yaml，在结构红测提交后按合并稿运行 pnpm --filter @contexture/ts-api generate 和 check，核对 packages/ts-api/src/bff.d.ts、兼容字段和结构测试转绿。分区可依草案隔离并行开发。
- [ ] T010 045 公共审计就绪后在 services/bff/src/contexture_bff/app/personas.py 实现本区授权、审计和结果处理。复用 require_personal(ctx)，每次核实 OM 管理员及目标动作，未知拒绝。读、写、前置拒绝均记录受信主体、调用方、令牌来源类别、授权依据、目标范围、动作、结果、trace_id，禁记凭据、标签、正文及名单。结果仅 completed、pending_approval、in_progress，核实状态仅 verified、unverified、deferred。
- [X] T011 在 services/bff/src/contexture_bff/api/personas.py 导出会话路由与严格校验依赖，保留静态 system-default 优先顺序，接入前置拒绝审计。本分支在 services/bff/src/contexture_bff/main.py 仅追加本区依赖与路由，主协调后续串行集成，047 可见性由 045 注入。未经核实的写能力返回 503 om.conditional_write_unavailable，禁止代理任意头或补丁。
- [X] T012 在 apps/web/src/features/personas/api.ts 实现已提交红测对应的客户端封装、身份与代次隔离、失效及 042 WriteOutcomeNotice，只有 completed 且 verified 才显示生效。复跑基础组转绿，再重构错误映射。

**检查点** 基础组只验契约结构、客户端、授权及公共审计接入。真实验证前读写与拒绝审计必须先红后绿，包含前置失败和脱敏。各故事先在自己的契约测试中逐操作核 FastAPI 与 OpenAPI、纯 Bearer 401、403、404、409、422、502/503/504 及成功响应，按适用行为提交失败测试，再实现并复跑本组及已有回归。未接入场景记录依赖，不能伪造响应、跳过失败或宣称全套通过。

## Phase 3 · US1 找到正确的 Persona（P1，MVP）

FR-001、FR-002、FR-003、FR-004、FR-014 → SC-001、SC-002、SC-004。独验 V1、V2，在五组身份与稳定四档规模下逐一比较授权 UUID，重复与遗漏均为零，重名可辨，直接计数不受继承影响。

### 失败测试

- [X] T013 [P] [US1] 在 services/bff/tests/contract/test_persona_reads.py 覆盖 listManagedPersonas、getManagedPersona 和 042 原名单响应，断言 limit 默认 20、范围 1–100、after 非空、失效 409、无 next 即结束、权限与成员投影隔离。覆盖空页和过滤页必填 canCreate、canCreateWithMembers，仅允许 false/false、true/false、true/true。
- [X] T014 [P] [US1] 在 services/bff/tests/om_fake.py 对普通 Persona 列表只认 after、忽略 offset，在 services/bff/tests/unit/test_shell_personas.py 先复现重复首批，再测 100/101/200/201、重复 ID、游标循环、总数矛盾、空中间页与中断重试。
- [X] T015 [P] [US1] 在 apps/web/src/features/personas/__tests__/PersonasSection.test.tsx 覆盖入口与直达、Q3 首页末页重名、固定名回退、跨页筛选、描述命中、清除搜索、空状态、返回焦点、身份变化及迟到响应。
- [X] T016 [P] [US1] 在 tests/e2e/persona-directory.spec.ts 编写 V1、V2 双入口与五身份场景，比较切域前后集合及首次选择、头像、个人和团队默认、成员引用、确认框的名称。跨区断言随对应分区可用后联验。

### 实现与复验

- [X] T017 [US1] 在 services/bff/src/contexture_bff/adapters/om_personas.py 实现本人 GET /personas 每批 100，复用 045 目录无领域策略与本人委托，混合搜索保留无域页面，不覆盖授权，沿 paging.after 至无后续。不靠短页或 total 停止，缺页或重复则标不完整。仅管理按需读 fields=users。
- [X] T018 [US1] 在 services/bff/src/contexture_bff/adapters/om_personas.py 导出独立授权的完整选择投影与判重函数，不取成员。交 045 接入 om_shell.py，保留 PersonaRef.name 展示语义并附兼容字段。用 services/bff/tests/unit/test_shell_personas.py 验证集成。
- [X] T019 [US1] 在 services/bff/src/contexture_bff/app/personas.py 按 type=persona 与 UUID 建模，name 固定，displayName、description 可空，systemDefault 来自 default。完整 users 按 user UUID 去重得 directCount，完整空集为 0，不确定为 null，禁用 userCount。先按可见全集计算 nameCollision，再按去首尾空白、英文不分大小写包含匹配三字段，固定名与 UUID 排序，重算查询和范围摘要验证页界。
- [ ] T020 [US1] 在 services/bff/src/contexture_bff/api/personas.py 接入两个管理 GET，返回管理页与详情。directMembers 未核实时为 null，已核实返回 047 UserRef，每页含空页按 G1/G2、本人权限和 047 候选资格返回两个创建信号，未知为假。详情分别计算 canEdit、canManageMembers 和可用基线，禁用未获权操作。
- [X] T021 [US1] 在 apps/web/src/features/personas/label.ts 导出 Q3 统一名称规则，映射 nameCollision 与 disambiguate，重名并列固定名，二者相同只列一次，禁止反推固定名。045 接入首次选择、头像与默认，047 接入成员引用。
- [X] T022 [US1] 在 apps/web/src/features/personas/PersonasSection.tsx 实现列表与详情，在 apps/web/src/features/personas/index.ts 导出 PersonasAdapter 与展示逻辑。由 045 注册、注销。保留固定名、筛选、滚动和焦点，区分未配置、空、无匹配、局部失败和无权，使用 signal、epoch、pushLayer 清理。
- [ ] T023 [US1] 复跑 T013–T016 已接入场景，在 services/bff/src/contexture_bff/adapters/om_personas.py 重构遍历与投影边界，按 specs/046-personas/quickstart.md V1、V2 预约真实集合核对及 042 回归，记录请求数、耗时、内存与尚待联验的引用。

## Phase 4 · US2 创建和维护职能说明（P1）

FR-005、FR-006、FR-007、FR-015 → SC-003、SC-007。独验 V3，以空目录和预置单体分别验证仅名称、带成员、编辑、清空、取消，重读非目标字段误改为零。

### 失败测试

- [ ] T024 [P] [US2] 在 services/bff/tests/contract/test_persona_edit.py 覆盖 createManagedPersona、editManagedPersona，拒绝额外字段、改名、缺基线、空编辑、重复用户、重复名称与非法字符，覆盖 128/129 字符边界及受理后未核实。
- [X] T025 [P] [US2] 在 apps/web/src/features/personas/__tests__/PersonaForm.test.tsx 验证新建跳详情、显示名回退、描述安全显示、清空与取消、重名冲突留稿、重复点击和读回失败不重发。测试两种创建权限独立收紧、拒绝与能力变化不丢选择。
- [X] T026 [P] [US2] 在 services/bff/tests/integration/test_persona_edit.py 编写真实 OM 能力测试，覆盖并发同名 POST、初始关系失败回滚、同版本资料竞争、审批后条件、编辑当前默认不误清其他项，比较前后版本及副作用。
- [X] T027 [P] [US2] 在 tests/e2e/persona-edit.spec.ts 编写 V3 场景，分别预置授权、拒绝和已有名称，重新进入比对名称、描述、直接关系、默认和取消前后状态。

### 实现与复验

- [ ] T028 [US2] 待预约按 T026 验证公开能力，在 specs/046-personas/test-evidence.md 分别登记 G1、G2 创建、带成员创建、资料 PATCH 及当前默认项副作用。未证明唯一性、条件落库或失败回滚的对应写入保持关闭。
- [X] T029 [US2] 在 services/bff/src/contexture_bff/api/personas.py 落实“创建按首尾去空白后 1–128 字符校验 name，拒绝双冒号、英文双引号、大于号和 U+0000 至 U+001F。显示名去首尾空白后最多 128 字符，空值回退到 name。”编辑省略字段保持原值，null 清空。必填 baseline 非空且至少一个修改字段。
- [ ] T030 [US2] 仅对已放行路径在 services/bff/src/contexture_bff/adapters/om_personas.py 实现 POST 一次提交可选 users UUID 数组及单体字段 PATCH。复用 045 request_versioned、request_write_if_match，同一受信 EntityTag 以数值版本生成 W/"<version>"，拒绝无版本、强标签回传、星号、跨实体和无条件重试。
- [ ] T031 [US2] 在 services/bff/src/contexture_bff/app/personas.py 校验会话、目标、版本与原值摘要，复核 047 候选，限制补丁为 displayName 和 description，条件失败转 409，独立读回核实。在 services/bff/src/contexture_bff/api/personas.py 接通创建、编辑并保留受限路径拒绝。
- [X] T032 [US2] 在 apps/web/src/features/personas/PersonaForm.tsx 实现可选 047 MemberCandidateList、只读固定名与说明表单，接入 apps/web/src/features/personas/PersonasSection.tsx。按 canCreate 和 canCreateWithMembers 控制提交和候选，未获准带成员不得静默丢弃选择。核实创建后才进入对应详情，失败保留有权输入，取消不写。
- [ ] T033 [US2] 在 apps/web/src/features/personas/PersonaForm.tsx 绿测后重构字段归一化，复跑 T024–T027，预约真实 V3，在 specs/046-personas/test-evidence.md 分项记录 047 接入、审批及仍被阻断的写路径。

## Phase 5 · US3 分配成员并核对来源（P1）

FR-004、FR-007、FR-008、FR-009、FR-015 → SC-004、SC-007。独验 V4，用仅直接、仅团队、重叠、均无四类用户核对两个详情入口，跨页保留未编辑关系，两种提交顺序均拒绝旧编辑。

### 失败测试

- [ ] T034 [P] [US3] 在 services/bff/tests/contract/test_persona_members.py 覆盖 changePersonaDirectMembers，校验 baseline、add、remove 必填且不允许额外属性，拒绝重复、交集、无变化、越权、失效用户和过期基线。
- [X] T035 [P] [US3] 在 apps/web/src/features/personas/__tests__/DirectMembers.test.tsx 验证 047 搜索换页、撤销勾选、隐藏成员、候选失败、继承提示、零直接人数、冲突重载和 openMember 返回焦点、变更后 047 活动引用重取与换人隔离。
- [X] T036 [P] [US3] 在 services/bff/tests/integration/test_persona_members.py 编写两管理员同一初读后交错增删的双顺序测试，含用户侧改分配、版本合并、当前默认、审批与中途失败，核对每次版本、完整关系和旧默认。
- [X] T037 [P] [US3] 在 tests/e2e/persona-members.spec.ts 编写 046 与 047 双入口 V4，对照姓名、登录名、简介、团队、直接及继承角色与 Persona、来源团队和不可见字段。验证目录与组资产无写入口。
- [X] T038 [P] [US3] 在 services/bff/tests/integration/test_persona_context_access.py 先写 043/044/047 离组专项测试。按 V4 交叉本人默认、系统回退、唯一团队和重叠来源，比较刷新、重登同步后持有、旧项切换、指定 /{id}/context 与 /me/context 实际授权。残留默认恢复失效目标访问时报告阻塞，禁止清默认绕过。

### 实现与复验

- [ ] T039 [US3] 待预约运行 T036 的底座能力探针，在 specs/046-personas/test-evidence.md 登记 G1、G2。所有关系写者均须推进可比较版本，条件到达存储且事务失败无残留。单靠读前比较、JSON Patch test 或重试均不放行。
- [X] T040 [US3] 在 services/bff/src/contexture_bff/app/personas.py 以完整直接基线 U 验证“要求 A、R 无重复且互斥，A 不属于 U，R 属于 U，至少一项变化。目标为 (U 去掉 R) 并入 A。”复用 047 本人范围复核有效、非 Bot、可见的已建档用户，不限建档来源，不调用自身 HTTP。
- [ ] T041 [US3] 通过 T039 后在 services/bff/src/contexture_bff/adapters/om_personas.py 对 /users 按完整目标集合执行 045 条件 PATCH，读回全部直接 UUID，未触碰关系和团队不变。在 services/bff/src/contexture_bff/api/personas.py 接通路由，拒绝不完整关系及过期名单，未通过保持禁写。
- [X] T042 [US3] 在 apps/web/src/features/personas/DirectMembers.tsx 接入 047 MemberCandidateList，使用“type=user，id，name，可选 displayName、fullyQualifiedName”的 UserRef，仅提交 type 与 UUID 增删键。跨页保留选择，移除前提示团队继承仍有效，409 只允许重读、核对和重新确认。
- [X] T043 [US3] 在 apps/web/src/features/personas/PersonasSection.tsx 接入成员区与 045 openMember(userId)，按 memberUsers 核权复用 047 MemberDetailDialog。核实成功后通知 047 失效并重取活动候选、名单和详情，未打开投影下次重取，刷新管理列表、详情并通知 045 重读当前持有，未确认不改计数。
- [ ] T044 [US3] 在 apps/web/src/features/personas/DirectMembers.tsx 绿测后重构选择状态，复跑 T034–T038，预约 V4 并在 specs/046-personas/test-evidence.md 记录双方交错证据、保留关系与重新确认结果。

## Phase 6 · US4 更换系统默认并辨别个人选择（P1）

FR-004、FR-009、FR-010、FR-011、FR-014、FR-015 → SC-005、SC-007。独验 V5，预置 A、B、C 及持有关系，对照当前项、有效个人默认与系统回退。正向目标为设置、替换、取消后默认数依次为 1、1、0，旧确认零生效。G3 当前阻塞正向写入。

### 失败测试

- [ ] T045 [P] [US4] 在 services/bff/tests/contract/test_persona_default.py 覆盖 getPersonaSystemDefault、changePersonaSystemDefault，current 仅完整空集为 null，canChange 必填。baseline 非空，expectedId、targetId 必填且均为 UUID 或 null，两值须不同。验证未知、多个默认、409 和能力关闭 503。
- [X] T046 [P] [US4] 在 apps/web/src/features/personas/__tests__/SystemDefault.test.tsx 先覆盖 defaults.ts 当前项、系统回退与切换结果展示，再编写 Q4 设置、替换、取消过期、从无到有、再次变化及读取失败测试。旧取消只能显示最新对象或未设置，不得变为设置、取消另一对象或自动重放。
- [X] T047 [P] [US4] 在 services/bff/tests/unit/test_persona_current.py 复现个人原为空或 A 再选系统 B、系统变动、失效持有、单项、多项、稍后、无项以及切换失败与仅保存失败。
- [X] T048 [P] [US4] 在 services/bff/tests/integration/test_persona_default.py 编写不同目标同时设置、替换与取消、已默认项资料或名单编辑交错、延迟审批及回滚测试，核对全量默认、版本和受影响的非目标关系。
- [X] T049 [P] [US4] 在 tests/e2e/persona-default.spec.ts 编写 V5，覆盖双管理员重确认、头像切换、045 本人资料、刷新与退出重登，分别验证门禁关闭与获准后的正向行为。

### 实现与复验

- [X] T050 [US4] 在 services/bff/src/contexture_bff/app/personas.py 校验默认集合基数 0 或 1、单体一致性及原默认摘要。在 services/bff/src/contexture_bff/api/personas.py 注册静态 GET、PUT，G3 未过返回 canChange=false 并阻止 PUT 触发上游写。
- [X] T051 [US4] 在 services/bff/src/contexture_bff/app/personas.py 导出本人持有与默认重判逻辑，交 045 接入 om_shell.py。以本人单体、直接与继承 UUID 并集重判，有效当前项优先，失效按有效非系统个人默认、唯一持有、多项待选、无项未设置处理。切换前重读，失去持有返回 409。
- [X] T052 [US4] 在 apps/web/src/features/personas/defaults.ts 导出当前项与默认展示规则，045 接入外壳及资料。成功选系统 B 仅提示“已切换”，个人默认“未设置”。系统变化后按本人最新记录恢复仍有效的 B，不凭旧选择恢复 A。读取、切换和仅保存失败分别提示。
- [ ] T053 [US4] 待预约按 T048 核定 G1、G3，在 specs/046-personas/test-evidence.md 记录 PersonaRepository.unsetExistingDefaultPersona 清旧值与跨记录条件证据。仅目标 ETag、进程锁、先读后写和补偿均不足。无公开原子能力时保持三种变更禁写，报告 SC-005 阻塞。
- [ ] T054 [US4] 仅 T053 通过后在 services/bff/src/contexture_bff/adapters/om_personas.py 和 services/bff/src/contexture_bff/app/personas.py 接入经验证的跨记录条件操作。targetId 为空只取消指定 expectedId，拒绝变化并重读最新状态，成功核实旧项、新项与全局唯一性，不增接口、锁库或提权。
- [ ] T055 [US4] 在 apps/web/src/features/personas/SystemDefault.tsx 和 apps/web/src/features/personas/PersonasSection.tsx 展示当前默认及能力状态，获准后接入含新旧名称和影响的确认框。409 重读，设置须重新确认，取消过期退出原确认。绿测后提炼状态转换，复跑 T045–T049，预约 V5 并分别登记只读及写入结果。

## Phase 7 · US5 为指定职能定制导航（P2）

FR-001、FR-003、FR-004、FR-012、FR-013、FR-014、FR-015 → SC-001、SC-002、SC-006、SC-007。独验 V6，预置末页 Persona 和含未知项的文档，从两入口核对定位、保存、拒绝与应用时机，其他 Persona 变化为零。

### 失败测试

- [X] T056 [P] [US5] 在 services/bff/tests/contract/test_persona_navigation.py 覆盖 042 GET /shell/personas、GET 与 PUT /shell/navigation/{personaId} 的完整 /bff/v1 路径、原认证和返回形状，验证本人文档授权、无文档、读取失败、拒绝及已写未核实。
- [X] T057 [P] [US5] 在 apps/web/src/features/personas/__tests__/navigation.test.tsx 测试末页预选、目标消失、中途失败、排序、更多移入移出、显隐、恢复默认和取消。空组、隐藏组、未知项不能抵消全隐藏。
- [X] T058 [P] [US5] 在独立的 tests/e2e/persona-navigation.spec.ts 增补 V6 两入口、无本人 ViewAll 的仅织境管理员、仅 OM 管理员、双管理员、普通用户、撤权和本人写权允许或拒绝场景。按 042 SC-004 断言菜单至切换不超过 3 次点击、切换后 2 秒内新侧栏可见。
- [X] T059 [P] [US5] 在 services/bff/tests/integration/test_persona_navigation.py 编写真实 docStore 读回验证，比较未知项、相对位置、其他字段和其他 Persona，核对审批与异步不提前生效。

### 实现与复验

- [X] T060 [US5] 在 specs/046-personas/contracts/integration.md 核对导航专项要求并交 045 接入 om_shell.py 与 api/shell.py。按真实 FQN 定位，仅明确不存在可创建，保留其他字段，拒绝全隐藏，复核织境管理员及本人目标读写权。用 services/bff/tests/contract/test_persona_navigation.py 核实 completed 后重新 GET，不以本地合并报成功。
- [X] T061 [US5] 在 apps/web/src/features/personas/PersonasSection.tsx 仅向双管理员提供 open({section:"navigation",personaId})。沿用 045 独立 navigation 注册，织境管理员无需本人 ViewAll 即可独立选择，不发个人资料和管理请求。
- [X] T062 [US5] 由 045 将完整授权 ID 预选和名称规则接入现有编辑器，046 用 apps/web/src/features/personas/__tests__/navigation.test.tsx 复验失效不回落首项、重名、排序及未知项、全隐藏提示“至少保留一个可见的导航项”。拒绝且仍有查看权时留稿，仅核实后更新本人当前侧栏，他人下次进入或切换生效。
- [ ] T063 [US5] 绿测后重构 tests/e2e/persona-navigation.spec.ts 共享断言，保留 tests/e2e/shell-navigation.spec.ts 单独复跑，复跑 T056–T059 和 T014，预约 V6，在 specs/046-personas/test-evidence.md 登记两入口权限、三页完整性、点击时延与读回证据。

## Phase 8 · Polish 与联合验收

FR-014、FR-015 → SC-007，回归 SC-001 至 SC-006。最终门禁不豁免任何未放行的正向场景。

- [ ] T064 [P] 在 services/bff/tests/contract/test_persona_outcomes.py 汇总 V7 各操作成功、拒绝、失败、待审批、处理中、超时和读回不一致。核对审计完整率 100%、无敏感字段、无重放或假成功。新增缺陷先提交失败测试再修复。
- [X] T065 [P] 在 tests/e2e/persona-directory.spec.ts 和 tests/e2e/personas.offline.mjs 补齐桌面与窄屏原型对照，按 specs/046-personas/prototype/index.html 和 specs/phase2-prototypes/batch-1/review.html 核查文案、未配置、局部失败、Esc、焦点、直达、撤权换人与旧请求隔离，断言取自夹具和规格。
- [ ] T066 依 specs/046-personas/quickstart.md 执行客户端 check、lint、Web build、单测、契约与覆盖率检查，核实新增修改行至少 80%、SBOM、许可、漏洞、组件与补丁检查。复核 contracts/openapi/bff.yaml 和 FastAPI 一致性以及 042 旧客户端兼容。
- [ ] T067 待预约串行执行 specs/046-personas/quickstart.md 真实 OM、Keycloak 集成及 make e2e，联验 045/046/047、043/044 离组上下文、042 选择和导航、V1–V7，按授权恢复隔离夹具，在 specs/046-personas/test-evidence.md 记录证据、失败与阻塞。真实依赖不以 mock 代替。
- [ ] T068 全部自动化验证完成后单独编写 specs/046-personas/acceptance.md，列前置条件、夹具准备、预计用时、可直接复制的命令、逐步操作及预期、故事与 SC 对应、lint、测试、覆盖率、E2E 实测和已知限制，预留日期、验收人、结果和问题。负责人无需读代码或额外工具。环境阻塞如实记录原因与处理，功能缺口不得归为环境原因。
- [ ] T069 依据 specs/046-personas/acceptance.md 组织负责人独立手验，登记日期、验收人、结果和问题，缺陷先红测修复再复验。取得独立 PR 评审记录，核对提交历史、许可、租户隔离和权限审计。CI 或门禁未过不得合并，禁止 squash。

## 依赖及执行顺序

- T001 → T002、T003 → T004 → T005–T008 → T009–T012 → US1。T002 可记录待定结论，未获批准只阻塞相应管理写。主协调按 045→047→046→048→049 串行集成公共 OpenAPI、生成客户端和 main.py，合并后重生成，各分区并行开发，045 独占 SettingsHost、入口、身份与 OmClient，046 不另建授权、目录、服务、持久库或底座接口。
- US1 → US2、US3、US4、US5。四个增量均可用独立预置对象验证，不以前一故事写成功造数据。US2 带成员与 US3 候选及详情需 047 接入，US1 目录分页可先验。US2、US3 复用同一 045 条件适配，US4 默认变更额外受 G3 限制。US5 只依赖 042、045 与 US1 选择契约，不等待默认写放行。
- 各故事先红测，再按模型、服务、路由、页面、重构和复验推进。能力探针仅验证公开契约，不能证明时挂起受限操作，保留失败或阻塞记录。共同文件按故事顺序排队。所有已接入故事 → T064、T065 → T066–T069。第一批五路并行，公共基础优先，重型检查使用 flock /tmp/onto-phase2-b1-heavy.lock 串行，真实验证逐项预约，不并发占用环境。

## 并行示例

| 故事 | 同一红测批次可分工的任务 |
| --- | --- |
| US1 | T013 接口、T014 游标、T015 组件、T016 浏览器 |
| US2 | T024 输入、T025 表单、T026 能力测试编写、T027 浏览器 |
| US3 | T034 增删、T035 多选、T036 竞争测试编写、T037 双入口、T038 离组专项 |
| US4 | T045 默认契约、T046 确认、T047 本人回退、T048 竞争测试编写、T049 重登 |
| US5 | T056 原路径、T057 编辑器、T058 入口、T059 文档测试编写 |

## 增量交付策略

仅按已接入故事核算阶段结果。US4 读取和拒绝可独验，G3 未过则 I1 仍为高风险，FR-010、SC-005、US4 正向和全套验收均阻塞。首个 MVP 为 T001–T023，交付受权只读列表、详情、完整分页与重名规则。先按 V1、V2 停点复验，再逐项接入 P1 资料、成员与默认，最后回归 P2 导航。首个增量只覆盖已接入展示面，跨区引用和写能力未证部分必须标明。完成标准以规格文字及真实验收为准。

### 第七轮共享站只读窗口（2026-12-19）

[实测记录](test-evidence.md#第七轮共享站只读实测)补充 T020、T023、T055、T067 的读取证据。按负责人要求提前提供 [手验说明](acceptance.md)，T068 等待全套自动化验证后更新。未执行专用夹具写入或手验，保持 47/69，未完成项逐项条件沿用第六轮记录。

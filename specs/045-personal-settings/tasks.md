# Tasks · 045 个人中心与设置

**输入** [规格](spec.md)、[方案](plan.md)、[数据模型](data-model.md)、[调研](research.md)、[接入协议](contracts/integration.md)、[接口草案](contracts/settings.yaml)、[验证指南](quickstart.md)。按主仓 `specs/Phase2-第一批技术方案联审.md` 调度。全部五个故事均为 P1。已授权五路并行实施，第七轮已授权共享只读冒烟，专项真实验证仍待预约。

2026-12-21，产品负责人确认 045 全部验收通过，已完成 T076 的[负责人手验登记](acceptance.md#手验登记)。独立 PR 评审、CI 和隔离验证按各自证据核收。
当前按共享只读范围随第一批提 PR。完整任务仍为 69/76。以下各轮进度和“待手验”等表述仅指当时，T075 已有验收文档，T076 已有手验登记。七项未结原因、职责与合并检查见[收尾清单](closeout.md)。


## 格式与路径

路径相对仓库根。编号为推荐执行顺序，P 仅允许在所列并行组内分文件并行。US 标签对应规格故事。各故事分别验证本增量，完整回归在收尾。真实依赖用例先提交测试并待预约，不以未执行代替红测。每阶段先按正式契约写测试，运行并确认因目标行为缺失失败，**先提交红测，再提交最小实现，复验通过后单独重构**。不得用缺环境、缺依赖或跳过测试充当红测或通过。隔离验证待预约，未验证的写路径保持禁用。失败修复同样先提交复现测试。保留提交历史。

## B1-R7-045 共享只读核查

2026-12-19 共享构建 `9155e31`。专用预检与独立共享冒烟、结果及负责人手验步骤见 [验收稿](acceptance.md)。两账号均完成登录退出，属性取值 502、我的数据检索 503，已转交协调。未放开写入，未执行隔离专项。T029、T038、T072–T074 仍缺完整证据，按负责人要求提前提供 T075 手验稿，自动化未结束，T076 未手验。保持 69/76。

复测 `1d894e7` 双账号本人属性恢复 200 空态、零告警。工程师成员列表 200，048 仍 503。管理员设置入口竞态已按 `51fbbc4` → `3c8d231` 修复，定向 92 例通过，随后已部署复验，详见验收稿。

构建 `351cf88`，共享脚本 `9eff364` 双账号复跑退出 0。管理员设置直达偏好，导航和 Persona 管理按身份显隐。成员、属性定义、本人属性、统计、默认检索和摘要均 200。未执行写入与隔离专项，整项进度不变。

## B1-R6-045 离线证据

基线 `0991a13`。本轮按整项口径新增 T068，共 69/76。本节记录第六轮当时状态，最新核收见收尾清单。复核方法、配置和 T074 脚本索引见 [验证指南](quickstart.md) 第六轮。

| 任务 | 已完成的离线部分 | 仍需核实 |
| --- | --- | --- |
| T029 | e868606 → 18b7870，独立与详情两入口拒绝未知结果，GET/PUT 拒绝显式非 page 文档。ae72add → 53f7349，复现并修复两入口名单、读取与保存共 6 个会话失效场景，补验保存后重读。 | OM 69b4f421 的 DocStoreResource.java 第 234–235 行允许持有人按名读，第 394–412 行 PATCH 走 patchInternal。读成功不能推断目标写权。042 未提供按目标预判创建和更新的能力字段及可靠终态查询。已识别的等待审批与后台任务只显示等待，不轮询猜测、不更新当前导航，真实生效后仍须重进验收。 |
| T038 | e868606 → 18b7870，核对目标 UUID、本人、EditDescription 或 EditAll、条件版本与原文。原文类型异常拒绝，OM 重定向不算成功。写后仅本人同目标、版本有效且推进、内容一致才确认。 | BIO_WRITE_VERIFIED 仍为 False。缺字段时不猜 add 语义，null、清空与新增待 V7 真实确认。事务安全、失败回滚和审批待核准。 |
| T068 | ca2a3f1 → 3c74430，受信上限生产装配。dc04028 → 1f6dbdc，宿主向 046 提供 refreshPersonas(signal)。046 已通知 047，宿主不重复通知。实组件内存写入验证三种结果。保留第五轮共同注册、团队路径、详情返回、048 面板、049 插槽和注销证据。 | 本项的本地组合已完成。没有设生产秒数，混合查询仍未核准，生产管理写保持原门禁。真实交叉验证归 T073、T074。 |
| T072 | 已编写条件写 4 例和简介 8 例，保留 12 例离线证据拒绝测试及并发夹具。 | 未获 settings045 外部隔离设施、同构建事务屏障、命中行数或锁内拒绝及回滚证据，未执行。 |
| T073 | 权限和身份 5 例、浏览器 17 例已编写，已有离线收集与定向覆盖。 | 缺隔离部署、实测授权和数据，未执行 make test、指定基线全套覆盖、make e2e 与 V1–V6。 |
| T074 | 已核对联合入口脚本和 046–049 专项脚本，将跨区场景、重叠证据和缺项列入验证指南。 | 待 T073 实测后核对同一构建、主体、领域与独立清单，尤其要区分模拟切域失败、真实失败及混合查询完整性。 |
| T075 | 整理脚本前置、顺序及逐项预期。 | 当时尚未生成。现已提前提供验收文档，仍待全套结果补录。 |
| T076 | 保留红绿提交与验收依赖。 | 当时未进行手验。现已登记负责人确认，仍待联合 PR 评审及 CI 核收。 |

本轮定向结果如下，所有网络依赖均使用内存替身，未运行真实依赖或全量套件。

- BFF 101 例通过，含 test_settings_batch、test_settings_profile、test_navigation_merge、test_write_outcome、test_settings_outbound、test_settings_contract 和 046 probe_navigation。BFF 配置及装配最初 13 项失败，修复后包含布尔值反例共 21 项通过。沙箱内 TestClient 挂起后已结束该进程，改用本地内存执行。Ruff 检查与格式通过。Pyright 首次未识别依赖，改用本树 .venv/pyrightconfig.json 指向已安装依赖并保持严格规则，变更文件 0 错、100 警告。
- Web 真实组件 MemberRefresh、NavigationEntrances、SettingsHost 最终 57/57 通过。ESLint、Prettier 与 Web tsc --noEmit 通过。早期 6 文件覆盖运行 107/109，MemberRefresh 两例因等候懒加载超时，按既有 JointSections 的 8 秒等待复跑通过，未删断言。另用 046 的 8f0bcb6 和本树宿主在临时源码副本运行 MemberRefresh 与 046 transport，13/13 通过。未合并或修改其他工作树。
- 以 tools.coverage_gate 的 changed_lines 和 check_diff 复算，Web 定向 lcov 的路径前缀为 apps/web，BFF 使用本轮 coverage JSON。相对 0991a13 的变更可执行行 Web 35/38，BFF 18/18，合计 53/56（94.64%）。只用于本轮离线复核。

## B1-R5-045 离线证据

基线 9f492f5。含最终联验新增完成 15 项，共 68/76。编写任务只登记脚本和离线检查，真实执行归 T072–T074。复跑步骤与隔离设施要求见 quickstart.md 第五轮。

| 任务 | 证据和边界 |
| --- | --- |
| T009、T035、T067 | 43bb46a → bf68d21，settings_lab 拒绝证据单测 12 例。三个真实依赖文件收集 17 例，未执行。跨区另有 registry、batch、分权和 settings-integration 用例。 |
| T022、T036、T047、T055、T063 | e9e71f1、ddeb56c，六个浏览器文件合计收集 17 例，独立严格类型检查通过。T022 的本地导航矩阵见 NavigationEntrances 及保留的 NavigationSection 七例。 |
| T027、T031 | 8ca7ac5 → 9f3f1b8，拦截旧请求的反馈、401 和回填。复验登录实例、真实分区注册与注销、团队进入成员逐层返回、失权、切域和 042/006 相关回归。 |
| T054、T058 | 8b37f9a → cc7168d、b1d438b → b80db87，复用 046 本人持有判定、重名、默认与切换反馈。选择完成或失败、重新进入、登录、聚焦和页面恢复核对最新状态。菜单、重名及选择覆盖分布在 persona、外壳和断网检查。联审后按下文统一首次、菜单及资料提示。 |
| T069 | 4bea9e8，断网 Chromium 的 1280×840 和 390×840 各通过联合稿、分项稿和静态构建检查。 |
| T070 | cc7168d、3b80a09、bd8aec7，四条设置操作所在契约文件 18 例、出站 5 例及分区审计通过，含内存指标正对照。真实导出链路待 T073。 |

联审补测 T054、T058（045 FR-016、US4 场景 7，关联 046 FR-011、T052）。a4d7ad7 先复现 7 例失败，3b2b532 修正资料重开时的会话夹具，83f2566 依据保存结果选择提示，不再按 signal 或中文字符串判定。首次和主动均逐字验证“已切换并保存为默认 Persona”“已切换”“已切换，默认 Persona 保存失败”。通过真实 UserMenu 与资料分别从本人默认 A 切到系统默认 B，验证仅报“已切换”、同名当前项 B、本人默认“未设置”。在 apps/web 运行 `node_modules/.bin/vitest run --maxWorkers=1 --testTimeout=15000 src/__tests__/shell-persona.test.tsx src/shell/settings/__tests__/JointSections.test.tsx src/features/personas/__tests__/SystemDefault.test.tsx`，59/59 通过。Web 类型、变更文件 ESLint 及格式通过。shell-navigation.spec.ts 改为分别核对新提示与当前目标，独立类型检查通过，真实 E2E 未运行。

本轮 BFF 定向 353 通过（10 条警告），Web 38 文件 366 通过。以本轮基线、BFF api.shell 和 Web 变更生产文件的覆盖数据计算 40/43 行（93.02%）。生成客户端校验、Web 构建、变更代码的静态检查、组件清单与主题副本检查通过。此数据不代替 T073 的全基线门禁。

### T071 第五轮联合验证

生产基线 `f2b0e8f`，`bcbe651` 仅改 046 文档。核对主协调的 `/tmp/b1r5.MbGTCk/results` 和分项日志，以下均为联合结果，未另跑全量。

- 生成一致性 tscheck、类型 tsc6、Web build6 与 UI uibuild 通过。Makefile 第 20–25 行的 lint 等价步骤 ruff6、fmt6、pyright6（0 错、1119 警告）和 lint6 均退出 0。components 日志确认清单和主题副本一致。补丁通过依据为主协调在主树的同版本检查，已核对 main 与本基线的检查工具、组件登记及 third_party 无差异，本树未拉取第三方源码。
- BFF 单元及契约 bfffinal 1770 通过、28 未选、10 警告。pycore 首次路径错误未收集，纠正后的 pycorefinal 56 通过。Web 覆盖运行 web6 75 文件 651 通过，UI 覆盖运行 ui5 4 文件 24 通过。五区断网 Chromium 的各自 -final 结果均为 0，settings-final 包含桌面与窄屏两稿和构建。
- 用 tools.coverage_gate 复算，web6cov/lcov.info 以 apps/web 为前缀，snapcov.json 中仅 adapters/om_my_data.py、app/my_data.py 用 delta.json 的对应记录替换。相对 main（cc488f1）Web 1691/1765、BFF 3053/3230，共 4744/4995（94.97%）。相对 9f492f5 共 267/274（97.45%）。两者均不替代 T073 指定基线的全套覆盖。
- 已核对 `.github/workflows/ci.yml` 第 19–116、118–182 行。CI 还要求测试与覆盖汇总、PR 的 oasdiff 兼容性检查、构建 BFF、Web 和前端依赖三份镜像、Syft 输出 CycloneDX 清单、按许可白名单逐份检查、Grype 查清单与 Trivy 查镜像（可修复的严重级 Critical 漏洞阻断）。本项仅核查这些要求，未运行实际 CI、镜像构建及扫描、真实依赖或离线交付，未解除 T072–T076 门禁。

| 未完成 | 现有证据及下一步 |
| --- | --- |
| T029 | b4697b1、4d1755e → 44cb92b，046 T060 两入口核对实际 raw 顺序及内容、读拒绝清稿、写拒绝留稿锁定、回退和审批未确认。原七项测试在实现前已恢复并独立保留。缺目标级 docStore 写权预判与异步终态信号，待提供可靠依据后接入复读。 |
| T038 | BIO_WRITE_VERIFIED 为 False，缺原文拒写。新增、清空、条件入库、回滚及审批须过 V7 后按批准路径实现或放行。 |
| T068 | 已验证共同装配、可见性、独立面板、本人插槽和详情失效。仍需 046、047 联测成员变更后活动候选及详情共同重取。未找到受信入口时限或获批上限，main.py 保持 timeout=None、mixed_verified=False，048 无已验范围类型。 |
| T072、T073 | settings045 外部插件、隔离事务观察与审批设施未获交付。待架构许可和排期，按 V7 及全套真实依赖、浏览器、全基线覆盖验收。 |
| T074 | 现有联合脚本覆盖跨区入口与切换。需汇合各区脚本核对直接成员移除后团队来源、组资产、两标签域矩阵与完整统计、零与清空，缺项补测后核收。 |
| T075、T076 | 自动化收齐后写 acceptance.md，再交负责人手验、联审及 CI 核收。 |

## B1-R4-045 离线证据

基线 c4f4f2a。本轮完成 T020、T021、T026、T030 的组件及内存验证。测试按职责分布在 SettingsHost、ProfileSection、batch、domainResume、JointSections、042 外壳和 048 host。分层实现集中在 SettingsHost.tsx、history.ts 与 batch.tsx，未另建 layers.tsx。真实浏览器、双主体核验及最终门禁另列待办。

| 范围 | 证据与限制 |
| --- | --- |
| T020、T026、T069 | e0f4190 迁移 11 个测试至 __tests__。905367c → 7d782b8 隔离切域弹层，恢复焦点，首次选择重入销毁旧层。82628f2 验菜单次序、点击预算、取消四路径、未知目标和迟到提交。与已有八锚点、编辑失败留稿、双向 Tab 和逐层 Esc 一并复跑。T069 仍缺视觉与布局联验。 |
| T021、T030 | 61ec2dd → 8ff31c0 区分领域确认为空与缺字段，失效会话清旧面板，普通失败留旧域与条件。5ef7686 模拟注销通知遗漏及恢复意图篡改。复跑 048 host 的两标签应用、拒绝和失败，核权后仅携带标签、关键词、类型，重新从第一页取数，未继承旧选择和摘要。 |
| T027、T029、T031、T054、T058 部分 | 48061c7 → 8720ca3 核权前后核对会话，更新持有、当前项及独立导航资格。复跑登录连续性、换人、401、重名、切换与失败后本人默认重读、恢复窗口后系统回退。跨分区全量清理、目标写权、真实管理变更通知及 006 联验仍缺完整证据。 |
| T009、T035、T038、T072 部分 | 9e31d7c → 5aec186 添加脱敏证据检查器，6d25d75 内存验证同版本竞争、过期清空和扩展交错。见验证指南。未取得实际事务、回滚与审批证据。 |
| T067、T068、T070 部分 | e6a0583 → 2ca07bd 覆盖确认行数、OM 出站日志与追踪、dataAsset 分页前的无域知识页例外。缺受信 member_deadline 生产方和批准的聚合时限，main.py 保持 timeout=None、mixed_verified=False。待 047 传入确认行数、046/047 联验写后失效、047/048 验证真实分片分页和授权、核实实际遥测链。 |

T071 定向结果：BFF 单元和契约 467 项通过，覆盖范围为整个 BFF 源目录时仅 64.18%，coverage json 生成报告后因低于 80% 退出 2。Web 单 worker 15 文件 143 项通过，两个改动组件行覆盖 278/306；另跑 048 host 6 项、追加用例后 batch 20 项通过（含重跑）。按 tools/coverage_gate.py 相对 c4f4f2a 核算变更行 49/54（90.74%）。生成客户端一致性、改动文件 Ruff、Prettier、ESLint 和 Web 类型检查通过。未运行完整 CI、真实环境或手验，未放开写入。

## B1-R3-045 离线证据

基线 214d645。以下仅记录本区内存测试和静态检查，未连接真实服务。T034、T042、T043 完成本地验证。T038、T067、T072–T076 的门禁保持原状。

| 范围 | 证据与限制 |
| --- | --- |
| T020、T026、T027、T030 部分 | e74b673 → 47a248c 按分区及资料来源恢复焦点，隔离编辑层。9f73a11 → d84ed5f 在核权前后核实登录连续性。63fedf8 覆盖两个资产标签在允许、拒绝、核权失败、换实例时的一次性恢复。d623659 验证简介编辑层双向 Tab。其他分区控件的焦点、完整切域链与跨标签失效仍待联验。 |
| T034、T042、T043 | 9f73a11 → d84ed5f 简介读回不符显示未确认。29e4948 → 67398b2 扩展通知延后到简介编辑结束，使用插槽回调模拟扩展提交。反向由 JointSections 验证简介确认后重读 049。63fedf8、d623659 补持有读取失败、多行文本、扩展独立失败和重试。3c66417 合并分块主体校验，保留独立失败。两端真实写入与并发保护未验证，未启用。 |
| T054、T058、T067、T068、T070 部分 | 63fedf8 验证重名选择、确认保存、仅切换、失败和窗口恢复后重读默认。5589d39 → 0e005db 验证仅织境管理员团队与用户分权、属性授权不足、撤权后仅保留独立导航、拒绝审计主体和字段。未验证实际日志管道、系统默认变更通知及成员写后联动。 |

- Web 单 worker 执行 settings 和 shell-domain、shell-persona、shell-nav-editor、shell-usermenu 共 15 个文件 118 项通过。d623659 后复跑 ProfileSection 12 项通过，含新增一项。改动文件通过 ESLint、Prettier。Web 项目通过 TypeScript 检查。
- BFF 的 test_settings 单元和契约及成员权限、我的数据运行时、扩展审计共 123 项通过。3c66417 后复跑资料、权限、装配单元和资料、权限契约 49 项通过。改动文件通过 Ruff、Pyright。复跑数量与前述结果有重叠。
- 离线单独检查 settings 浏览器脚本时缺 Node 类型，5 处 process 报 TS2580。建议协调在根开发依赖声明与 Node 22 对齐的 @types/node 并更新锁文件。本轮未改依赖，不计浏览器实跑、全量覆盖或手验通过。

## B1-R2-045 离线证据

共同基线 fead068。复跑命令和受信时限约束见 [验证指南](quickstart.md)。本轮 BFF 200 例和 Web 92 例通过，范围限指定测试。真实依赖、全套回归、差异覆盖率与手验未通过本轮确认。

| 范围 | 证据与限制 |
| --- | --- |
| T020、T026、T027、T029、T031、T067、T068 部分 | 915797c → 46b03db 绑定读取工厂。de78e6c → 133f868 复现并修复复核失败和导航返回。54df765、866a0af、addc8cb 补跨区、移动与身份测试。真实注册和内存读取已覆盖，成员写后刷新、受信预算、真实切域和联合端到端仍待验证。 |
| T033、T034、T042 | b423cb1 → 41f3b47 统一主体校验。5840ad9 → 3571b0d 验证同账号新登录及 049 插槽重读。资料测试分布在 test_settings_profile.py、test_settings_profile_contract.py 和 JointSections.test.tsx。T033 的未知原文、本人错配、净化后不符、读回失败和默认投影已测。T034、T042 的未覆盖分支及真实双向编辑仍待核验。 |
| T046、T051 | 6526b22 → 338ebed 复现并修复来源展示，addc8cb 验证换人。联合执行权限契约、分项摘要、资料入口和直接定位测试。T047 待预约。 |
| T056、T057、T060 | 0b054d6 → b13ec6a 拒绝错误持有引用。4367e88 → 10ece17 修复资料与会话优先级不一致。854f9d3 验证写失败仍读回原默认，1b734eb 复用同一持有投影。含 046 test_persona_current.py 和 test_persona_directory.py、042 切换与新旧契约、Web 标签及反馈。T055 和真实重名联验待预约。 |

## Phase 1 · Setup

- [X] T001 核对 `.specify/feature.json`、实际工作树和分支、`.specify/memory/constitution.md`、方案提交 525d5cc 及 `specs/045-personal-settings/quickstart.md` 的工具与依赖版本，在本工作树离线初始化锁定依赖。
- [X] T002 对照 `specs/phase2-prototypes/batch-1/review.html`、`specs/phase2-prototypes/batch-1/review.md`、`specs/045-personal-settings/prototype/index.html` 和 `specs/045-personal-settings/om-parity.md` 核实 741ff97 联合基线，按五个故事列出视觉、文案、权限、焦点与错误状态检查点，排除评审工具和示例值。
- [X] T003 对照 `specs/045-personal-settings/contracts/integration.md` 和 047 工作树的 `specs/047-members/contracts/integration.md` 核定注册、用户及团队分权和详情接口。确认 042 会话、044 本人映射、046 游标和消歧分工，预约共享文件编辑窗口与后续真实验证时段。

## Phase 2 · Foundational

**前置门禁** 正式契约先行。T004 评审后编写基础测试，先提交失败证据，再生成校验。公共审计先转绿，之后才接入共享能力。

- [X] T004 为主协调准备 045 合入增量，由主协调将 `specs/045-personal-settings/contracts/settings.yaml` 的四个操作逐项合入 `contracts/openapi/bff.yaml`，解析相对引用，复用 Ref、Error、WriteOutcome。逐操作显式限定 session，禁止继承根级 Bearer。为 042 PersonaRef 添加可选 fixedName、disambiguate，保留 id、fqn、name，回归 042/006 原路径、状态码和旧客户端。评审并单独提交契约。包含 personalDefault、按策略路径的操作数组。兼容增加 ShellSession.loginInstance 和 PUT /shell/domain 的 expectedLoginInstance，明确 401、409。各区仅提供本区增量，主协调合入正式契约。
- [X] T005 [P] 在 `services/bff/tests/contract/test_settings_contract.py` 写红测，逐操作比对 OpenAPI 与 FastAPI 的路径、operationId、请求和响应、错误、纯 Bearer 401、冲突主体与跨站写拒绝，校验旧 PersonaRef 仍合法。覆盖个人默认三态、操作来源、会话标记可选兼容与 409。
- [X] T006 [P] 在 `services/bff/tests/unit/test_settings_access.py` 写红测，覆盖登录主体与 OM 用户映射不符、本人 ViewAll、OM 管理员、织境管理员、未知或失权、047 分权注入及未注入时默认拒绝。
- [X] T007 [P] 在 `services/bff/tests/unit/test_om_client_conditional.py` 写红测，验证 request、request_write 和 WriteOutcome 兼容。不同投影下版本 1、1.25 分别生成 `W/"1.0"`、`W/"1.25"`。拒绝缺失、负值、非有限、布尔、字符串、越主体或越实体版本、任意头、星号及无条件重试。
- [X] T008 [P] 在 `apps/web/src/shell/settings/__tests__/registry.test.tsx` 写红测，验证八类 Target、互斥 initialTeamId 和 userId、重复注册与撤回、未注册不加载、个人值插槽无主体参数、epoch 与 AbortSignal 失效。
- [X] T009 [P] 在 `services/bff/tests/integration/test_om_conditional.py` 编写 V7 真实依赖测试，区分预检 412 与条件入库零命中，覆盖版本变化、同时写入、失败回滚及审批延后。仅使用授权测试设施与公开接口，实跑待预约。
- [X] T010 [P] 在 `services/bff/tests/unit/test_settings_audit.py` 先测每次读取、写入、拒绝、部分失败、异常和冲突的受信身份、调用方、令牌来源、授权依据、范围、结果及脱敏，含进入路由前的拒绝。
- [X] T011 [P] 在 `services/bff/tests/unit/test_settings_domain_scope.py` 先测成员目录及 049 权限和 field 目录不注域、其他列表不豁免。纳入 047/048 的混合索引反例，验证无域知识页、无域表、原 should、子域和前缀兄弟，覆盖 GET、POST、聚合、计数及不合法过滤。
- [X] T012 [P] 在 `services/bff/tests/unit/test_settings_login_instance.py` 先测同会话刷新稳定、同账号新登录变更、只持 Bearer 不签发、冲突不写、旧客户端兼容和日志脱敏。标记及 Cookie 不能证明 048 数据范围。
- [X] T013 基础红测全部提交后由主协调在 045 窗口运行 `pnpm --filter @contexture/ts-api generate` 和 `pnpm --filter @contexture/ts-api check`，验证 `packages/ts-api/src/bff.d.ts` 新类型和旧调用兼容。按需在 `packages/ts-api/src/index.ts` 导出，冲突时以合并后契约重生成。
- [X] T014 在 `services/bff/src/contexture_bff/audit.py`、`services/bff/src/contexture_bff/api/deps.py` 实现共享 audit_operation 和前置拒绝审计，复用既有受信上下文。按接入协议记录主体、租户、调用方、令牌来源类别、授权依据、目标与字段、结果、trace_id，不记凭据、会话摘要或正文。验证 T010 转绿，发布给 046–049 复用。
- [X] T015 在 `services/bff/src/contexture_bff/adapters/om_client.py` 实现 request_versioned 和 request_write_if_match，EntityTag 仅绑定当次本人 GET 的类型、UUID、版本、response_etag、if_match。仅从受信数值按 OM 格式生成 `W/"<version>"`，强标签只作元数据。限定获准单体 PATCH，保持委托及写结果语义，412 转 om.precondition_failed，缺保护返回 503 om.conditional_write_unavailable。
- [X] T016 在 `services/bff/src/contexture_bff/adapters/om_client.py` 按获批规则精确登记 047 目录、GET /permissions/type 及 GET /metadata/types?category=field 的 auto 行为，拒绝调用方绕过领域和授权。搜索对原查询整体取交集，仅知识页可保留无域结果，不完整时报告不可核实。复跑 T011 和 006/042 回归。
- [X] T017 在 `services/bff/src/contexture_bff/app/settings_access.py` 和 `services/bff/src/contexture_bff/adapters/om_settings.py` 实现 require_personal(ctx)、resolve_access(ctx) 与本人解析。沿用 `services/bff/src/contexture_bff/api/deps.py` 的会话和准入，每次核实本人委托，无个人权仍单算导航。047 规则经注入使用。身份请求不附加领域和 Persona，不建授权库。由 045 预留注入点，规则未到位返回 unknown。
- [X] T018 在 `apps/web/src/shell/settings/index.ts`、`apps/web/src/shell/settings/registry.ts` 导出 Section、Target、SectionContext、registerSettingsSection 和 registerProfileExtension，限定实体 type 与 OM UUID，列按 006 例外。实现撤回和按需加载，复测基础模块并发布接入约定。路由红测随对应故事转绿，全部通过前不得宣称接口已交付。使用新增生成客户端的测试按故事单独复验。T005 的接口断言逐故事转绿，T012 在 T027 转绿。基础阶段必须先验 T006–T008、T010–T011 通过。

## Phase 3 · US1 从当前工作进入设置并安全返回（P1，MVP）

**目标与独立测试** FR-001、FR-002、FR-003、FR-004、FR-005、FR-006、FR-007、FR-018、FR-021。按 V1、V2、V6 对带筛选和选择的 006 背景，用三种资格及四种管理员组合测试菜单、直达、返回和撤权。测试专用注册器可验证宿主，无相邻分区时生产不提供假页。SC-001、SC-002、SC-007、SC-008、SC-009、SC-010 的完整实测留到已接入时。

### 先提交失败测试

- [X] T019 [P] [US1] 在 `services/bff/tests/contract/test_settings_access_contract.py` 验证 GET /bff/v1/settings/access（getSettingsAccess）无参数，personal、navigation、personas、members、memberUsers、memberTeams、properties、assets 必填且仅 visible、denied、unknown，禁止操作权、详情或名单。
- [X] T020 [P] [US1] 在 `apps/web/src/shell/settings/__tests__/SettingsHost.test.tsx` 覆盖八个锚点、未知目标、选择与编辑四种取消、Esc 顺序、遮罩不穿透、移动导航、直达换人、撤权重返、迟到响应及关闭恢复焦点。
- [X] T021 [P] [US1] 在 `apps/web/src/shell/settings/__tests__/domainResume.test.ts` 验证两个资产标签各自切域成功、失败、失权，另测同账号重新登录、跨标签注销、存储失败、重放和普通菜单切域不恢复。补遗漏通知、同登录刷新、重载核权期间切换实例和恢复标记不能用于授权。
- [X] T022 [P] [US1] 在 `tests/e2e/settings-host.spec.ts` 写入口点击预算、四项背景恢复、键盘退出重试、双管理员预选、仅织境管理员无 ViewAll 直达其余七区受拒及导航读写分离用例，实跑待预约。由 046 提供专项反例，另在 `apps/web/src/shell/settings/__tests__/NavigationSection.test.tsx` 本地先测 completed 后读回回退、超时、拒绝、不符及审批未生效。

### 实现与复验

- [X] T023 [US1] 在 `services/bff/src/contexture_bff/api/settings.py` 实现 access，强制 WebContext 加 session_row 和一致身份。按协议三态与或合成、unknown 不放行、no-store。向 `services/bff/src/contexture_bff/main.py` 提供本区依赖与路由增量，保留原装配，接入已有审计。由主协调串行装配。按公共协议对全部 045 操作接入授权前拒绝及读写结果审计。
- [X] T024 [US1] 在 `apps/web/src/shell/settings/history.ts` 建立 BrowseFrame 页内栈，replaceState 保留背景路径、查询与 history.state。显式入口清栈，未知设置目标回资料核权，不改其他合法锚点。返回仅恢复已核权的目标、标签、搜索、类型、页码、选中、焦点和滚动。
- [X] T025 [US1] 在 `apps/web/src/shell/settings/SettingsHost.tsx`、`apps/web/src/shell/ShellLayout.tsx` 和 `apps/web/src/shell/shell.css` 挂载唯一宿主，保留 Outlet 和资产上下文。按联合稿实现账户、工作空间、功能分组、禁用 050、空组隐藏、当前位置、窄屏导航及无侧栏 assets。
- [X] T026 [US1] 在 `apps/web/src/shell/settings/layers.tsx` 与 `apps/web/src/shell/settings/SettingsHost.tsx` 实现 pushLayer、焦点圈定与恢复，Esc 逐层消费，编辑阻断外层操作，取消、子关闭、子遮罩或 Esc 清稿，失败留稿。042 首选对话框只允许确认或稍后。
- [X] T027 [US1] 在 `apps/web/src/auth/SessionProvider.tsx`、`apps/web/src/shell/settings/scope.ts` 按租户、主体、登录实例、视图代次和请求序号隔离缓存。401、换人、关闭、直达或失权清理对应状态、在途请求、提示和草稿，禁止旧结果回填。在 `services/bff/src/contexture_bff/api/shell.py` 与 `apps/web/src/shell/api.ts` 接入仅供比较的 loginInstance、expectedLoginInstance。按协议派生与核验，不暴露凭据、不代签 048，复跑 T012。
- [X] T028 [US1] 在 `apps/web/src/shell/UserMenu.tsx` 接入生成客户端，按原型排列资料头、领域、Persona、我的数据与关注、设置和退出，保留待办。支持键盘、子菜单、外部关闭及仅退出织境会话的失败重试，普通设置进偏好，仅导航可用时进导航。
- [ ] T029 [US1] 在 `apps/web/src/shell/PersonaNavEditor.tsx` 和 `apps/web/src/shell/settings/NavigationSection.tsx` 复用 042 独立编辑器，织境管理员单独准入，046 详情双管理员才预选。按本人 OM 目标读写权显隐、拒绝留稿、成功读回，不加载管理信息。completed 后独立 GET 同目标比较 raw。回退、失败和不符均未确认，不更新外壳，仍可读时留稿。审批、异步等待生效再读。验证 T022 的本地组件测试。
- [X] T030 [US1] 在 `apps/web/src/shell/settings/domainResume.ts`、`apps/web/src/shell/DomainPicker.tsx` 与 `apps/web/src/shell/browser.ts` 复用 042 层级搜索、预选、未变禁用、应用和清除。成功重载一次性消费同标签页同登录实例与预期域的 tab、keyword、type，重核后从第一页重查，删除旧分页、选择、摘要。失败保留旧域与浏览状态，身份不明不恢复。应用前校验登录实例，重载先删意图，两次强制网络核对 ShellSession 夹住重新核权步骤，通知遗漏也不得回填。
- [X] T031 [US1] 在 `apps/web/src/App.tsx` 和 `apps/web/src/shell/settings/SettingsHost.tsx` 由 045 独占安装、注销可用的适配器与 openMember(userId)，允许团队定位及成员详情逐层返回。未注册不挂载或预取。运行 `apps/web/src/shell/settings/__tests__/SettingsHost.test.tsx` 及 T019–T021、042/006 回归，转绿后重构宿主边界。

## Phase 4 · US2 核对个人资料并只修改简介（P1）

**目标与独立测试** FR-008、FR-009、FR-010、FR-011。按 V3、V7 检查登录姓名与首选名不同的用户、五组邮箱、七类编辑结果及两窗口冲突，核实 SC-003、SC-009。无需 049 编辑器即可验收简介，未证明原子保护前只能验证只读降级。

### 先提交失败测试

- [X] T032 [P] [US2] 在 `services/bff/tests/contract/test_settings_profile_contract.py` 覆盖 GET /bff/v1/settings/profile（getSettingsProfile）及 PATCH /bff/v1/settings/profile/bio（updateSettingsBio），必填 originalDescription 可为 null 或字符串，description 仅字符串，额外键、目标和补丁拒绝。断言 200、202、401、403、409、422、502、503。核对 personalDefault 必填，ready 加 persona 引用或 null，其他状态只含 status。
- [X] T033 [P] [US2] 在 `services/bff/tests/unit/test_settings_profile.py` 覆盖身份错配、验证状态不明、已验证技术邮箱、未知简介、字段白名单、清空、过期基线、净化和读回失败，确保不泄露邮箱、不误报成功。补 H、D、S 不完整与系统回退、持有失效、重名和写失败后仍为原默认的投影。
- [X] T034 [P] [US2] 在 `apps/web/src/shell/settings/__tests__/ProfileSection.test.tsx` 验证只读头、所属团队和领域、Persona、权限入口、插槽独立失败、纯文本多行、未改禁保存、四种取消、失败留稿与冲突重读。核对默认失败不显示未设置、持有失败不显示零项。
- [X] T035 [P] [US2] 在 `services/bff/tests/integration/test_settings_bio.py` 写真实本人委托的新增、修改、清空、同版本双写、旧稿覆盖、旧稿清空、扩展并发和失败回滚断言。校验无关字段和他人不变，实跑待预约。
- [X] T036 [P] [US2] 在 `tests/e2e/settings-profile.spec.ts` 写双窗口和重登验证，冲突时保留输入、禁止直接覆盖，主动重读须提示放弃草稿。检查 049 扩展与简介分别保存和撤权清理，实跑待预约。

### 实现与复验

- [X] T037 [US2] 在 `services/bff/src/contexture_bff/adapters/om_settings.py` 投影本人 core 和 affiliations。preferredName、contactEmail、description 各为字符串或 null，canEditDescription 为布尔值。仅 isEmailVerified 严格为 true 且排除技术地址时返回邮箱，contexture.local 忽略大小写，未知字段不推为空可写。独立投影 personalDefault，复核 H、D、S 和完整判重。有效时返回 type、id、name、fixedName、disambiguate，核实无值才返回 null，证据缺失时该块不可用。
- [ ] T038 [US2] 在 `services/bff/src/contexture_bff/app/settings_profile.py` 核对本人、目标操作权和原文。仅构造 /description 的 add 或 replace，空值语义须验证。调用 T015 条件适配，门禁未通过拒写。过期原文和条件失败映射 409 settings.bio_conflict，无盲重试。
- [X] T039 [US2] 在 `services/bff/src/contexture_bff/api/settings.py` 接入资料与简介操作，严格校验输入，completed 且独立读回一致才返回 200，pending_approval 或 in_progress 返回 202，结果不明或读回不符返回 502 settings.write_unconfirmed，错误脱敏并保留 trace_id。
- [X] T040 [US2] 在 `apps/web/src/shell/settings/ProfileSection.tsx` 注册资料分区。展示登录身份、只读 OM 信息、团队与所属领域、持有与本人默认、权限链接。缺名显示“未设置”，邮箱不可展示时显示“未提供联系邮箱”。团队跳转仅传授权 UUID，049 值插槽置于身份与访问后。展示 personalDefault 及其独立错误，禁止据当前选择推断。
- [X] T041 [US2] 在 `apps/web/src/shell/settings/BioEditor.tsx` 实现“原文 originalDescription 保留 null 与空串差别，输入 description 为纯文本”。不裁剪、不截断、无原型长度上限，转义并保留换行。无变化、提交中及冲突态禁保存，清空与取消独立处理。
- [X] T042 [US2] 在 `apps/web/src/shell/settings/ProfileSection.tsx` 和 `apps/web/src/shell/settings/BioEditor.tsx` 处理普通失败留稿重试、冲突主动重读、仅写权丧失禁提交、未确认重读与 WriteOutcomeNotice。成功后双向失效本人和扩展快照，不覆盖其他编辑草稿。
- [X] T043 [US2] 复跑 `services/bff/tests/contract/test_settings_profile_contract.py` 与 T033–T034，转绿后重构投影和错误处理。仅留本阶段测试证据与待验清单，写路径默认关闭，真实准入归 T072，端到端归 T073。

## Phase 5 · US3 理解本人权限来源（P1）

**目标与独立测试** FR-012、FR-013。按 V4 使用直接、团队、重叠来源和摘要失败夹具，独立直达权限页核实 SC-004、SC-011，无需成员管理或访问资产。

### 先提交失败测试

- [X] T044 [P] [US3] 在 `services/bff/tests/contract/test_settings_permissions_contract.py` 验证 GET /bff/v1/settings/permissions（getSettingsPermissions）仅本人，membership、digest 都必填。“ready 的空数组为已知空，非 ready 仅 status”，后者仅 denied、failed、unconfigured，拒绝混入旧统计。逐路径断言 PolicySummary 必填 allowedOperations、deniedOperations，数组内唯一，允许为空和跨集合重叠。
- [X] T045 [P] [US3] 在 `services/bff/tests/unit/test_settings_permissions.py` 验证角色、策略、团队按 OM 摘要计数，规则沿来源累计，允许与拒绝重叠，团队直接策略角色可空。摘要缺字段时整块失效，不以零填充。直接允许、团队拒绝同一操作须能区分来源。
- [X] T046 [P] [US3] 在 `apps/web/src/shell/settings/__tests__/PermissionsSection.test.tsx` 覆盖两块独立加载、空数据、部分与完整失败、待配置、仅摘要撤权、外层失权、换人、重试及迟到回填。分别断言允许和拒绝路径，移除来源后无残留。
- [X] T047 [P] [US3] 在 `tests/e2e/settings-permissions.spec.ts` 写真实直接与继承来源、撤权、恢复和浏览返回测试，断言旧统计与受限关系残留为零，实跑待预约。

### 实现与复验

- [X] T048 [US3] 在 `services/bff/src/contexture_bff/adapters/om_settings.py` 分别读取本人 teams、roles、inheritedRoles 和 /v1/permissions/debug/me。保留 source、teamPath 子到父、role、policies 和 ruleCount。各计数为非负整数，禁止反推资产权限、透传条件或拼装遗漏计数。按每条授予路径内的策略规则 effect 分类生成两组操作，保留实际空集合，缺规则或无法追溯时摘要失效。
- [X] T049 [US3] 在 `services/bff/src/contexture_bff/api/settings.py` 返回独立 Membership 与 PermissionDigest 结果，资格失败清全部，摘要拒绝区分临时失败，保留独立可读关系。禁用跨主体缓存并审计读取。
- [X] T050 [US3] 在 `apps/web/src/shell/settings/PermissionsSection.tsx` 注册只读权限页，分路径展示直接、继承、策略、规则和两组操作，明确实际目标另核。刷新立即清旧摘要，部分失败只显示独立可用块，外层撤权清内容及历史。关联显示每个操作的允许与拒绝来源。
- [X] T051 [US3] 运行 `apps/web/src/shell/settings/__tests__/PermissionsSection.test.tsx` 及 T044–T045，转绿后重构来源展示，复验资料入口和直接定位等价，T047 待预约。

## Phase 6 · US4 区分当前 Persona 与本人默认（P1）

**目标与独立测试** FR-014、FR-015、FR-016、FR-017、FR-018。使用现有 042 持有关系按 V5、V6 验证七类选择、同名项、系统值变动与切域，不要求创建 Persona。覆盖 SC-005、SC-007、SC-010、SC-011。

### 先提交失败测试

- [X] T052 [P] [US4] 在 `services/bff/tests/contract/test_shell_contract.py` 补 042 PersonaRef 新旧形状与本人切换响应测试，name 保持展示含义，可选 fixedName、disambiguate 不丢失，原路径兼容。
- [X] T053 [P] [US4] 在 `services/bff/tests/unit/test_settings_persona.py` 测直接与团队 UUID 并集、本人默认失效、系统值未知、由 A 切系统 B、系统变 A 后重登、离组、无法核实及保存失败不撤回有效当前项。测试缺持有字段不可当成已核实空集合。
- [X] T054 [P] [US4] 在 `apps/web/src/shell/settings/__tests__/persona.test.tsx` 验证零项、唯一项、多项、首次稍后、等待、三类反馈和两重名选项。检查菜单、资料、导航及确认框同一 UUID 标签一致，不因过滤翻页改变。验证切换成功、失败、刷新和系统值变更都重取本人默认。
- [X] T055 [P] [US4] 在 `tests/e2e/settings-persona.spec.ts` 写重登、切域保留有效当前项、目标失效拒绝、默认变化及两项同名分别选择测试，含 042 独立入口无个人权反例，实跑待预约。

### 实现与复验

- [X] T056 [US4] 在 `services/bff/src/contexture_bff/adapters/om_shell.py` 按 042 FR-031、FR-033、FR-036 复核持有、本人详情默认及最新系统值，初始化与切换失败不提交。默认等于系统或已失效均无有效本人默认，自动采用不写。与 046 串行合入其游标和判重结果，不另写分页。仅 045 修改该文件，接入 046 导出的游标和判重逻辑及其专项测试。
- [X] T057 [US4] 在 `services/bff/src/contexture_bff/api/shell.py` 保留有效会话选择和稍后规则，选择前再核权，仅读回目标仍持有且不同于已核实系统值才报保存。输出可选固定名与消歧标记，无完整授权集合不猜测。缺失集合不得归为空持有。
- [X] T058 [US4] 在 `apps/web/src/shell/ShellSessionProvider.tsx`、`apps/web/src/shell/PersonaPicker.tsx` 实现首次未选禁确认、稍后限本会话、切换不跳页不改权、导航等待和“已切换并保存为默认 Persona”“已切换”“已切换，默认 Persona 保存失败”三种反馈。选择结果落地、重登和已知系统值变化时失效重取 profile 的 personalDefault。
- [X] T059 [US4] 在 `apps/web/src/shell/settings/PersonaLabel.tsx`、`apps/web/src/shell/UserMenu.tsx`、`apps/web/src/shell/settings/ProfileSection.tsx` 与 `apps/web/src/shell/PersonaNavEditor.tsx` 消费 046 重名规则。重复显示名并列固定名，相同只列一次，唯一时简洁，按 UUID 选取。仅织境管理员不借用管理目录。
- [X] T060 [US4] 运行 `apps/web/src/shell/settings/__tests__/persona.test.tsx` 及 T052–T053，转绿后重构选择逻辑，复验已设 A 改选系统 B 仅“已切换”，重登重算。系统改 A 后仅仍持有且读回 B 才默认 B。T055 与 046/047 重名联验待预约。

## Phase 7 · US5 设置紧凑侧栏（P1）

**目标与独立测试** FR-019、FR-020。按 V6 用同浏览器两用户、允许与禁止存储、850 和 851 像素验证 SC-006，不依赖其他工作空间分区。

### 先提交失败测试

- [X] T061 [P] [US5] 在 `apps/web/src/shell/settings/__tests__/compact.test.ts` 验证分用户和租户键、非法值与读取失败回常规、写入失败仅当前页生效、切换身份无串用。
- [X] T062 [P] [US5] 在 `apps/web/src/shell/settings/__tests__/PreferencesSection.test.tsx` 测唯一紧凑开关、临时展开、显式导航、模块初始化与断点互斥。
- [X] T063 [P] [US5] 在 `tests/e2e/settings-preferences.spec.ts` 写双账号、切域、刷新和存储受限用例，断言每次保存失败均提示且双栏同时展开零次，实跑待预约。

### 实现与复验

- [X] T064 [US5] 在 `apps/web/src/shell/settings/compact.ts` 实现“localStorage 按版本、租户、登录人分段编码键，仅保存布尔值”。读失败或非法值按常规初态，写失败仅本页生效并提示。
- [X] T065 [US5] 在 `apps/web/src/shell/settings/PreferencesSection.tsx` 注册偏好页并连接 `apps/web/src/shell/useCollapse.ts`，即时应用开关。宽度 ≤850px 两栏初始仅图标，宽屏有二级时仅二级展开，无二级按偏好，临时开合不改存储。
- [X] T066 [US5] 复跑 `apps/web/src/shell/settings/__tests__/compact.test.ts` 与 T062，转绿后重构初始化和互斥处理，检查刷新、切模块和跨断点重算及原 042 显式导航，T063 待预约。

## Phase 8 · Polish 与联合验收

- [X] T067 在 `tests/e2e/settings-integration.spec.ts` 和 `services/bff/tests/integration/test_settings_scope.py` 及 `apps/web/src/shell/settings/__tests__/registry.test.tsx`、`services/bff/tests/unit/test_settings_access.py` 先提交跨区接入红测，覆盖跨身份缓存、重复注册、成员详情、扩展与简介互不覆盖、两种管理员和资产切域。真实部分待预约。本地先运行注册和分权组件红测，真实各区按联验排期。
- [X] T068 在 `services/bff/src/contexture_bff/main.py` 注入 047 用户和团队可见性判定，在 `apps/web/src/App.tsx` 逐项注册已交付的 046–049 适配器。验 MemberCandidateList、openMember、团队完整路径、048 无侧栏、049 本人插槽和共同注销，缺失分区继续关闭。复测 T067 本地部分后重构。仅 045 提供公共装配增量，主协调集成 main.py。046 成员变更后核实 047 候选和详情重新取数。
- [X] T069 对照 `specs/phase2-prototypes/batch-1/review.html` 与 `specs/045-personal-settings/prototype/index.html` 复核菜单顺序、分组、点击预算、焦点、键盘、布局、反馈和权限显隐。差异先在 `apps/web/src/shell/settings/__tests__/SettingsHost.test.tsx` 补失败断言，再按归属修正，禁止复用原型代码。
- [X] T070 在 `services/bff/tests/contract/test_settings_contract.py` 回归合并后的四项操作、FastAPI、生成客户端及旧调用。核对 `services/bff/src/contexture_bff/audit.py` 记录授权依据、字段、结果和 trace_id，OTel 日志、指标、追踪不得含凭据、正文、邮箱或条件标签，发现差异先红测。先验证公共审计用于各分区的本地拒绝、读写、主体及授权依据，再进入真实预约。
- [X] T071 依据 `specs/045-personal-settings/quickstart.md` 运行生成校验、make lint、组件和补丁检查、Python 与 Web 单元和契约测试、Web 及 UI test:coverage。核查 CI 构建、SBOM、许可和漏洞扫描要求，失败先修复再复测。
- [ ] T072 待预约，在隔离测试条件下按 `specs/045-personal-settings/quickstart.md` V7 执行 T009、T035 分项准入。045 核收同构建的上游事务证据，区分预检、条件更新零命中或锁内拒绝，逐项核实版本推进和写中失败回滚。与 046、049 仅补跨路径竞争和副作用。系统默认跨记录、定义追加及其他路径未证安全时禁写、未验收。隔离验证仅限获批测试设施，不能先开放生产写入来取得证据。通过者仅按批准范围放行并重测。
- [ ] T073 待预约串行完成 `specs/045-personal-settings/quickstart.md` 的 make test、真实依赖集成、make coverage-check DIFF_BASE=219153a8b42bf65c5d83cf119ff91176bb07620f、make e2e 与 V1–V6，V7 分项证据引用 T072，完整套件仍全部运行。验证变更行 ≥80%，记录测试版本、管理员矩阵、重登、撤权与并发结果。
- [ ] T074 核收 T073 中 `tests/e2e/settings-integration.spec.ts` 的证据，缺失、变更或失败场景才另约补跑，验证 046 移除直接成员仍保留团队来源，047 目录不缩小和组资产只读，048 两标签切域六例、普通域及子域排除前缀兄弟、纯标签、混合索引、无领域知识页、列继承不增统计，仅有权表可关注。10,000 条只限浏览，统计完整性未知不得报零。049 清空与整数零分开。
- [ ] T075 自动化验证结束后编写 `specs/045-personal-settings/acceptance.md`，列前提、夹具、时长、可复制步骤、每步预期、US 与 SC、实测版本及结果、未通过项和原因。
- [ ] T076 按 `specs/045-personal-settings/acceptance.md` 交负责人手验并登记日期、验收人、发现与复验，核对独立 PR 评审记录、CI 全绿和保留红绿重构提交，未通过不得合并。

## 依赖与执行顺序

- T001–T003 → T004 → T005–T012 → T013–T018 → US1。T005–T012 的依赖点是测试编写、可执行红测与提交，真实实跑另行预约。集成测试须使用真实依赖，夹具仅用于单元、契约和宿主隔离检查。
- US1 → US2、US3、US4、US5 各自独立测试。US2 的默认投影和 US4 均依赖 046 的判重接口，先以隔离夹具验证契约，未交付时不可推测名称或提前验收。US3 可直达，资料链接联验等 US2。US4 使用 042 独立测试，T059 在 T040 后接入资料，完整判重等待 046。US1 的资产恢复协议可先测，完整 SC-010 等 047、048。US5 不依赖业务分区。US1 接入点就绪后 T067–T068 可按分区提前分批执行。五故事与接入批次汇合 → T069–T076。
- 对同一文件串行落地，尤其 `services/bff/src/contexture_bff/api/settings.py` 的 T023 → T039 → T049，`services/bff/src/contexture_bff/adapters/om_settings.py` 的 T017 → T037 → T048。早期只注册已有分区，账户各页在自己的实现任务完成时接入。公共 OpenAPI、生成客户端、main.py 仅由主协调依 045 → 047 → 046 → 048 → 049 串行集成，每次合并后重生成并校验。T067–T068 按接入窗口分批先红后绿，047 注入在 047 窗口完成。各区仅追加本区路由。046–049 不得在 main.tsx 或 App.tsx 注册。仅 045 修改外壳、组合与 042 两个后端接入文件。
- 045 提供基础门禁和宿主后，047、048、049 依约并行接入，046 分页可独立推进，候选与详情等 047。本批五路并行，公共基础优先，重型全量检查以 flock /tmp/onto-phase2-b1-heavy.lock 串行，真实环境串行预约。046、049 管理写入另需 ADR-0003 第 5 节 边界核定。禁止访问真实环境或部署。

## 各故事并行示例

各组仅并行编写独立测试文件，共用前置完成后启动，汇合提交红测再开始该阶段实现。真实实跑均不并行。

| 范围 | 可并行任务 | 独立产出 |
| --- | --- | --- |
| 基础 | T005、T006、T007、T008、T009、T010、T011、T012 | 正式契约、身份、条件客户端、注册、存储竞争、审计、范围与会话用例 |
| US1 | T019、T020、T021、T022 | 入口契约、宿主、恢复、入口端到端 |
| US2 | T032、T033、T034、T035、T036 | 资料契约、投影、编辑、条件写、两窗口 |
| US3 | T044、T045、T046、T047 | 权限契约、统计、部分失败、撤权 |
| US4 | T052、T053、T054、T055 | 兼容性、持有与默认、选择、重登 |
| US5 | T061、T062、T063 | 存储、布局、跨账号 |

## 交付策略

MVP 为 Phase 1–3 的安全入口、宿主、独立导航和返回协议，使用测试注册分区独立验收，不发布空壳。接入首个可用账户页后再做真实入口演示。按 US2 → US3 → US4 → US5 逐步增加可验范围，各增量复验既有行为。待预约的证据缺失时维持相应门禁并标明尚未通过，不能以先读后写、进程锁、升权、新增底座接口或虚假成功补足。


## 需求与执行证据索引

表中为直接任务。T001–T018 提供公共前置，T067–T074 负责联合验证，T075–T076 负责验收与复验。未过相应门禁的需求保持未验收。

| 功能要求 | 实施与测试 | 成功标准 |
| --- | --- | --- |
| FR-001、FR-003 | T020、T022、T024–T028、T069 | SC-001、SC-007 |
| FR-002、FR-004 | T006、T017、T019、T022–T023、T029、T068 | SC-002、SC-008 |
| FR-005、FR-006、FR-007 | T008、T018、T020、T024–T027、T031、T067 | SC-001、SC-002、SC-009 |
| FR-008、FR-009 | T032–T034、T037、T040、T059、T068 | SC-003、SC-005 |
| FR-010、FR-011 | T007、T009、T015、T032–T039、T041–T043、T072 | SC-003、SC-009 |
| FR-012、FR-013 | T027、T033–T034、T044–T051 | SC-004、SC-011 |
| FR-014、FR-015、FR-016、FR-017 | T037、T040、T052–T060 | SC-005、SC-011 |
| FR-018、FR-021 | T011–T012、T016、T021、T027、T030、T055、T073–T074 | SC-007、SC-010 |
| FR-019、FR-020 | T061–T066 | SC-006 |

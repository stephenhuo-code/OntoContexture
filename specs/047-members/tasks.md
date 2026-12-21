# Tasks: 成员与团队

2026-12-21，产品负责人确认 047 整体验收通过。T068、T073、T078 的[负责人手验](acceptance.md#验收记录)已登记。独立 PR 评审、CI 和隔离验证按各自证据核收。

**收尾基线 66e338a**　[逐项裁定与复验条件](closeout.md)。按共享环境已验收的只读范围提整批 PR。T071 已补勾，69/78。专项保留 T054、T063–T065，合并前核对 T066–T068、T072、T073。下文各轮数字、原七个操作和当时的未验状态仅描述对应阶段。现行契约含组织查询，共八个 GET。22 个故事场景与 36 个双屏 UI 对照场景分别核算。

初始分支 `047-members`，规格 `e0207d8`，方案 `3591798`，公共原型 `741ff97`。原任务提交 `020ca64`，整改已核准，按 aaa903b 联审依据及负责人指令启动第一批五路并行本地开发。

**输入**　[规格与 22 个场景](spec.md)、[计划及 G1–G6](plan.md)、[D1–D6](research.md)、[读取模型](data-model.md)、[成员 GET](../../contracts/openapi/bff.yaml)、[接入协议](contracts/integration.md)、[V1–V6](quickstart.md)、[源码依据](om-parity.md)。本轮以联合基线 fead068 的 `specs/Phase2-第一批技术方案联审.md` 为准。

## 第七轮 351cf88 现场复验（历史）

2026-12-19，主协调确认部署 351cf88，包含本区生产提交 10483b2。T054、T064、T065 增补[两账号两组的现场证据](acceptance.md#351cf88-共享环境只读复验)。按每页 6 条读取，15 项组为 6+6+3，7 项组为 6+1。两账号合计 10 次分页、4 次整页复读、4 次末项摘要全部 200，组内序列稳定无重复，摘要标识、全限定名和组归属核对通过。390 与 1280 宽度均实测两个组列表及只读摘要。engineer1 首次登录等待超时，重新登录成功。本次未发现可复现的成员功能缺陷。未覆盖上游跨批、切域、故障、完整权限审计及关系前后快照。专用验证门禁不变，仍为 61/68。

## 第七轮组资产补证

T054 的全部领域单批读取已接线。主协调已核准并核实 Deployment 30 秒，双账号公开读取确认旧查询漏项及双排序键。见 [接入约定](contracts/integration.md#第七轮组资产门禁10483b2) 和 [手验单](acceptance.md)。修复前后按 f442c8d → 4996f57、1c29ddb → 29059d3、54999f9 → 10483b2 独立提交。定向 77 项通过。14 项关键用例另测相对 9155e31 变更行 25/26（96.15%），未覆盖行是单批能力拒绝上游续查的防御分支。未在部署前宣称现场 BFF 列表或摘要通过。选定领域、跨批、故障及完整 G4 仍待核验，整项保持未完成。

## 第七轮共享环境只读抽查

9155e31，2026-12-19。仍为 61/68。负责人要求提前提供 [手验步骤、真实耗时和已知阻塞](acceptance.md)。本轮仅获准演示账号只读与登录退出，未执行专用夹具用例。b493452 → 297b12e 修复预约检查，da96c8a 提供分窗命令。T063–T065 抽查了两种账号的用户、团队、详情、名单、搜索、分页和桌面及窄屏，不能替代完整权限、审计、性能、跨域、撤权和跨区证据。T054 两账号均明确返回组资产 503，未取得摘要引用，G4 保持关闭。T066 未跑完整联合与 CI。T067 已给出当前版本手验单，最终自动化结果仍待补。T068 尚未手验或放行。

## B1-R6-047 离线交接

基线 0991a13。仍为 **61/68**。以下只拆分各项已验证内容和缺口，不新增任务、不提前验收。入口见 [联动与计量](quickstart.md#第六轮离线复核与现场计量)。

| 未完成 | 本轮离线证据 | 尚需满足 |
| --- | --- | --- |
| T054 | 实际 OmClient 配合内存传输验证默认关闭、全域与选域、单次混合过滤、组与类型、无域页和续查。摘要先核原始归属、删除与领域，非法证据不得转为空。 | 045 正式策略需同主体实证分片、精确总量、排序、过万续查、权限与混合域。开启另行核准。 |
| T063 | 七路由时限、拒绝和脱敏回归，核对 045 配置失败与缺省行为、046 透传。access、users 脚本已收集。 | 隔离窗口真实委托、撤权、未建档、角色来源与 G2 审计链。 |
| T064 | teams 增加实读计量、断读和超时脚本，assets 校正明确失败与缺证断言。计量器 6 项夹具自测通过。 | 核准实际入口、样本规模与秒数，现场采集同 trace 的有效截止点、分位数、调用、峰值和停止后零新增。G3、G4 及 048 同范围实数对账。 |
| T065 | 045 宿主、046 表单候选与 047 失效重读等 10 文件 92 项通过，精确选择 members.spec.ts 收集 32 项。 | 预约 make e2e，真实身份切换、授权后 046 移除与继承、048 对账及零写前后证据，逐项复核 V1–V6。 |
| T066 | 见下列定向结果。四份真实依赖文件共收集 23 项，未执行。 | 最终联合树全量、真实依赖、G1–G5 与 CI 产物仍待复验。 |
| T067 | quickstart 已列场景、隔离条件和采样步骤。 | 全部自动化通过后单独编写 acceptance.md，当前不创建。 |
| T068 | 已保留红测和修复独立历史。 | 待 G6、独立评审、流水线版本与负责人手验及登记。 |

红测 5cfb368 复现 16 项失败、1 项通过，160a20c 修复后 17 项通过。b35e1a3 补实际客户端与现场脚本。成员 BFF 定向 216 项通过，八模块 926/991（93.44%），另计计量器与增补用例。045 3c74430 的 settings/main 内存组合验证 12 项配置检查、29 项路由回归及两次 ASGI 请求，不计入联合树验收。Ruff 检查和格式通过，定向 Pyright 无错误，有既有及动态类型警告。

11e4a02 补原始域引用用例。相对 0991a13，tools.coverage_gate 初次为 33/38，追加用例单独用 coverage run 执行通过。相同生产文件按可执行行并集计算，member_assets.py 新覆盖 112、131–134，变更行 **38/38（100%）**。216、6、1 三组共 223 项不同用例。额外整文件重跑排队时主动取消，不计通过。

## T062 第五轮联合复核

生产基线 `f2b0e8f` 已含 047 的 `31422dd`。复核时 HEAD `bcbe651` 仅多出 046 文档。本次补齐 T062，累计 **61/68**。复核主协调提供的 `/tmp/b1r5.MbGTCk/results` 与下列同名日志，未重复运行全量。临时目录只作本机定位，脱敏结果如下。

| 离线范围 | 证据与判定 |
| --- | --- |
| 单元与契约 | bfffinal 1770 通过、28 未选、10 警告。pycore 初次退出 4，采用 pycorefinal 重跑 56 通过。web6 共 75 文件 651 项通过，ui5 共 4 文件 24 项通过。未选项不计入通过数。 |
| 类型、静态与构建 | tscheck、tsc6、ruff6、fmt6、lint6、build6、uibuild 退出 0，pyright6 为 0 错误、1119 警告。components 日志通过，补丁检查采用主协调在相同工具、登记与锁定版本主树的通过记录。 |
| 浏览器 | settings、personas、members、my-data、custom-properties 五份 -final 均退出 0。members-final 在 390 与 1280 各通过两份原型及四组权限的断网对照。 |

使用 tools.coverage_gate 的 read_python、read_lcov、changed_lines、check_diff 在内存复算。以 web6cov/lcov.info 对应 apps/web，snapcov.json 中仅替换 delta.json 包含的 adapters/om_my_data.py 与 app/my_data.py。以各基线到 f2b0e8f 的零上下文 Git 差异统计可执行变更行。047 范围为 features/members 与 BFF 八个成员模块。

| 对照基线 | Web | BFF | 联合覆盖 | 其中 047 Web 与 BFF |
| --- | ---: | ---: | ---: | ---: |
| main 合并基线 cc488f1 | 1691/1765 | 3053/3230 | 4744/4995（94.97%） | 303/316 与 907/965 |
| 第五轮起点 9f492f5 | 124/127 | 143/147 | 267/274（97.45%） | 40/40 与 1/1 |

两组均达到 80%。本次仅核对 CI 配置及交付入口。`.github/workflows/ci.yml` 第 102–105 行合并 Python、Web、UI 和 Bash 报告，第 147–182 行构建 BFF、Web 和前端依赖镜像，Syft 生成 CycloneDX 清单，按 tools/license-allowlist.yaml 检查许可，Grype 和 Trivy 对可修复的严重漏洞设失败门禁。该工作流未调用离线打包。独立入口为 Makefile 第 90–91 行 offline-package、tools/offline_package.py 和 deploy/offline/install.sh。镜像、SBOM、许可及漏洞扫描、真实依赖、实际 CI 和离线交付均未在本次执行，G5 全套放行及产物核验保留至 T066。

## B1-R5-047 第五轮离线交接（联合前记录）

基线 9f492f5。新增 11 项，累计 60/68。本轮仅按完成的编写和离线验证勾选，真实执行集中在 T063–T065。见 [第五轮选择器与任务映射](quickstart.md#第五轮复验基线-9f492f5)。

- T001。045 公共审计 13f896f → fd811c0 与 e6a0583 → 2ca07bd 已进入基线。已对照 045 contracts/integration.md 公共装配、返回栈及 042 领域规则，核对 om_client.py 的目录白名单、scope_search_filter 和 test_settings_domain_scope.py。D2、D5 正反例见 test_members_users.py、test_members_asset_scope.py、test_members_joint.py。e3fe090 将 8 项联合门禁从显式选择迁入默认发现，改名后单独复跑通过，契约目录默认收集 517 项中按名称命中全部 8 项。生产预算与混合搜索实证另设门禁。
- T011。df31a79 → 95c5b45。正式审计经包装器漏记已知计数，红测 6 失败、1 通过。删除签名探测后七路通过。七路由及联合契约 112 通过，草案 7 GET、20 个 Schema 静态检查通过。核对会话、授权范围、拒绝、超时、取消、故障与脱敏追踪。拒绝沿用公共错误，no-store 按 T005 校验成功响应。实际日志采集待 T063。
- 跨区回归。59049f6 → 9db0889。两个失败用例先提交，修复同代活动名单、候选与详情的重读和迟到隔离。046 需经 DirectMembers 透传 epoch、signal，045 保持宿主与装配权。未放开管理写。
- T015、T025、T038、T051。a503a4f 四份 BFF 预约脚本离线收集 20 项，游标与审计辅助逻辑内存自测 3 项通过。T016、T026、T039、T052。453ce4b、79c1c26 统一复用 tests/e2e/members.spec.ts，收集 32 项。两类均未实跑，需独立观察人、获准的账号、故障夹具与窗口，逐项前置见 quickstart。
- T060。tests/e2e/members.offline.mjs 断网 Chromium 对照两份原型与本树构建版，宽 390、1280 各四组权限，标题、文案、禁读、键盘、焦点和面板宽度通过。未复用原型代码或示例数据。
- 联合前 T062 部分。Web 定向 59 通过，行覆盖 302/316。路由专项 31 项行覆盖 89.86%。共享锁串行复测 BFF 定向 235 项通过，047 模块行覆盖 904/965（93.68%）。以 9f492f5 为基线，tools.coverage_gate 41/41。早期含装配的覆盖组完成 232 项后受限沙箱的同步 TestClient 等待被中止，另在允许进程间通信的本地内存客户端复跑 test_settings_composition.py 两项通过。各组有重叠，不合计为整仓通过。Web 构建、类型、预约 TS 严格检查、客户端生成一致性、ESLint、Prettier、Ruff 通过。定向 Pyright 0 错误、15 警告。未改 CI。

### 第五轮未完成任务与证据要求（历史）

- T054 依赖受信上限和真实混合搜索证据。main.py 仍为 timeout=None、mixed_verified=False，未找到 member_deadline 生产提供端。单次网络等待值或请求头不能替代。D5 内存通过不等于本人权限下的真实命中、分片、精确总数和稳定排序已证实。
- T063 待预约核对真实委托、撤权、审计、目录及字段。T064 待预算、混合读取和真实路径、分页、索引故障及 048 范围核实。T065 待 046 授权变化、048 联验和浏览器窗口，须覆盖 22 个场景及关系快照，收集数不能替代执行数。
- T066 需最终集成提交、完整自动化和 CI 证据。T067 仅在上述完成后编写 acceptance.md。T068 待独立评审、构建版本与产品负责人手验。

## B1-R4-047 第四轮离线交接（历史）

基于 c4f4f2a。新增完成 T007、T012、T048 三项离线测试与静态核对，累计 49/68。真实环境、公共基线放行及手验仍待办。

- T007、T012。1d65435 → 1cb380e 验证审计计数，5ae0888 → 69e7733 统一七路准入与业务 503 脱敏边界。保留第一轮 3de35bf 红测。七个 GET、20 个 Schema、会话与生成一致性已核对。0398703 新增显式联合门禁 verify_members_joint.py，原基线 5 失败、3 通过，缺少公共行数、出站脱敏和别名例外。仅在独立进程加载 045 提交 2ca07bd 的 audit 和 om_client 后，8 个门禁及联合审计、分页、准入等共 25 项通过。复现命令见 quickstart。已验证该增量的离线契约，合并后仍须直接复跑。
- T001、T011。40bb372 → 6f711ff 和 6a6985b 覆盖受信截止点、无配置、伪造头、非法配置、超时、断连与逐请求撤权。当前分支公共模块仍缺增量，未核准时限，也未发现受信入口赋值，默认不开放聚合。045 维护组合点及公共客户端。入口与审计约定见 contracts/integration.md。
- T048。1cfb8e1 → 1737f0b 拒绝将未知 owner 类型算作空。6a6985b 核对仅关注反例。test_members_asset_scope.py、test_members_asset_pages.py 与联合门禁覆盖同组及同条归属、类型减列、纯标签、无域页、别名、原排除项、唯一领域注入、分片和跨页。T054 仍待实证，mixed_verified=False。
- 8ffddc7 验证 046 真实表单换页失败禁用提交、重读和草稿恢复，复跑详情失效与旧身份隔离。c8f59e9、144f4d0 新增预约脚本。BFF 四文件只收集 10 项，Playwright 只发现 12 项。撤权前后审计、真实游标与分片、实际浏览器及管理员、写后读回、窄屏和快照均未核实，T015、T016、T025、T026、T038、T039、T051、T052、T060、T063–T068 保持待办。
- T062。BFF 定向 178/178，行覆盖 93.69%。Web 联合 50/50，行覆盖 94.80%。本轮变更行覆盖 21/21。类型判断整理后 33 项定向复跑通过，不重复相加。Web 类型、构建、生成客户端一致性、ESLint、Prettier、Ruff 通过。定向 Pyright 0 错误、79 警告。仓库全量、最终覆盖、SBOM、许可、漏洞及离线交付尚无本轮完整证据，未改 CI。047 前端测试已在 __tests__，无需搬迁。

## B1-R3-047 第三轮离线交接（历史）

基于 214d645 和《Phase2-第一批第二轮集成与任务审核》。本轮勾选 T010 与 T061，累计 46/68。现场与手验继续待办，以下结果仅覆盖本区定向离线检查。

- T010。d1ae9a0 → cfdf985 在可见性过滤前核对上游总数与唯一 UUID 集合，空中间页仍续读。d2b1e5e → 67f32f5 覆盖慢会话、断连、同步解析耗尽预算和跨页取消。鉴权起计，重放及跨区只读调用检查同一截止点。内存测试时限不用于生产，未批准时继续禁用。规模、性能与真实客户端重试时限仍由 T064 验证。
- T007、T011、T012。6097100 → cb86bc9 在 test_members_api.py 用内存 OTel 验证成功、拒绝和未知的指标仅用操作、状态、可核实性分类。结构化日志通过 trace_id 关联公共审计，成功才有已确认行数。公共事件行数及出站跟踪脱敏链路待 045 联验，三项保持待办。
- 046 交接。4672910 → f446a30、e2fd97e → ba47283 实现候选 onReadyChange，检查当前页重读、换页、失效、卸载、跨页草稿和旧详情不能覆盖新拒绝。046 需在编辑器使用状态，完整关系判定及写门禁仍由 046 负责。
- T048、T054。b457fea → 126bc73 核对 048 相同组及领域，拒绝用空白或残缺领域证据判空。基线尚未给 dataAsset 增加无域 page 条件，等待 045 的公共策略和真实搜索完整性证据。T001 尚未完成，保持 mixed_verified=False。
- T061。49e79d9 用联合 FastAPI 挂载表对照七个 GET、042 外壳和 006 资产路由、正式契约及生成客户端，042 的 persona_id 与公开 personaId 仅参数变量名不同。未改写既有测试。BFF 定向 144/144，行覆盖率 93.51%。Web 联合 38/38，行覆盖率 94.80%。相对 214d645 的变更行覆盖率 100/101（99.01%）。Ruff、ESLint、Prettier、Web 类型及生成类型一致性通过，定向 Pyright 0 错误、110 警告。上述不代替 G1 整体联审、真实委托或全量 CI。

## B1-R2-047 第二轮离线交接（历史）

本轮基于 fead068，第一批采用同一 PR，由主协调统一集成。045 独占 App、外壳和 main.py。T018 在本区只提供 `api.members.create_runtime`，测试通过联合 Services 组合，不代表生产环境已开放。下方保留原计划路径。浏览器测试按仓库约定统一在 tests/e2e/members.spec.ts，契约检查集中在 services/bff/tests/contract/test_members_api.py。

- 0985776 → 80afc4e、74775d5 → 5dc3946、5cbd25f → e37c304。已用 045 公共会话与审计、046 完整目录及授权后判重，检查入口和逐请求资格、审计 Schema、入口追踪脱敏与不可核实结果。5e52c05 覆盖 045 组合后撤权入口。公共审计独立行数字段、出站日志及指标的全链路证据仍不足，T007、T010–T012 保留待验。
- 279d3b4 → 7d74bda、fa56091 → c815b06、ccaba05 → df4addc、4b22a44 → 40bc0dd。验证真实设置宿主、内层 Esc、搜索与分页恢复、失效清理、跨身份旧通知、团队精确路径及资产摘要撤权。3b05228 复用 046 的名称展示，89266d5 按项目约定移动测试，保留全部用例与原覆盖规则。T014、T024 等以本区 __tests__ 和联合宿主的内存测试为据，现场登录及写后验收尚未执行。
- 8d08f40 → b25db31、a11851c。对照 048 所有权，验证完整可见组、域和授权、五类分配、用户字面搜索、跨索引重复与摘要置换。T047 的非组、越权和互斥响应在契约测试和 test_members_tree.py 分层断言。T048、T054 保留阻塞，公共 dataAsset 别名尚缺无域 page 条件，按 quickstart 复现。T001 仍待公共策略完整交付。
- 33b11ab 只完成 9 个预约用例的离线发现，未启动浏览器。真实委托、账户切换、写入及读回、索引与审计对账、性能和完整现场回归均未通过，不勾选相应任务。E2E 的独立 tsc 缺少 @types/node，未改依赖或放宽配置。006 的空白关键词契约差异归联合基线跟踪，本轮未改动其测试或接口。T060–T068 和 acceptance.md 仍按原门禁执行。

- 60fdd00 覆盖真实设置菜单到团队的返回焦点及旧身份通知隔离。本轮定向 BFF 118/118，行覆盖率 93.00%。Web 联合测试 35/35，行覆盖率 94.07%。相对 fead068 的变更行覆盖率 97/103（94.17%）。定向 Ruff、Pyright、ESLint、Prettier、Web 类型与生成客户端一致性检查通过。上述结果仅针对离线范围。

## 第一轮分支离线交接（历史）

- 正式契约增量 f66830d，路由失败用例 3de35bf，首次转绿 c600dba，重构 2e23c7d。七路的成功、失败、参数和会话断言集中于 services/bff/tests/contract/test_members_api.py，按路径参数化，覆盖 T005、T022、T035 和 T047 的部分用例。分页、断连和预算联合该文件与 test_members_paging.py 复跑。团队树、组资产分别拆到 app/member_tree.py、app/member_assets.py。
- 目录、候选和详情从 85914a1 到 cff5e59，团队与资产从 17c5826、e4e5f2e、b9e6f17 到 c3c09ec、c4a5484、4f176bf。撤权、返回、预算与引用修复各有独立失败测试提交。045、046、006 接入见 [组合函数与门禁](contracts/integration.md)。T020、T033 勾选仅指本区导出和宿主协议夹具，实际挂载及写后通知联验未放行。
- 后端截至 0d5cfba，定向 91 项通过，成员模块行覆盖率 89.98%。前端截至 b6898de，定向 17 项通过，成员模块行覆盖率 93.18%。Ruff、Pyright、ESLint、Web TypeScript 及生成类型一致性通过。复跑范围见 [quickstart](quickstart.md)，不代表全仓差异覆盖率、构建或 CI。
- T001、T007、T010–T012 等保留未勾选。公共审计回调已有读、拒绝和失败夹具，公共事件与指标仍待联验。缺批准预算或组合依赖时禁用，混合索引别名和真实深页能力未验证。断连仅在本区聚合读取内模拟，尚无全链路耗时证据。其余未勾选项包含部分已实现但未完成整项验证的工作，跨区、完整原型交互、真实集成和手验仍受 G1–G6 约束。未生成 acceptance.md。

## Format & Path Conventions

路径相对本工作树根。每条任务按编号执行，[P] 仅允许在同一批次、前置条件完成且文件互不冲突时并行。已有共享只读验证见验收记录。其余真实专项待预约，集群与真实依赖只在获批窗口串行使用。

**提交顺序**　先评审并增量提交正式契约。每批先写测试，在目标行为缺失处确认红灯并单独提交，再提交最小绿灯实现，最后测试保护下独立重构。未实现的端点保留失败证据，按故事分组复跑，最终全绿前禁止合并。缺陷先单独提交复现测试。环境未就绪不算红灯证据。仅检查测试文件存在不算通过。

## Phase 1: Setup（接入准备）

- [X] T001 核对 specs/047-members/contracts/integration.md 与 045 工作树 specs/045-personal-settings/contracts/integration.md 的注入、目标、返回栈和 epoch 协议，确认 045 基础接入点及共享文件编辑顺序，由 045 先提交公共读写及拒绝审计失败测试并完成实现，047 与 048 先向 045 提供 D2、D5 正反例，045 交付 042 规则表、公共领域策略与回归测试。未到位时关闭相关能力，阻断依赖实现与真实联验
- [X] T002 [P] 在 specs/047-members/quickstart.md 补齐 D1–D4 的夹具矩阵，标记 044 和其他来源、四种权限、未知及撤权、多父图、同名异 ID 和 046 Q3 的独立预期
- [X] T003 [P] 在 specs/047-members/research.md 列出 G1–G6 验证输入，按 D5–D6 与 048 约定同一组、领域、类型、分片和跨窗口样本，登记 045、046、048 联验依赖及待预约状态

## Phase 2: Foundational（阻塞全部故事）

- [X] T004 按 specs/047-members/contracts/members.yaml 评审后仅提供本区路由增量，由主协调串行合入 contracts/openapi/bff.yaml，逐操作显式 security: [{session: []}]，复用 Error 并校正引用，确认七个 operationId 唯一，保留 006、042 路径及其他分区变更
- [X] T005 [P] 在 services/bff/tests/contract/test_members_api.py 参数化七个 GET 的失败契约测试，对照 FastAPI 和正式 Schema 核验 200、401、403、404、409、422、502、503、504、成功 no-store、无写方法、拒绝纯 Bearer 和伪造身份，按操作可独立运行。验证 503 三个 code 的白名单及拒绝未知值，对照 specs/047-members/contracts/integration.md 的恢复策略。按操作适用条件触发错误，409 行为只测续页上下文失效
- [X] T006 [P] 在 services/bff/tests/unit/test_members_paging.py 先测 limit 为 integer、minimum: 1、maximum: 100、default: 20，after 与 next 为 string、minLength: 1、maxLength: 512、pattern: `^[A-Za-z0-9_-]+$`，覆盖空中间页、重复游标、篡改、换身份及前缀变化。用可控单调时钟先测双期限取早、单期限、期限缺失、跨页耗尽、断连取消后零新增调用
- [X] T007 [P] 在 services/bff/tests/unit/test_members_audit.py 先测复用 045 公共审计的读取、拒绝和失败事件符合 contracts/schemas/audit-event.json，断言受信主体、租户、调用方、令牌来源、授权依据、目标范围、结果及 trace 关联和日志、指标、异常无原始查询、个人资料、凭证
- [X] T008 核对 T005–T007 失败原因并提交红灯后，本树仅按本区契约增量运行 pnpm --filter @contexture/ts-api generate 和 pnpm --filter @contexture/ts-api check，核验 packages/ts-api/src/bff.d.ts 七个操作与旧调用兼容，冲突按合并后契约重生成
- [X] T009 在 services/bff/src/contexture_bff/app/member_models.py 建立额外字段禁止的白名单投影（additionalProperties: false）。UserRef、TeamRef、RoleRef、MemberDomainRef、PersonaLabel 必填 id（string, format: uuid）、type（分别 const: user、team、role、domain、persona）、name（string, minLength: 1），可选 displayName 和 fullyQualifiedName 同为 string, minLength: 1。PersonaLabel 另必需 disambiguate: boolean。关系成功 state=ready 且含 value，失败 state 枚举 denied、unavailable 且无 value
- [X] T010 在 services/bff/src/contexture_bff/app/member_paging.py 实现 T006 的约束与版本化 base64url 游标，按租户、身份、资格、操作、规范化 q、limit、路径、目标、适用领域和可见 ID 前缀重算 SHA-256，重新授权后取 limit+1，非法 422、失效 409、无进展或超预算报错。成功页必需 items，可选 next，不暴露上游游标或 total。按 specs/047-members/data-model.md 共享单调截止点，包含鉴权、重放与重试，缺预算不启动，超限取消并返回 504
- [X] T011 在 services/bff/src/contexture_bff/api/members.py 建立仅会话的 /bff/v1/members 路由边界，复用 api/deps.py 的 WebContext、统一错误和 no-store。复用 045 在 services/bff/src/contexture_bff/audit.py 提供的 read 与 authz_deny 事件，含租户、人、客户端、令牌来源及标识、授权依据、资源与返回行数，关联脱敏 OTel 日志、耗时、调用数和错误，禁止沿用 write 动作。按接入协议分别返回 members.not_configured、members.access_unknown、members.unavailable，禁止通过原始异常文本判定
- [X] T012 在 services/bff/tests/contract/test_members_api.py 复核 G1 静态契约、会话限制及生成一致性，验证 T005 已有错误边界，复跑 T006、T007 并在 services/bff/src/contexture_bff/api/members.py 重构共用错误边界，保留七个待实现行为的红灯记录

## Phase 3: User Story 1 - 从设置进入获准查看的目录（P1，MVP）

**目标与独立测试**　用 045 宿主及受控分区内容执行 V1。两种入口 × 四种权限均正确，返回可恢复、撤权和切身份无残留。先检验投影防漏，再用 US3、US4 实际响应闭合场景 5–6。

### 红灯测试

- [X] T013 [P] [US1] 在 services/bff/tests/unit/test_members_access.py 验证 personal 前置、User 与 Team 独立三态、对象条件、伪造身份、042 导航与 OM 管理分离，团队单权和用户未知时禁止名单、数量、个人引用及推断提示
- [X] T014 [P] [US1] 在 apps/web/src/features/members/__tests__/MembersSection.test.tsx 覆盖菜单及直达、默认标签、拒绝、503 待配置联系管理员、依赖失败局部重试、判权未知清历史与缓存、切换重置、内层 Esc、焦点恢复、切身份清栈和迟到响应
- [X] T015 [P] [US1] 在 services/bff/tests/integration/test_members_access.py 编写真实本人委托、策略撤回、会话失效与审计关联测试，覆盖 045 入口摘要和请求重判，执行待预约
- [X] T016 [P] [US1] 在 tests/e2e/members.spec.ts 编写桌面和窄屏八条路径、重登、无来源关闭及双管理员边界检查，执行待预约

### 最小实现与重构

- [X] T017 [US1] 在 services/bff/src/contexture_bff/app/member_access.py 实现 resolve_member_access(ctx)，以本人委托分别判定 memberUsers、memberTeams 的 visible、denied、unknown，按 OM 管理身份或明确允许的 ViewBasic/ViewAll 判断，实体和关系再核，拒绝 403、未知 503
- [X] T018 [US1] 在 services/bff/src/contexture_bff/api/members.py 逐请求先调用 045 require_personal(ctx) 再复核资源与目标，禁止回调 access HTTP。047 导出路由、判定函数和运行时工厂。045 独占 services/bff/src/contexture_bff/main.py 装配与入口判定注入，主协调串行集成。
- [X] T019 [US1] 在 apps/web/src/features/members/MembersSection.tsx 实现 SectionContext 适配、initialTeamId 与 userId 互斥分流、优先用户标签、受限及错误态，按 specs/047-members/contracts/integration.md 的 code 表清理、提示和恢复，未知错误封闭。用 epoch、signal、序号隔离响应，切标签清筛选选择，remember/restored 仅恢复有效位置，退出清缓存
- [X] T020 [US1] 在 apps/web/src/features/members/index.ts 导出 MembersAdapter 和 MembersSection，由 045 独占 apps/web/src/App.tsx 和外壳的注册、注销，047 仅提供导出和 T014 的宿主协议测试，沿用 pushLayer、返回与焦点协议，未接通内容不伪造空目录
- [X] T021 [US1] 复跑 T013–T014，绿灯后在 apps/web/src/features/members/MembersSection.tsx 合并失效清理分支，对照 specs/047-members/prototype/index.html 的 members 和公共评审栏权限切换检查 V1，记录待联验的真实内容

## Phase 4: User Story 2 - 搜索成员并辨别授权来源（P1）

**目标与独立测试**　用已知两页以上目录和独立入口夹具执行 V2、V3。可见集合一致，直接与继承五类组合正确，候选跨页保留，详情不接受入口提权。

### 红灯测试

- [X] T022 [P] [US2] 在 services/bff/tests/contract/test_members_users.py 为 listMemberUsers、getMemberUser 各写成功及失败测试，核验 q、分页、必填 userId（string, format: uuid）、缺 teams、分块错误、无邮件与非法参数
- [X] T023 [P] [US2] 在 services/bff/tests/unit/test_members_users.py 先测 045 公共规则下 /users 不注入浏览域且保留委托，覆盖非 Bot、未删除、异源、空中间页、中文与字面特殊字符、Unicode casefold、五类分配、跨页重名和隐藏来源
- [X] T024 [P] [US2] 在 apps/web/src/features/members/__tests__/MemberDirectory.test.tsx 先测输入法组合、清空、域切换、旧请求逆序、无匹配、跨页增删候选、失败保留草稿及三入口详情和返回。先测 046 成功后失效受影响 UUID、旧响应不得回填、重新读取失败、跨 epoch 拒绝和未打开项重读
- [X] T025 [P] [US2] 在 services/bff/tests/integration/test_members_users.py 编写真实 OM 用户游标、切域前后目录及权限读取范围、字段权限、继承来源及无新增建档的对账测试，执行待预约
- [X] T026 [P] [US2] 在 tests/e2e/members.spec.ts 编写从 046、用户及团队进入同一详情、移除直接关系仍保留继承、撤权拒绝的联验，执行待预约

### 最小实现与重构

- [X] T027 [US2] 在 services/bff/src/contexture_bff/app/member_models.py 定义 MemberRow 必含 user、可选 teams，MemberDetail 必含 user、teams、roles、personas，可选 description。RoleSet 与 PersonaSet 必含 direct、inherited 数组，继承 Persona 必含 persona 与 sources 数组，缺失关系不可补空
- [X] T028 [US2] 在 services/bff/src/contexture_bff/adapters/om_members.py 复用本人 OM 客户端沿 after 读 /v1/users?isBot=false 及 UUID 详情，仅用 045 已登记的公共目录策略，目录不附领域，排除已删除及不可见记录，分块读取关系，禁用 044 服务身份和建档入口
- [X] T029 [US2] 在 services/bff/src/contexture_bff/app/members.py 实现去首尾空白、空串等同全部、姓名或用户名不区分大小写的字面子串筛选，授权后按 UUID 去重续页。分列直接和继承，来源只连可见所属 Group 的匹配默认值，消费 046 完整授权集合判重结果，将 nameCollision 映射为 disambiguate，无法判重标 unavailable
- [X] T030 [US2] 在 services/bff/src/contexture_bff/api/members.py 接入 GET /users 与 /users/{userId}，校验 T022 的入参，处理部分失败、对象失效和受限投影，复跑 T005 对应两项
- [X] T031 [US2] 在 apps/web/src/features/members/MemberDirectory.tsx 接入生成客户端与用户标签，显示名称、用户名和可见团队，处理组合结束检索、翻页、清除、无匹配、重试及有效范围内返回
- [X] T032 [US2] 在 apps/web/src/features/members/MemberDetailDialog.tsx 实现 userId、onClose 只读详情，安全显示姓名标识、简介、团队、角色与 Persona 分列。重名同时展示显示名和固定名，二者相同仅一次，无显示名回退固定名，失败分区可重试
- [X] T033 [US2] 在 apps/web/src/features/members/MemberCandidateList.tsx 实现 selected、onChange、disabled 受控候选，按 type + OM UUID 保持跨页选择。在 apps/web/src/features/members/index.ts 导出候选和详情并接入 045 openMember(userId)，导出 invalidateMemberDetails(epoch, userIds) 按接入协议取消、失效并重读，046 持有名单完整性且成功改成员后负责调用。未交付时阻断跨区验收
- [X] T034 [US2] 复跑 T022–T024 及已接通行为，绿灯后在 apps/web/src/features/members/MemberDirectory.tsx 提取共用查询逻辑供候选复用，对照 specs/047-members/prototype/index.html 的 memberInfo、memberChoices 及 Q3 复核 V2、V3

## Phase 5: User Story 3 - 沿团队树核对成员（P1）

**目标与独立测试**　V4 用两个父级、两个组、同名与跨组用户验证路径和并集。隐藏最后一条完整父路径后该节点出现零次，未获用户权时无成员痕迹，无需资产能力。

### 红灯测试

- [X] T035 [P] [US3] 在 services/bff/tests/contract/test_members_teams.py 分别覆盖 listMemberTeams、getMemberTeam、listMemberTeamUsers 的请求、响应与拒绝。teamId 为 string, format: uuid。parentPath 和定位 path 可选，成员 path 必需，均为 UUID 数组，style: form、explode: false、minItems: 1、uniqueItems: true，指定 path 末项必须等于 teamId
- [X] T036 [P] [US3] 在 services/bff/tests/unit/test_members_tree.py 先测 045 公共规则下 /teams、/users?team 和权限请求不附浏览域且保留委托，覆盖 Q5 多父边裁剪、同父重复、只剩孤儿、环、过期路径、空中间页、组关系复核、同名异 ID、跨组跨页并集及不可推断计数
- [X] T037 [P] [US3] 在 apps/web/src/features/members/__tests__/TeamDirectory.test.tsx 覆盖按路径展开收起、045 按 ID 定位、默认值的空与失败、重名、详情返回、成员撤权、仅团队权不发成员请求
- [X] T038 [P] [US3] 在 services/bff/tests/integration/test_members_teams.py 编写真实多父关系、授权边、空页游标和用户可见交集核验，执行待预约
- [X] T039 [P] [US3] 在 tests/e2e/members.spec.ts 编写 V4 与 V1 场景 5–6 的树和名单部分，核对网络响应、可见文本、链接及可访问名称，执行待预约

### 最小实现与重构

- [X] T040 [US3] 在 services/bff/src/contexture_bff/app/member_models.py 实现 TeamNode 必含 team、teamType（enum: BusinessUnit、Division、Department、Group）、path（T035 约束）、hasVisibleChildren: boolean。TeamDetail 必含 node、defaultRoles，仅 Group 必含 defaultPersona，其他类型禁止，确认未设为 ready + null，禁止原始人数和子级数
- [X] T041 [US3] 在 services/bff/src/contexture_bff/adapters/om_members.py 经 045 公共目录策略由 parentTeam=Organization 起按已核实父名逐层读取直接子团队，用真实组名和 isBot=false 取成员，续读 after 到真实末尾，分取 defaultRoles 和组 defaultPersona
- [X] T042 [US3] 在 services/bff/src/contexture_bff/app/members.py 从首层逐段核验授权边，同父按 ID 去重、跨父保留，未传路径定位首条完整路径，指定路径失效返回不可用，不另选或提升节点。仅可见孩子触发展开，按路径检测环，请求内复用邻接页
- [X] T043 [US3] 在 services/bff/src/contexture_bff/app/members.py 对业务单元、分部、部门汇总可见下级组，按组 ID 只读一次，复核组员关系并按用户 ID 去重分页，组织标题不汇总。仅团队权或用户未知时禁止个人引用、数量和名单请求，部分可见仅投影获准引用
- [X] T044 [US3] 在 services/bff/src/contexture_bff/api/members.py 接通 GET /teams、/teams/{teamId}、/teams/{teamId}/users，落实 T035 逗号路径校验及单体复核，成员需双权，复跑 T005 对应三项
- [X] T045 [US3] 在 apps/web/src/features/members/TeamDirectory.tsx 接入团队标签和 initialTeamId，按路径维护展开、分页、焦点和选中，展示类型、默认角色、仅组默认 Persona 和含下级提示，按权加载名单并调用 openMember，失败清理失效选择
- [X] T046 [US3] 复跑 T035–T037 及 V1 防漏断言，绿灯后在 apps/web/src/features/members/TeamDirectory.tsx 分离路径状态与实体详情，对照 specs/047-members/prototype/index.html 的 teamNode、showTeam、teamDirectory 验证 Q5、默认值和返回

## Phase 6: User Story 4 - 查看团队拥有的资产（P2）

**目标与独立测试**　V5、V6 用已知 Group、领域和检索响应分别核验所有权、分页、只读摘要及真空、失败、不可核实三种结果。可独立对照预期，随后与 048 联验。

### 红灯测试

- [X] T047 [P] [US4] 在 services/bff/tests/contract/test_members_assets.py 为 listMemberTeamAssets 和 getMemberTeamAsset 分别测试 teamId、assetId（string, format: uuid）、必填 path 沿用 T035、非组拒绝、已撤权、摘要无个人泄露与互斥响应
- [X] T048 [P] [US4] 在 services/bff/tests/unit/test_members_asset_scope.py 编写 006 类型减列、同条 owner 的 type 和 ID、同名、个人拥有、关注、父子域、兄弟前缀、无域页面、纯标签和混合检索反例，向 045 提供 dataAsset 别名、仅无域 page 例外、原 must_not 保留及禁止二次注入的回归样本
- [X] T049 [P] [US4] 在 services/bff/tests/unit/test_members_asset_pages.py 先测超 10,000、跨索引重复、排序丢失、总量不精确、分片部分失败、合成零、超时及 ID 替换。分别覆盖非零候选全部合法排除、中间空批后续有效、归属证据缺失及索引与权威数据矛盾
- [X] T050 [P] [US4] 在 apps/web/src/features/members/__tests__/TeamAssets.test.tsx 验证非组无入口、当前组只读摘要、切域成败、后页重试、受限个人负责人、故障不伪空及迟到响应隔离
- [X] T051 [P] [US4] 在 services/bff/tests/integration/test_members_assets.py 编写真实索引授权、跨窗口排序、分片完整性、组归属和摘要复核测试，执行待预约
- [X] T052 [P] [US4] 在 tests/e2e/members.spec.ts 编写与 048 同身份同领域对账、仅团队权摘要保护、管理员无写入口及前后关系快照校验，执行待预约

### 最小实现与重构

- [X] T053 [US4] 在 services/bff/src/contexture_bff/app/member_models.py 定义 TeamAsset 必填 id（string, format: uuid）、fqn 和 name（string, minLength: 1）、entityType（enum: table、storedProcedure、databaseSchema、database、chart、dashboard、dashboardDataModel、pipeline、topic、container、directory、file、spreadsheet、worksheet、searchIndex、mlmodel、dataProduct、metric、glossaryTerm、tag、apiCollection、apiEndpoint、page），可选 displayName（string, minLength: 1）。TeamAssetSummary 必含 asset、domains、teams，可选 users。MemberAssetPage 仅 ready + items 允许可选 next，unverified 只含 state
- [ ] T054 [US4] 在 services/bff/src/contexture_bff/adapters/om_members.py 复用 006 读取能力，以本人调用混合 dataAsset 查询，按组 owner ID、有效记录及 T053 白名单限制。只调用 045 已验证的混合领域策略，全部领域只解除域限制，选域匹配本域、点分后代或无域 page，不套纯标签豁免，不重复叠加过滤
- [X] T055 [US4] 在 services/bff/src/contexture_bff/adapters/om_members.py 处理 from=0、track_total_hits=true、稳定排序和重复 search_after 参数。检查 timed_out=false、分片总数大于零且全部成功、精确总量、命中和排序一致。完整遍历原始命中对齐精确总数后，零命中或非零候选逐项合法排除且可见集合为空才报空，已知故障报错，缺证据、数据矛盾或降级返回 unverified，禁用缺失总数回退零
- [X] T056 [US4] 在 services/bff/src/contexture_bff/app/members.py 限定完整可见路径上的 Group，同一 owner 必须 type=team 且 ID 匹配，重核权限、删除、领域与类型，跨页按资产 UUID 去重。通过核实结果定位类型和 FQN，调用 006 AssetReader.summary 单体免域读取，重验 ID、归属和授权，用户权不足省略 users
- [X] T057 [US4] 在 services/bff/src/contexture_bff/api/members.py 接入 GET /teams/{teamId}/assets 和 /teams/{teamId}/assets/{assetId}，拒绝失效路径与越权直达，复跑 T005 对应两项及全部七个操作
- [X] T058 [US4] 在 apps/web/src/features/members/TeamAssets.tsx 实现名称、标识、类型和只读摘要，在 apps/web/src/features/members/TeamDirectory.tsx 仅为组挂载。切域成功清页和选择，失败保留原范围，局部重试保留有效区域，无法核实时提示“暂时无法核实团队资产”，禁止编辑或关注
- [X] T059 [US4] 复跑 T047–T050 和 US1 受限引用断言，绿灯后在 apps/web/src/features/members/TeamAssets.tsx 分离列表与摘要状态，对照 specs/047-members/prototype/index.html 的 showTeam 检查 V5、V6 与 FR-018

## Phase 7: Polish & Cross-Cutting Concerns（放行前）

- [X] T060 [P] 在 specs/047-members/quickstart.md 补齐具体测试选择器及复验步骤，按 specs/phase2-prototypes/batch-1/review.html 和分项原型核对桌面、窄屏、键盘、文案与权限。评审栏仅用于对照，示例数据和原型代码不得进入产品
- [X] T061 [P] 在 services/bff/tests/contract/test_members_api.py 复核 G1 七个操作的正式契约与 FastAPI、生成类型、现有 042 和 006 路由兼容性及无新增写入口。缺陷先补失败用例并独立提交
- [X] T062 按 specs/047-members/quickstart.md 和 G5 保存脱敏自动化证据，运行类型、构建、静态检查、单元、契约和离线全量测试及基于合并基线的变更行覆盖率 ≥80% 检查，核对 CI 的 SBOM、许可、漏洞和离线交付，本步未含待预约的真实依赖，全套通过另在 T066 判定
- [ ] T063 待预约串行执行 services/bff/tests/integration/test_members_access.py 和 services/bff/tests/integration/test_members_users.py，联同 045、046 核对真实委托、撤权、无主动建档、角色来源及 G2 审计链，保存脱敏测试证据，不记录凭据
- [ ] T064 待预约串行执行 services/bff/tests/integration/test_members_teams.py 和 services/bff/tests/integration/test_members_assets.py，按 G3、G4 核对路径、跨页、索引与 048 归属一致性，在测试证据中记录批准时限来源、有效截止点、取消后新增调用为零及首末页、无匹配、多父与深层定位 p50/p95、调用数、峰值内存、取消及超时差距
- [ ] T065 待预约串行通过 make e2e 运行 T016、T026、T039、T052，逐项核对 V1–V6 和 22 个场景，按 tests/e2e/members.spec.ts 等测试输出保留 046 移除后的继承、048 同域对账、切身份缓存清理及查看前后零写入证据
- [ ] T066 按 specs/047-members/quickstart.md 在最终集成版本汇总并复跑全部自动化，核对 G1–G5、CI、八个只读操作及真实依赖测试收集和执行。前期仅留脱敏证据。分组绿灯不等于全套通过，缺证、跳过或环境阻塞不得算通过，记录原因与处理方式，补验完成后再进入 T067
- [ ] T067 在全部自动化验证完成后单独编写 specs/047-members/acceptance.md，写明前置条件、数据准备、预计用时、逐步操作及预期、可复制命令、US/SC 对应、验证版本与全部结果、覆盖率、已知限制及环境阻塞处理、回退路径、日期、验收人、结果及问题栏，保证无需读代码或额外工具即可独立执行
- [ ] T068 按 specs/047-members/acceptance.md 执行 G6，核对测试先行提交历史，PR 中记录独立评审，按宪法要求核实流水线构建版本，负责人手验并登记结论，缺陷先提交复现测试再修复和复验，禁止 squash。任一未通过阻断放行，回退时协调撤去关联入口及相应 Web、BFF 版本，禁止提权、改底座或填入样例

## Dependencies & Execution Order

```text
045 接入约定 → T001 → T002/T003 → T004 → T005–T007 → T008–T012
  → US1 → US2 → US3 → US4 → T060–T062 → T063 → T064 → T065 → T066 → T067 → T068
                ↓               ↓
            046 联验准备     048 同域对账准备
```

主协调对公共 OpenAPI、生成客户端及 main.py 按 045 → 047 → 046 → 048 → 049 串行集成，合并后重生成，分区开发不按此顺序串行。047 禁止自行在 main.tsx、App.tsx 或外壳注册。各故事先并行编写本批测试，合并红灯证据后按编号串行实现，最后复跑并重构。真实集成与 E2E 在故事阶段编写和检查收集，首次真实执行统一排至 T063–T065，最终全套复跑的真实部分也须串行预约。US3 复用 US2 详情，US4 复用 US3 路径核验。可先用测试夹具隔离消费者，不能把夹具结果计作真实联验。045 负责共享客户端、宿主和 042 可选字段，046 负责重名规则及名单写入，047 不承担条件写。

### Parallel Examples

| 阶段 | 前置完成后可并行分配的独立文件任务 |
| --- | --- |
| 准备与基础 | T001 后 T002、T003。T004 后 T005、T006、T007 |
| US1 | T012 后 T013、T014、T015、T016 |
| US2 | T021 后 T022、T023、T024、T025、T026 |
| US3 | T034 后 T035、T036、T037、T038、T039 |
| US4 | T046 后 T047、T048、T049、T050、T051、T052 |
| 收尾 | T059 后 T060、T061 |

## 覆盖索引

| 规格 | 故事场景 | 任务与判定 |
| --- | --- | --- |
| FR-001、FR-002、FR-003、FR-017 | US1 1–6 | T007、T011、T013–T021、T039、T043、T052、T056，V1 / SC-001 |
| FR-004、FR-005 | US2 1–2、US3 4–5、US4 1–2 | T006、T010、T022–T031、T042–T044、T055–T057，V2 / SC-002 及 SC-004、SC-005 |
| FR-006、FR-007、FR-008 | US2 3–5 | T022–T034、T045、T065，V3 / SC-003 |
| FR-009、FR-010、FR-016 | US3 1–5 | T035–T046，V3、V4 / SC-003、SC-004 |
| FR-011、FR-012、FR-015 | US4 1–2、4、6 及全局只读 | T047–T059、T061、T065，V5 / SC-005 |
| FR-013、FR-014、FR-018 | US4 3、5 及全故事异常 | T005、T011、T014、T019、T024、T037、T049–T050、T055、T058–T059，V6 / SC-006 |

T001–T004、T008–T012 是跨故事准备和公共门禁。T060–T068 覆盖原 SC-001–006 的回归、证据和放行。T069–T073、T074–T078 分别补充 SC-007、SC-008。

## Implementation Strategy

**MVP**　完成准备、基础和 US1 后演示入口、分权、返回及身份隔离。仅作接入验收，真实目录和跨区引用核验前不开放未完成分区。

**增量交付**　US2 交付用户目录与 046 复用能力，US3 补齐 P1 团队路径和成员，再交付 P2 组资产。每步按独立测试回归前序。第一批五路并行，公共基础优先。各树只提交本区共享文件增量及生成结果，主协调依赖就绪后串行集成。重型离线检查共用 /tmp/onto-phase2-b1-heavy.lock，真实验证待另行授权和预约。

## 2026-12-21 只读扩展（FR-019–022、SC-007）

- [x] T069 核实五图、确认版摘要与只读边界，修订规格、计划及模型。
- [x] T070 先提交第八个 GET、管理员筛选与可选字段契约、权限和负例红测。并行准备 Web、夹具和跨区失败断言。
- [x] T071 契约红测提交后接入 BFF、类型及 UI，验证筛选分页、来源、缺值和受限身份。
- [ ] T072 复跑原场景与新增双屏场景、跨区返回、静态检查、覆盖率及可用自动化，记录真实依赖限制。
- [ ] T073 更新 acceptance.md 和对照证据，沿用 T067–T068 独立评审与负责人手验。

## 独立团队详情（FR-023–025、SC-008）

- [x] T074 核对 53841cd、两张用户图与确认版 HTML，浏览器走查团队原型，执行 prepare 并更新规格。
- [x] T075 [US1–4] 先验证旧实现不能独占详情，补齐团队箭头、壳层面包屑各层、筛选定位、页签、Esc、个人资料返回的浏览器回归及夹具。
- [x] T076 在现有设置壳和成员分区实现独立详情及返回，复核权限裁剪和焦点恢复。
- [x] T077 重跑新旧双屏场景、跨区脚本及离线检查，记录不具备执行条件的验证。
- [x] T078 更新 acceptance.md 和报告，保留上一版验收记录，本版已完成界面复核和负责人手验。

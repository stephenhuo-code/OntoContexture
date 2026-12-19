# 046 本地开发验证记录

基线 2dd8ba8，规格 ed6862a，方案 f3c1faf，联合稿 741ff97，联审 aaa903b。只对照离线原型的结构、交互及状态。requirements.md 已检查 16/16。测试只用合成数据和内存替身，未运行真实依赖。

## T002 管理写范围核定

2026-12-19 负责人确认 [ADR-0003 第 5 节补充](../../docs/adr/0003-前端架构与管理端策略.md)（2c3a274，第 307–313 行）。G1 仅适用于工作空间设置中通过织境准入且确认为 OM 管理员的本人。浏览器仅经 BFF，使用本人委托身份逐操作核权并审计，只调用现有 OM 公开接口。不得借用管理账号或 042 导航权限。普通用户仅在本人持有范围内切换，不产生角色或数据授权。

| 操作 | G1 范围结论 | 尚未实测的能力 |
| --- | --- | --- |
| 创建 | 通过 | T028 / G2 分验普通创建与带初始成员创建，同名并发唯一，初始关系失败无残留。 |
| 编辑 | 通过，仅显示名称与描述，禁止修改固定名称和删除 | T028 / G2 验证版本前进、条件落库、旧稿拒绝及当前默认项编辑不误清默认。 |
| 成员 | 通过，仅增减直接成员，不变更团队继承 | T039 / G2 验证所有关系写者推进可比较版本，条件落库，双管理员并发无静默覆盖。 |
| 系统默认 | 通过，设置、替换、取消 | T053 / G3 验证所有写者原子比较旧默认并跨记录更新，含无默认起点，过期取消须拒绝。 |

四类管理写继续关闭。各路径仍须验证审批后条件有效性、失败回滚及完整读回。仅目标版本或先读后写无法证明跨记录保护，SC-005 仍阻塞。下文早期轮次的 G1 状态保留为历史记录。

## 初期离线验证

基础契约红测：test_personas_contract.py 共 8 项因缺少七项操作和 PersonaBaseline 失败。

199bdfe → a9b74ab：七操作和模型 8/8 通过。仅在本区增量生成并 check，跨分支最终重生成待主协调。内存夹具复现旧 offset 在 101 条时返回 200 行、仅 100 个唯一 UUID。新路由、授权、审计及目录测试共 25 项红测（缺模块或路由）。前端客户端测试缺少 api.ts，收集失败。045 公共审计尚未联验，测试仅替代输出端。

88edc87 → c3cc518：BFF 定向 33 项、前端读取 4 项通过。c2029d6 → 0e70927：前端分区测试因 index 缺失收集失败，再运行管理分区与读取共 9 项通过。改用字段别名并复测 046 及 042 shell 契约和名单共 75 项通过。Web tsc、分区 ESLint 通过。定向 Pyright 按本树源码及现有 Python 依赖路径执行，0 错误、20 警告。无真实服务调用。

旧 offset 缺陷用 persona_fixtures.py 子类复现，未改变共用 om_fake.py 的旧行为。046 已导出 list_navigation_personas(om, ctx)、collisions(rows)、PersonasAdapter 与 personaLabel。旧 042 实际接入、真实权限、045 审计和 047 成员详情待联验。缺少公共审计时管理请求拒绝 503，管理写均未开放。暂未声称通过整套验收。

## 追加的本地验证与交接

- 5e4628b → b233598。校验组首轮 12 失败、8 通过。补齐 045 本人门禁接入、请求别名和空白、非法字符、集合互斥及默认目标校验，046 与 042 定向回归 89 项通过。未放行写入仅执行输入校验与安全拒绝。
- bbbe1c9 → e4e322f。默认规则测试先因缺少模块失败。已有 042 逻辑复用，未重复实现。无旧个人默认时选择系统默认不会持久化该值，原有本人默认时按重新读取结果判断。初版测试错误假定两者都会恢复 B，已按规格故事 4 第 6 项及 om_fake.py 的真实夹具语义区分。
- 1bb11fd → c0cd065。导航和差异测试先因缺少两个模块失败。Web 分区 5 文件 16 项通过，行覆盖率 113/122（92.62%）。Web tsc --noEmit 与分区 ESLint 通过。Python 046 与 042 Persona 单元、外壳契约定向 120 项通过，046 三个生产模块语句覆盖率 249/258（96.51%）。以上均非 PR 全量覆盖率。
- 045 应接入 adapters/om_personas.py 的 list_navigation_personas(om, ctx) 与 collisions(rows)。前者只在独立导航鉴权后调用，后者按 UUID 判重。Web 由 features/personas/index.ts 导出 PersonasAdapter、personaLabel、navigationTarget、personalDefault、switchFeedback。过期确认展示使用 refreshConfirmation，不生成写入授权。045 负责原路径、公共审计与门禁、注册注销、真实文档读回。
- 047 详情入口只传 UUID。directChanges 只接受完整选择集，refreshMembers 与 047 的 invalidateMemberDetails(epoch, userIds) 对接，须在确认生效后才能调用。当前只测差异和失效通知，未开放候选提交或写后流程。未整合 045 公共组件时管理路由拒绝，独立测试提供本人门禁和审计替身。
- 仅勾选已完成的本地任务。跨区接入、外壳游标替换、实际授权、离组、时延、真实并发回滚及验收仍待协调。不能把 042 原 offset 夹具测试通过视为实际修复。未启动或访问任何服务。

## 路由回归与最终定向结果

Schemathesis 对 personas 路径首轮 7 通过、1 失败，系统默认路径的 Allow 多出 PATCH。10e9e10 的最小复现先红，cf621ab 在路径匹配阶段保留 system-default，OPTIONS 与 PATCH 正确返回 405 和 GET、PUT，非法 UUID 仍返回 422。

使用共享重检锁，内存 ASGI 和 MockTransport 定向执行 046 全部单元与契约、042 test_shell_persona*.py 与 test_shell_contract.py、test_contract.py 中 personas 操作。129 通过，34 个无关契约用例未选，三个 046 BFF 模块覆盖 253/262（96.56%）。沙箱内 TestClient 线程不能唤醒，获准后仅在本机重跑内存测试。Ruff 及格式检查通过，定向 Pyright 0 错误、19 警告。全仓 CI、真实集成、覆盖率差异门禁及负责人手验均未执行。

046 本区已提交新增路径和客户端生成增量。跨分支集成须主协调在合并契约后重生成。045 组合完成后必须另验真实 SettingsRoute 的前置拒绝和审计字段、入口与授权、042 目录与导航。047 完成接入后另验实际候选与成员变化。现阶段无权据此放行管理写入或签署完整验收。

## B1-R2-046 · 2026-12-18

共同基线 `fead068`。本节更新前文涉及独立分支的交接状态。只使用本树源码、内存 ASGI、MockTransport、jsdom 和离线工具。未运行真实 OM、集群、部署或浏览器现场验收。

| 验证 | 实际证据 | 范围 |
| --- | --- | --- |
| V1、V2、V5、V6 | `877e6ac`，后补总数漂移断言 | 045 实际 Services 组合，042 与 046 双入口，201 项及 100/101/200 边界，末页重名、缺页、循环、重试。独立导航无需 user.ViewAll。A 后选团队持有的系统 B，重登再改系统默认，管理与本人持有投影一致。文档读写拒绝、缺失、成功后重读、写后丢失。导航专项最终 16 项通过 |
| V3、V4 | `877e6ac` → `cadfe7f` | 初始 7 项因缺工厂失败。真实 047 组件搜索翻页、同一 ID 勾选撤销、按类型与 ID 提交差集、可见性收紧、跨会话取消、确认后重取打开的详情、冲突重载。创建和编辑仅内存回调。未核实不提示成功 |
| V5 | `adb2258` → `7b4d71d` | 确认组件缺失和重复 ID 未阻止编辑的红测。重新读取原授权范围内的默认，旧取消退出，替换要再确认，最新状态不可用时只读重试。没有提供默认写传输 |
| V1、V4、V7 | `081480c` → `899c87f` | 未配置与加载错误区分，焦点按成员 ID 恢复，失败搜索重试后保留勾选，拒绝、刷新失败不重放 |
| 公共审计 | `4feef0b` | 去掉 045 未就绪时的临时适配和测试占位，直接使用 SettingsRoute、require_settings_context、settings_access。175 项定向通过，046 三个 BFF 模块行覆盖率 96.57%。随后新增总数漂移专项，16 项导航组单独重跑，非额外 16 项 |

### 离线复跑

以下命令在本树根目录执行。使用已安装的本地依赖，不连接真实服务。Web 与 BFF 分开运行。检查改动行需使用本轮基线，先生成两份报告，在工作树内运行脚本。脚本只统计 046 的 Python 和 TS/TSX 生产可执行行，分别要求至少 80%，不计样式、测试和文档。

```bash
export PYTHONPATH="$PWD/services/bff/src:$PWD/packages/py-core/src:$PWD/services/bff/tests:$PWD"
export COREPACK_ENABLE_NETWORK=0 npm_config_offline=true
PY=/root/src/OntoContexture/.venv/bin/python
T=services/bff/tests
"$PY" -m pytest -q "$T"/unit/test_persona_*.py "$T"/contract/test_persona*.py \
  "$T"/unit/test_shell_persona*.py "$T"/unit/test_settings_persona.py \
  "$T"/unit/test_navigation_*.py "$T"/contract/test_shell_contract.py \
  --cov=contexture_bff.api.personas --cov=contexture_bff.app.personas \
  --cov=contexture_bff.adapters.om_personas --cov-report=term-missing
"$PY" -m coverage json -o /tmp/046-r2-bff.json
flock /tmp/onto-phase2-b1-heavy.lock apps/web/node_modules/.bin/tsc --noEmit -p apps/web
(cd apps/web && flock /tmp/onto-phase2-b1-heavy.lock node_modules/.bin/vitest run \
  --maxWorkers=1 src/features/personas/__tests__ src/features/members/__tests__/MemberDirectory.test.tsx \
  src/shell/settings/__tests__/batch.test.tsx --coverage --coverage.include='src/features/personas/*.{ts,tsx}' \
  --coverage.reportsDirectory=/tmp/046-r2-coverage)
git diff --no-color -U0 fead068 | "$PY" specs/046-personas/check_changed_lines.py \
  /tmp/046-r2-bff.json /tmp/046-r2-coverage/lcov.info
```

### 尚未验收

G1、G2、G3 均未获准。所有新增管理写保持拒绝，内存回调没有证明唯一性、条件落库、审批、回滚、跨记录默认原子性或真实离组效果。047 目前仅支持详情失效，活动候选与名单失效、候选状态上报及服务端复核未完成。045 生产持有刷新未接入。实际授权、两管理员竞争、原型桌面与窄屏、焦点链、时延、真实写入及手验仍待核。未运行全仓回归，未更改既有 006 建议词契约差异。详见 [交接](contracts/integration.md#b1-r2-046-联合基线接入)。

### 本轮最终检查

`835fa67` 将字段归一化独立提取，复用同一 UUID 集合校验和渲染成员。Web 最终 8 文件 45 项通过，含 045 注册和 047 详情。046 Web 行覆盖率 92.20%（272/295）。相对 fead068 的可执行改动行覆盖率为 Web 166/183（90.71%），BFF 14/15（93.33%）。脚本负例对缺失报告、无可计量行均返回非零。TypeScript、046 ESLint、Prettier、Python Ruff 和 git diff --check 通过。未据此认定 T066 全局检查通过。

045 待核对的 042 路径为 `services/bff/src/contexture_bff/adapters/om_shell.py` 的 save_navigation。单体缺 fullyQualifiedName 时仍可回退到 name，当前测试验证有真实 FQN 的读回。未在 046 改动共享路径。

## B1-R3-046 · 2026-12-18

046-personas 起点 214d645，分支、指针和干净状态已核对，清单 16/16。只用内存 ASGI、MockTransport、jsdom 和本地文件。未运行真实接口、浏览器环境验收或全仓回归。

| 提交顺序 | 定向复验与边界 |
| --- | --- |
| e807c22 → e458646 | 初次 17 失败、11 通过，修复后 28 通过。T040 完整直接集合加减、重复与交集、过期名单、本人不可见、非活动和 Bot、未变化项保留。导航第 101 项缺失真实 FQN 时整批失败。核验函数没有写入能力。 |
| 64ae080 → 205f115 | 6 个 Web 失败转为 27 项通过。取消使用最新同 UUID 标签，过期取消不变成设置。409 后重新读，缺失 current 不作空集合，初读失败仅提示重试。核实后通知同代 047 详情并等待持有重读。 |
| 3fdb1da | 6 项通过。真实 App 内从成员详情返回原焦点，201 项末页重名按 UUID 进入 042，目标消失或读取失败不取首项。T057 与 042 原编辑器同组验证排序、更多、显隐、空组与未知模块、恢复和取消。 |
| b575d81 → 15b99f1 | 四组会话与权限各覆盖七条管理路由审计。2 个 Web 失败转为 31 项通过。保留 422 可修正输入，受理后刷新失败不恢复过期候选，不重放。 |
| b0d387d → a133c7a | 2 项失败，修复后候选与表单 23 项通过。成员变更与带成员创建均验证按钮和表单提交双重保护，无成员创建独立判断。 |
| 67e7061 | 默认和成员契约 11 项通过。含空目录、完整无默认、同名末页默认、未知、多默认、缺页、缺字段和非法差集。设置、替换、取消合法请求均仍为 503。 |

### 定向组合

- BFF 使用上轮 pytest 文件组和三个 Persona 模块统计，205 项通过，248/253 行（98.02%）。后补两份契约文件单独复跑 11 项，存在重叠，不相加。
- Web 单 worker 执行 src/features/personas、MemberDirectory.test.tsx、JointSections.test.tsx、shell-nav-editor.test.tsx、shell-persona.test.tsx，11 文件 91 项通过。046 行覆盖 304/322（94.40%）。以 214d645 为起点，将 git diff -U0 与 Python JSON、Web LCOV 交给 check_changed_lines.py，Web 35/36（97.22%），BFF 19/20（95.00%）。
- 隔离联验在本工作树临时副本用 git archive 提取 047 的 apps/web/src/features/members，未合并。运行 PersonaForm.test.tsx 和 MemberDirectory.test.tsx，在失败搜索用例额外检查失败时禁交、直接提交无写入、重试成功后恢复。f446a30 为 27 项，ba47283 为 29 项，全部通过，临时副本已清理。正式基线需由主协调集成 047。
- Web tsc --noEmit、046 ESLint、Prettier、改动 Python 文件 Ruff check 与 format --check、git diff --check 通过。重型检查按共享锁串行。
- Pyright 初次直接运行内部脚本未定位类型库。改用本地 index.js，沿用 pyproject.toml 严格配置，临时补充本树两个 Python 源目录及主仓 .venv 的 site-packages 到 extraPaths。7 个改动文件 0 错误、14 条外部 JSON 未知类型警告，未修改仓库配置。

### 未放行

G1–G3 未获准。未增加浏览器写传输，未开放 BFF 管理写。内存冲突回调不能证明 OM 的跨记录原子保护。成员资格复核未接到写路径，未核验真实令牌、撤权、审批和回滚。045 仍需单体 FQN 保护与持有重读，047 仅有详情订阅，名单与其他活动候选全链路待验。其他会话侧栏、真实时延、真实关系与负责人手验未完成。见[接入补充](contracts/integration.md#b1-r3-046-联验补充)。

## B1-R4-046 · 2026-12-19

工作树 046-personas，起点 c4f4f2a，指针符合，清单 16/16。确认联合稿 SHA-256 为 e7298ff621ff66e9264128308f99f754fca566cf9e76e9bbff43a0e60677e609。只使用本地锁定工具、内存 ASGI、MockTransport 和 jsdom。未启动或访问环境，未开放管理写。

| 顺序 | 结果及范围 |
| --- | --- |
| 4274c2a | 单独移动 7 个测试文件至 __tests__ 并修正 import 和 mock。迁移后 52 项全部通过，未改 CI 或覆盖规则。 |
| 75b356a → e7787e1 | 2 项失败后 55 项通过。复权不重新打开旧成员编辑层，不采纳失权前的候选。真实 047 组件翻页与失败禁交、重试恢复，成功后重读当前名单，重开新查询。最新持有集合用 UUID 区分同名。 |
| d207834 → 2552886 | 3 失败、30 通过转为 33 通过。拒绝已删除或空白固定名，冲突的用户引用不发布任一名单或人数。正常重复引用仍去重。覆盖直接和继承重叠、已选保留、失效回退及 409 无写入。 |
| 56e8b7b → e2403ea | 缺少本人重判入口的失败测试转为 4 通过。以已注入判重的 ShellService 重读本人身份，按系统默认变化重新判定，不代替 045 更新会话。 |
| e141ac6、4347542 | T062 用另一 OM 用户 UUID 的独立内存会话，验证原侧栏不变、切换和重新进入后读到定制。结合 App 末项重名预选、失效不回落、042 排序、全隐藏、拒绝留稿和核实后更新用例。未证明真实用户间可见性。 |
| 3390fb0 → 54db81d | 2 项失败后 40 通过。未知状态不显示生效或处理中，不重放。 |
| 4347542 → a0433e5、108f818 | 双客户端同一身份反例初次 1 失败、6 通过，补隔离准入及会话比对后 7 通过。后补非布尔管理员标志与版本合并场景。权限和脚本反例组 16 通过。 |
| 803a1a8 | T060 单列可重复内存核验，3 项失败。GET docStore 返回 200 空对象或 204 仍 POST 再返回 502。读取 A 得 B 仍向 B 创建并返回 200。045 拥有 om_shell.py、om_client.py，已交接。 |

### 验证范围

- 常规 BFF 定向 228 项通过，046 三个生产模块 256/260 行（98.46%）。后补的权限与脚本反例另跑，存在重叠，不重复累计。专项 T060 三项失败独立列出，不能称联合全绿。
- Web 11 文件 102 项通过，046 行覆盖 308/325（94.76%）。按 c4f4f2a 至本轮代码用 check_changed_lines.py 比对实际报告，Web 7/7、BFF 9/9 可执行变更行覆盖，均为 100%。本轮范围不代表全仓正式门禁。
- T026、T036、T048 共收集 18 项，未运行。需要外部授权的 persona_lab 双主体夹具和阶段控制，详见 [验证指南](quickstart.md#隔离夹具要求)。BFF 禁写时不能据此证明底座能力。还需提供条件进入事务、审批复核、失败回滚及跨记录原子性证据。
- 其余依赖见 [接入点](contracts/integration.md#b1-r4-046-接入点)。ADR-0003 核准、G1–G3、跨区活动目录作废、真实授权、侧栏时延、桌面及窄屏验收、完整质量门禁与手验都未完成。
- 另以本树临时 Web 副本叠加 047 的 144f4d0 成员目录，完整运行 MemberIntegration.test.tsx，9 项通过。含 046 真实表单候选状态、详情失效、旧响应隔离与详情返回。未合并或更改对方工作树，已清理副本。
- ESLint、Prettier、Ruff check、Ruff format --check 与 git diff --check 通过。Pyright 使用项目严格规则及本树源路径、主仓现有依赖路径，已检改动文件 0 错误、19 条类型警告，主要为外部 JSON 类型未确定。专项 T060 后加脚本单独做 Ruff 与内存复现。
- TypeScript tsc --noEmit 无报错。重型检查均用共享锁串行。

## B1-R5-046 · 2026-12-19

从 9f492f5 开始，046-personas 指针一致，清单 16/16。未启用生产管理写，未访问平台、OM、Keycloak 或其他真实依赖。以下命令见 [第五轮复验](quickstart.md#第五轮离线复验)。真实测试仅检查脚本和收集结果。未启动部署、未合并其他提交。

### 失败与修复

| 先行证据 | 修复 | 复验 |
| --- | --- | --- |
| 74436be，三个管理 GET 透出上游错误消息，详情误收数字 0 为默认标志，10 失败 | 93a44e6 | test_persona_scope、outcomes 和 shell_navigation_guard 共 33 通过。保留状态、错误码和追踪号。拒绝及失败只产生一个路由决定，主体自查另计。 |
| 512ab84，损坏页、游标停滞、字符串授权、缺失或不完整关系 | 6e78fdc | API、PersonaForm、PersonasSection 合计 45 通过。39776f2 另补目标错位、同 UUID 不同名，API 单文件 15 通过。 |
| ddf225c，创建及管理成员的代次为 undefined，2 失败。单独透传时在 047 9db0889 副本复现额外重取，4 失败 | 0b7b3a0 | 关闭本次候选再通知。保留原请求次数与焦点断言。047 目录、团队、成员集成及 046 候选、表单 5 文件 51 通过。 |
| R4 803a1a8 三个红探针 | 基线已有 045 e2b840f | T060 全部转绿，专项逐条见 [接入记录](contracts/integration.md#第五轮接口复验基线-9f492f5)。 |

### 真实模块的隔离副本联验

- Web 在本树临时目录复制 apps/web/src、vite.config.ts、tsconfig.json、package.json 与根 tsconfig.base.json，复用本树 node_modules。用 git archive 9db0889 apps/web/src/features/members 覆盖临时目录。再叠加 b80db87 的 apps/web/src/shell，运行 JointSections、NavigationEntrances、navigation、SystemDefault，4 文件 70 通过。未改对方工作树。
- BFF 在临时目录导出本区 services/bff/src、tests，仅覆盖 b80db87 的 api/shell.py 与 tests/contract/test_shell_persona_integration.py。临时路径优先，连同 test_persona_current.py、test_persona_navigation.py 共 27 通过。覆盖重复持有、旧默认、失权、重登、重名和导航读取。此项只证明交接模块在副本中协作，仍需集成树复跑。
- 基线 BFF 268 通过，生产模块 271/274 行，98.91%。Web 13 文件 156 通过，328/346 行，94.79%。以 9f492f5 到 0b7b3a0 生产差异和实测覆盖文件运行 check_changed_lines.py，Web 23/24（95.83%），BFF 18/18（100%）。后续只加测试与证据，未拿增补用例估算覆盖率。
- 168165e、39776f2 增补脚本。资料契约 20 通过，路由决定与探针断言 8 通过。新旧组有交集，不累加。Python cluster 收集 65 项，含 T064 的 28 组写结果，不执行。Playwright --list 收集 41 项，5 文件。需按 quickstart 区分隔离读、受限变更、外部注入、双主体及审批控制，未预约不运行。
- 使用与本树相同锁文件的本地离线副本补齐忽略目录内 @types/node 22.20.8、undici-types 6.21.0。Web 和 E2E 严格类型检查无报错，Pyright 修正测试数据类型后 0 错误、11 条警告（类型推断和弃用提示），ESLint、Prettier、Ruff、openapi-typescript --check、tools.components_check 和 tools.keycloak_theme --check 通过。GIT_ALLOW_PROTOCOL 置空运行 tools.patches_check，因 third_party 下 omnigent、openmetadata 的 src 均未检出而失败，未尝试联网或初始化。

### 第五轮逐项核验

| 编号 | 已有证据及待满足条件 |
| --- | --- |
| T002 | [四类管理写 G1 已核定](#t002-管理写范围核定)，G2、G3 待实测。 |
| T010、T012、T020 | 已验证本人门禁、读取及拒绝审计、能力关闭、失效与注入式反馈。分别缺放行后的写审计、浏览器写传输、真实可写能力和基线，均依赖 G1–G3。 |
| T016、T027、T037、T049、T058 | 仅完成脚本编写。目录、首次选择及个人消歧在 directory，团队默认和成员引用在 members，确认框在 default。edit 核边界、创建、取消和再进入。导航用独立 persona-navigation.spec.ts 隔离 042 夹具。真实环境与写能力未验。 |
| T023 | 已做完整集合与游标内存回归。缺四档真实集合请求量、内存、耗时、切域及 042 复验。 |
| T024、T034、T045 | 已测输入、额外字段、未知、拒绝与关闭状态。重复名称、失效候选、过期关系和默认的实测脚本已收集。缺开放后的服务端重名、已受理未核实、成员目标复核和真实 409 契约转绿。 |
| T026、T036、T048 | 编写完成。现有脚本含同名竞争、初始关系回滚、资料及默认交错、双向增删、用户侧写、版本合并、延迟审批和事务失败。需独立 Lab 和故障控制器。 |
| T028、T039、T053 | 分别缺 G2 创建与编辑、G2 全部成员写者、G3 跨记录条件入库及失败回滚实测。不能用弱标签构造、单记录预检或事后补偿代替。 |
| T030、T031、T041、T054 | 尚未实施生产创建及资料传输、写服务与读回、直接集合更新、系统默认原子变更。待相应门禁通过，当前禁止写。 |
| T033、T044、T055 | 表单、重选和过期确认已内存复验。缺生产接入、批准后的 V3/V4/V5 全链路及真实审批、冲突、回滚记录。 |
| T038 | 仅完成脚本，12 种来源和默认组合。上下文有 OM 公开读取依据，离组、同步、授权观察与恢复须获准运行器提供。残留默认恢复访问将报错阻塞。 |
| T043 | 046 透传、卸载、失效通知及 047 隔离联验已做。仍缺联合基线中真实动作驱动的 045 持有重读及各活动投影一致性证明。 |
| T051 | 已导出本人重判，045 在 api/shell.py 调用并复用 om_shell.py，隔离副本 27 项通过。生产环境结论留 T067。 |
| T052 | 资料路径已复用。b80db87 UserMenu.tsx:191 未传 signal，ShellSessionProvider 对无 signal 仍采用 zh-CN/shell.ts 的已切换到某项长文案。该历史缺口已在 5bde15b 复验关闭，见下节。 |
| T059、T060、T063 | T059 编写完毕，真实文档及审批待测。T060 已复验。T063 仍需真实双入口、三页集合、点击时延及复读证据。 |
| T064 | 7 路由读取和关门拒绝审计已验证。写结果矩阵需独立、实时、只读观测器及已获准能力，不能靠录制结论证明无重放。 |
| T065 | 53ce63a 编写浏览器场景，c2b3083 实跑断网 Chromium。1280×820 和 390×820 下，联合及分项原型均能打开列表、搜索入口、新建入口、详情与偏好区。本树 Vite 构建通过。静态构建逐宽度核对双管、仅 OM、成员不可见、名单缺失、拒绝、未知、目录不完整、未配置、空目录，另核撤权时迟到的详情。Enter、Esc、列表焦点恢复、重试、禁写和无横向溢出通过。无页面异常、无写请求。换人真实登录留 T067。 |
| T066 | 本区检查见上。跨区全套、合并基线覆盖率、补丁、SBOM、许可及漏洞复核未完成。 |
| T067、T068、T069 | 先预约真实 OM、Keycloak、043/044 与 V1–V7，核对清理恢复。全套自动化完成后才写 acceptance.md，随后负责人手验和独立 PR 复核。 |

### T052 与 T066 补充复验

2026-12-19，046-personas 当前集成基线 5bde15b。045 的先行测试 a4d7ad7、3b2b532 和修复 83f2566 已合入。本次直接使用当前工作树，未叠加副本或改实现。

**T052 完成，范围为离线逻辑与接入。** ShellSessionProvider.tsx:165–168 按写回结果区分已保存、仅保存失败和仅切换。JointSections.test.tsx:693–767 从本人默认 A 分别经头像和资料选择系统 B，严格匹配“已切换”，保留当前 B、同名消歧和本人默认“未设置”。shell-persona.test.tsx 覆盖首次选择及菜单。JointSections 与 SystemDefault.test.tsx 分别核对读取失败、切换失败、切换成功但保存失败，未将三者视为同一结果。

test_persona_current.py 的 test_select_system_then_relogin 从有无旧值两种初态出发。B 仍是系统默认时，多项持有重登要求选择。改系统项为 A 后，最新记录有 B 且仍持有时恢复 B，没有个人持久化值时继续待选，不按旧记录复活 A。仅剩 A 才按唯一持有选 A，失去 B 再选返回 409。T067 真实登录及系统变更仍未实测，G1–G3 保持关闭。

**T066 部分复核，未勾选。** 以下在仓库根目录执行，依赖与上节相同。Web 4 文件 71 项通过，BFF 首组 131 项通过、次组 57 项通过。次组另有 28 项 cluster 真实依赖场景未执行。生成客户端 --check 通过。未在这两组 pytest 采集覆盖率。

```bash
export PYTHONPATH="$PWD/services/bff/src:$PWD/packages/py-core/src:$PWD/services/bff/tests:$PWD"
PY=/root/src/OntoContexture/.venv/bin/python
T=services/bff/tests
(cd apps/web && node_modules/.bin/vitest run --maxWorkers=1 \
  src/__tests__/shell-persona.test.tsx src/shell/settings/__tests__/{JointSections,ProfileSection}.test.tsx \
  src/features/personas/__tests__/SystemDefault.test.tsx )
"$PY" -m pytest --no-cov -q -m 'not cluster' "$T"/unit/test_persona_current.py \
  "$T"/unit/test_settings_persona.py "$T"/unit/test_shell_persona*.py \
  "$T"/contract/test_shell_{contract,persona_integration}.py "$T"/contract/test_personas_contract.py \
  "$T"/contract/test_persona_{default,navigation}.py
"$PY" -m pytest --no-cov -q -m 'not cluster' "$T"/unit/test_{shell_domain,settings_login_instance}.py \
  "$T"/contract/test_persona_{reads,scope,edit,members,outcomes}.py
(cd packages/ts-api && node_modules/.bin/openapi-typescript ../../contracts/openapi/bff.yaml -o ./src/bff.d.ts --check)
```

- 对照 contracts/openapi/bff.yaml 和 main.py:232–235 注册的 FastAPI 路由，046 七个操作路径、方法、路径及查询参数名、请求体有无匹配，正式契约均限定 session。test_personas_contract.py 核对草案操作、响应声明与模型。关闭的写路径未验证成功响应。
- 对照本地 main 基线 cc488f1 与 5bde15b 的 042 八个操作和传递引用，忽略说明文本后，增量为可选 PersonaRef.fixedName、disambiguate、ShellSession.loginInstance、切域请求 expectedLoginInstance 和 409 错误响应。042 导航路径占位符在两版 FastAPI 均为 persona_id，OpenAPI 为 personaId，按实际 URL 匹配后操作集合一致。test_shell_contract.py 验证旧三字段引用和不传登录实例的切域、清空。test_settings_login_instance.py 验证显式提交旧登录实例时 409 且不发 PATCH。
- 按 .github/workflows/ci.yml 核对，主协调仍须跑合并基线全量静态检查、单元与集成测试、Web/UI 构建、云端脚本与 actionlint、组件和补丁校验、跨语言变更行覆盖率 ≥80%、PR 目标分支 oasdiff breaking、镜像构建、Syft CycloneDX、许可白名单、Grype 与 Trivy。此处的离线比对不替代这些门禁。上轮覆盖数据及子仓未检出的补丁阻塞保留，未据此宣告本基线通过。

### T066 第五轮最终联合核对（2026-12-19）

**T066 仍未完成。** 缺少本批 BFF、Web、Web 前端依赖三个镜像的构建结果、Syft CycloneDX SBOM、许可白名单检查、Grype 和 Trivy 漏洞扫描结果（.github/workflows/ci.yml:147–179）。未执行 PR 目标分支 oasdiff breaking（同文件 119–137）和实际 CI。上节的 042 兼容性与 046 路由核对不能替代 PR 契约门禁。真实依赖及离线交付未运行，不计通过。

本次只核对主协调已有证据。生产基线 f2b0e8f 至本树 bcbe651 仅改 046 文档，5bde15b 后本区实现和公开契约未变。以下更新上节的待核对状态。

- /tmp/b1r5.MbGTCk/results 及分项日志显示 bfffinal 1770 通过、28 未选、10 条警告，pycorefinal 56、web6 651、ui5 24 通过。build6、uibuild、五区 Chromium 最终离线检查、tscheck、tsc6、ruff6、fmt6、lint6 退出码均为 0，pyright6 为 0 错误、1119 条警告。
- 用 tools.coverage_gate 读取 web6cov/lcov.info 与 snapcov.json，仅用 delta.json 更新 048 的 adapters/om_my_data.py、app/my_data.py 两个模块。复算 f2b0e8f 对 main（cc488f1）变更行，Web 1691/1765、BFF 3053/3230，合计 4744/4995（94.97%）。对 9f492f5 合计 267/274（97.45%）。均超过 80%。
- components 日志确认组件和主题检查通过。补丁检查引用主协调在主工作树的通过记录，已比对工具、登记与第三方锁定提交无差异。本树没有重新检出子仓或重跑补丁检查。

## B1-R6-046 离线分项复核

2026-12-19，起点 0991a13。需求清单 16/16。对照已确认的 046 原型、联合稿 Q3/Q4 和规格 FR-004、007、010、014、015。仅在本地使用生成客户端、内存 fetch、真实 React 组件、TestClient 与内存 OM。没有取得 OM 写入、真实身份、部署或交付证据。下表更新第五轮遗留项。

| 任务 | 已有离线证据 | 剩余条件 |
| --- | --- | --- |
| T010 | 本人委托、管理员与会话核验，SettingsRoute 对读、写拒绝、错误、422、游标冲突各记一次并脱敏 | 各获准写动作的真实目标授权、受理、审批、处理与读回审计须待 G2/G3 |
| T012 | 四条生成写调用、同源、受控路径、成员创建双门禁、撤权清理、代次中止、迟到丢弃、错误映射与 042 提示，核实必须匹配 UUID | 客户端任务完成，实际启用仍属后续门禁 |
| T020 | 三项 GET、空页能力、直接名单不完整置空、单体验证与摘要。能力全关闭 | 各路径获准后的本人正向能力和带成员创建资格联验 |
| T023 | 完整游标、判重、搜索、同数替换触发 409，042 导航离线回归 | V1/V2 四档真实集合、切域、时延、请求数和内存 |
| T024 | 创建编辑输入契约、边界、同名与未核实客户端分支，已有 test_persona_edit 与 test_persona_outcomes 实测用例 | 未观察真实重名 409 及已受理未核实，不用关闭 503 代替 |
| T028 | G1 已登记，创建、含成员创建、编辑三条能力脚本已收集 | G2 同名竞争、初始成员回滚、资料条件落库及当前默认副作用逐条验证 |
| T030 | 读取沿用 045 版本机制，未传入浏览器条件头 | 明确依赖 T028，未实现 OM 创建或 PATCH |
| T031 | 会话、目标标识、字段白名单、非空基线、原值摘要、候选校验算法和拒绝路由 | 待 T028 后在实际写路径重算比较，接目标复核、受保护写、409 与独立读回 |
| T033 | 归一化、取消、校验保留、创建后退出浮层再进入详情，成员选择联验 | V3 创建、编辑、审批与回滚实测 |
| T034 | 增删互斥、完整名单、失效候选、主体拒绝、过期交互和比较基线测试 | 受保护的成员路由冲突与失效用户响应待实测 |
| T039 | G1 与各写者竞争、审批、回滚脚本已登记 | G2 用户侧与 Persona 侧版本推进、条件入库、事务无残留 |
| T041 | 完整差集和 047 目标复核已有独立测试，浏览器能构造契约请求 | 明确依赖 T039，未实现 OM 关系 PATCH、落库冲突和全量读回 |
| T043 | 真实 047 活动候选、名单、详情与 046 详情重读，045 宿主刷新、换人、撤权，目录返回重读和失效游标处理 | 组件接入完成，实际双主体写后链路归 T044、T067 |
| T044 | 选择差集、跨页、重新核对、旧响应隔离、失效重取和两侧交错脚本 | V4 双管理员与用户侧真实交错、保留未触碰关系及重选证据 |
| T045 | 默认集合与单体冲突、无版本、空基线、禁写 503，内存 PUT 409 及最新确认 | 真实服务端过期确认 409 未获证 |
| T053 | G1 与跨记录探针已登记 | G3 全部写者比较、清旧值、唯一性和回滚未证。SC-005 仍阻塞 |
| T054 | 当前默认读、摘要与三种变更禁写可验证 | 明确依赖 T053，未实现跨记录写，不用单体 ETag 或先读后写代替 |
| T055 | 默认确认、过期取消退出、替换重读再确认、失败及待处理、成功刷新已联验 | V5 真实只读与三种受保护变更实测 |
| T063 | b88fdef 复用导航选择操作，042 与 046 的实测套件保持独立 | V6 双入口权限、三页、三次点击与 2 秒时延、读回待实测 |
| T064 | 七操作拒绝及读取审计，四类写各七种结果的 28 项观察脚本已收集 | V7 需实际审计与写事件逐项比对，无重放和审计完整率 100% 尚未证实 |
| T066 | 本轮定向覆盖与静态检查见下，未改正式契约或生成物 | 新联合基线全量、PR 兼容检查、镜像、SBOM、许可、漏洞及 CI 仍归联合验证 |
| T067 | 真实依赖与浏览器用例已编写和收集，夹具条件见 quickstart | 待隔离租户、双主体、故障与审批控制、观察器、离组和恢复授权，串行执行 V1–V7 |
| T068 | 已整理分项证据与复跑入口 | 自动化及真实集成完成后单独编写 acceptance.md |
| T069 | 保留红绿提交历史 | 负责人独立手验、PR 评审和最终门禁未执行 |

### 第六轮复验

- dd5c585 → 8f0bcb6 首批 10 项红测转绿。7fea055 → aecd323 纠正 18 项异常结果、权限清理、宿主注入与创建返回状态。138be1e → d68abf1 修复 6 项错误对象和字段类型。2a25ab1 → bfb4ae1 修复浮层未释放导致创建后宿主忽略 open。复用现有生成客户端、042 WriteOutcomeNotice 与 047 失效订阅，无公开契约改动。
- cd40f62 → 6d80fe1 的 BFF 六项红测覆盖等量替换、空白基线、版本和默认漂移。首轮回归发现无版本空选择不应返回基线，保留原断言，增加无版本负例并按版本齐全的集合验证空选择。沙箱中的 AnyIO TestClient 线程唤醒阻塞，改在获准的本地进程使用相同内存测试。
- 隔离副本在本区源码上仅叠加 045 的 1f6dbdc 中 SettingsHost.tsx、registry.ts 和 MemberRefresh.test.tsx。初跑正常场景在第 174 行首次进入等待超时，换人与撤权通过。未调整断言或超时。对 d68abf1 按固定随机种子 42 和默认顺序分别重跑，均 3/3。真实宿主回调验证了 047 三类重读、本人会话及准入重核与 046 名单重取。045 用例注入写结果，本区 transport.test.tsx 另以生成客户端和内存拦截验证请求及刷新。无现场写入证明，冷加载等待仍有时序风险。
- 本树 Web 8 文件 108 项通过，行覆盖 391/404。BFF 146 项通过，28 项 cluster 未执行，两个改动模块 243/245 行。按下列命令复算对 0991a13 的变更行，Web 75/75，BFF 49/49。单独收集 cluster 65 项，Playwright 5 文件 41 项。ESLint、Prettier、Ruff 检查和格式通过。Pyright 初次未识别主树虚拟环境，临时配置沿用 pyproject.toml 的 strict 规则并补入本树源码及主树只读 site-packages，命令行显式指定 3 个本区 Python 文件后 0 错误、10 警告。

```bash
export PYTHONPATH="$PWD/services/bff/src:$PWD/packages/py-core/src"
PY=/root/src/OntoContexture/.venv/bin/python
T=services/bff/tests
(cd apps/web && node_modules/.bin/vitest run --maxWorkers=1 src/features/personas/ --coverage \
  --coverage.include='src/features/personas/*.{ts,tsx}' --coverage.reporter=lcov \
  --coverage.reporter=text --coverage.reportsDirectory=/tmp/046r6layercov)
"$PY" -m pytest -q -m 'not cluster and not integration' "$T"/{unit,contract}/test_persona*.py \
  --cov=contexture_bff.app.personas --cov=contexture_bff.api.personas \
  --cov-report=term-missing --cov-report=json:/tmp/046r6finalbcov.json
git diff -U0 --no-color 0991a13 HEAD | "$PY" specs/046-personas/check_changed_lines.py /tmp/046r6finalbcov.json /tmp/046r6layercov/lcov.info
"$PY" -m pytest --no-cov -q -m cluster --collect-only "$T"/integration/test_persona_*.py "$T"/contract/test_persona_outcomes.py
node_modules/.bin/playwright test --list tests/e2e/persona-*.spec.ts
```

Web `tsc --noEmit -p apps/web` 与 5 份 Persona 浏览器脚本的严格类型检查按共享锁串行通过，参数沿用 quickstart。未运行本批全量、真实 CI 或任何实际环境验收。

## B1-R7-046 窗口前准备

基线 9155e31，2026-12-19。ec6a4a2 → 52c765f 添加无需固定数据的单账号只读测试。Node 离线判断 3/3 通过。8fcb60b → d008c4c 用 Playwright --list 复现并修复本人领域切换和 SC-004 缺少写窗口约束。五组选择规则离线通过，Chromium 共收集 6 文件 42 项。现场角色、命令、恢复、能力与夹具依赖见 [第七轮分配窗口](quickstart.md#第七轮分配窗口)。未访问集群或执行现场用例，T023、T028、T039、T053、T063、T067 等保持未完成。T068 仍须在全部自动化验证完成后单独编写。

## 第七轮共享站只读实测

2026-12-19，主协调部署 9155e31，脚本 97dac02。仅在授权窗口用 Chromium 与项目登录助手，两个独立上下文顺序执行一次，退出码 0。目录为 GET /bff/v1/personas，系统默认为该路径下 /system-default。

| 身份 | 设置入口 | 目录 / 默认 | 界面与结果 |
| --- | --- | --- | --- |
| admin1 | 管理和导航可见 | 200 / 200 | 管理页列表与独立读取均为 1 项，无下一页，引用集合及默认标记与当前默认一致。创建及带成员创建能力关闭，默认变更能力关闭。新建、详情编辑、管理成员、设置或取消默认按钮禁用。 |
| engineer1 | 两入口均不存在 | 403 / 403 | 已登录时直接 GET 两项均拒绝。未测试详情直达。 |

两次均确认退出回到登录页。浏览器拦截规则拒绝非只读 BFF 请求，仅放行退出 POST，触发拒绝 0 次。未采集凭据、截图、业务正文或 trace。脚本运行后仅显式导入 Node 的 process 和 console 以满足 ESLint，ESLint、Prettier、默认关闭检查通过。复跑条件见 [手验说明](acceptance.md)。本次仅补 SC-001、002、005、007 的局部证据。未触发真实写、跨页、审计核验或故障注入，专用夹具准入条件不变。

## 第八轮管理区配色回归

基线 a4170a7。依据联合原型 review.html、phase2-batch1-colors-90c88cd.html 报告和负责人确认的禁用规范。红测 97ccde3 在 1280×820 和 390×820 各报 17 项计算样式差异，包括搜索边框 #dfe5ee（预期 #d9e0e9）、禁用透明度 0.5（预期 0.56）、列表与图标、成员数、详情提示、悬停、编辑器输入及主次按钮。修复 620d85d 后两种宽度差异均为零。两份原型、各 9 组静态状态与撤权迟到响应检查通过。

断网 Chromium 只加载本地静态构建、原型与内存夹具。编辑器通过 Vite 内存打包挂载真实 PersonaForm，不注入写处理器，不更改生产权限。测试覆盖旧宿主下的局部变量回退，未合入 045。定向 Vitest 8 文件 108 项、ESLint、Prettier、Vite 构建通过。未执行联合全量、部署或现场复验，不改变验收状态。

```bash
(cd apps/web && flock /tmp/onto-phase2-b1-heavy.lock node_modules/.bin/vite build)
LD_LIBRARY_PATH=/tmp/ctx-preview/usr/lib/x86_64-linux-gnu node --experimental-strip-types tests/e2e/personas.offline.mjs
(cd apps/web && node_modules/.bin/vitest run src/features/personas --maxWorkers=1)
node_modules/.bin/eslint apps/web/src/features/personas/PersonasSection.tsx tests/e2e/personas.offline.mjs
node_modules/.bin/prettier --check apps/web/src/features/personas/{PersonasSection.tsx,personas.css} tests/e2e/personas.offline.mjs
```

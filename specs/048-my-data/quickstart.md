# 048 验证指南

本轮仅离线评审。以下命令供契约获批、实现和隔离测试环境就绪后使用。禁止在真实客户数据上试写。独立环境须使用已锁定的身份、OM 与索引服务、测试会话和受控审计接收端。通过已批准的公开接口预置夹具并记录 ID、权限、关系、排序和预期集合。禁止用被测统计自身作为基准。

## 准备和运行

先将 DIFF_BASE 设置为实际实施前基线提交。在项目根目录使用 Python 3.12、uv、Node 22+、pnpm 11.20.0。先审 [契约](contracts/my-data.yaml)，在实施阶段合入主契约后执行生成。各层先针对新增用例观察并记录预期失败，再在实现后运行全量。

```bash
uv sync --all-packages --frozen
pnpm install --frozen-lockfile
pnpm --filter @contexture/ts-api generate
pnpm --filter @contexture/ts-api check
uv run pytest services/bff/tests/unit services/bff/tests/contract -k my_data
pnpm --filter @contexture/web test:coverage
pnpm --filter @contexture/ui test:coverage
make lint
make test
make coverage-check DIFF_BASE="$DIFF_BASE"
make e2e
```

确认执行报告包含 048 的真实依赖集成与 E2E。若跳过、依赖不可用或无样本则单列阻塞。离线可先打开 [原型](prototype/index.html#assets) 对照 [联合稿](../phase2-prototypes/batch-1/review.html#assets)，只比较流程和文案。

## V1 本人和容器

用有 Web 角色的 A（本人 ViewAll）、B（OM 管理员）、C（仅织境管理员，无本人资格）从头像和 #assets 进入。A、B 默认我的数据，逐层 Esc 后背景选择不变。C、资格未知、仅 Bearer、伪造 userId 或越权摘要不得返回受保护数据。切人、退登、撤权后重放旧请求，旧响应、历史和统计均不得显示。桌面与窄屏均验证键盘返回和可见错误。

## V2 归属、领域和列

A、B 各在全部、父域、子域分别打开两个标签，共 12 组。用本人独有、同名异 ID、两个团队共同拥有、祖先独有、无团队占位、他人关注、已删除、同名前缀兄弟域及失权样本，对照清单逐页比顺序和 ID，重复和误入均为零。

- 隔离一张共同拥有且本人关注的表及两列。列名和类型筛选能区分同末段路径，摘要核对父表，三项统计为 1、1、0。关注只出表，筛列为空。取消后关注为空且统计不变。
- 同一 Group 的域内表、域外 tag、无域 page、无域表及无权页面，与 047 同组混合结果比对。只含域内表和可见无域页，统计 2、1、0。纯 tag 才显示域外标签并提示口径，单查 page 保留无域页。清域后重新比对。

## V3 逐类型能力与筛选

按 [R7](research.md) 每行各记录版本和映射、测试 UUID、本人及团队正反例、关键词检索、选中摘要、领域、本人及他人关注、写入口、计数贡献和证据。明确标记通过、能力缺失、无权限、无样本、待验证或失败。可核实空集另记。验证多所有者、无描述、无泄露、非表 23 类和 047 写入口为零。去首尾空白后分别输入空、200、201 码点及特殊字符，叠加类型，检查超长清旧结果、快速切换响应乱序、清除和切标签重置。逐项注入未配置、空集、无匹配、加载失败、摘要失败、后页失败并重试。

## V4 窗口与完整统计

为两个标签各预置去重后 9,999、10,000、10,001 个有序合格项，同排序值跨页。逐页核对前缀及第 400 页末项，禁止请求 401，只有第三组显示超限提示。缩小条件能找到原窗口外唯一项。独立清点全部非列资产及表、数据库，第三组拥有统计含末项。翻页、搜索、类型、清除及关注操作前后差值为零。分别制造缺单桶、全部不可证、零有效分片、重复文档和近似总数，未知项不得报零或窗口值，其他可证项保留，重试恢复准确数量。

## V5 关注和核对

A、B 各自从表摘要关注，再到关注取消并重进。比对两次成功、一方操作不影响另一方及所有权。对关注和取消各延迟索引一次，核查同步提示、列表和选中、重新核对失败再成功，写请求始终一次。检查双击、ViewBasic 被收回、明确拒绝、超时已写与未写、审批中和读取失败，误报成功、重复行和旧状态回退均为零。检查审计主体、目标、动作、结果与 trace 可串联且不含敏感正文。

## V6 切域

两个标签各从后页带词、类型和选择发起切域，分别保存成功、保存失败、重载后失权，共六组。成功只恢复面板、标签、词和类型，新域首页重选。失败保留原域原页原选择。失权无旧内容。追加清域、普通菜单、身份变更和重放一次性意图，不能错误打开面板。逐项记录 [规格](spec.md) 三个故事全部场景和边界，恢复测试关系并清理隔离夹具，结果进入实施期 acceptance.md。

## 联审追加断言

1. 真实验证前先在离线测试逐操作断言 045 公共审计。读、写、拒绝、未知均核对受信主体、调用方、签名身份与令牌来源类别、租户、授权依据、实际目标及范围、结果与追踪关联。拒绝自报身份，审计中无凭据或核对证明。故事测试只证明该组，正式合并重生成后执行全套。
2. V4 制造第 25/26 项与第 9,999/10,000 项重复、跨索引窗口外重复、同分换序、插删漂移、错误前缀和分片超时。重算前缀并与独立清单比较。中断显示原因且只能从首页重查，保留仍获准的已核页，不显示正常末页或虚假空集。实测最末页前缀成本和全局唯一依据，无法保证则阻断 G3。
3. V5 在不同 BFF 副本重取两标签，取消后旧索引仍有表，新关注尚未进入 followers。验证完整 F 只返回符合条件项，F 裁剪、请求过大或索引缺表时不得报告同步完成。检查任意 UUID、无证明、错表、过期、跨域、换人、撤权均不透露范围外状态。无可信证明能力时验证非拥有表取消被前后端拒绝，保留未通过记录。能力核准后再测合法只读核对和完整闭环。
4. 仅在实施期保留分组与全量测试证据。完成所有自动化后按 T060 编写完整验收文档，随后按 T061 独立评审和负责人手验。

## B1-R4 定向离线复核

Web 六个测试文件位于 `apps/web/src/features/my-data/__tests__/`。从仓库根目录运行下列命令，重型项目共用同一把锁。使用现有离线依赖和本树 PYTHONPATH。覆盖率工具按 LCOV 文件上两级解析相对路径，保留报告原件。

```bash
export PYTHONPATH="$PWD/services/bff/src:$PWD/packages/py-core/src:$PWD/services/bff/tests"
lock=/tmp/onto-phase2-b1-heavy.lock
flock "$lock" python -m pytest -q services/bff/tests/{contract,unit}/test_my_data*.py \
  services/bff/tests/unit/test_{members_asset_pages,members_asset_scope,members_paging,settings_batch,settings_audit}.py \
  --cov=contexture_bff.api.my_data --cov=contexture_bff.app.my_data \
  --cov=contexture_bff.adapters.om_my_data --cov-report=json:.venv/048-r4.json
(cd apps/web && flock "$lock" node_modules/.bin/vitest run src/features/my-data/__tests__ \
  --maxWorkers=1 --coverage --coverage.include='src/features/my-data/**/*.{ts,tsx}' \
  --coverage.reportsDirectory=coverage/048-r4)
cp apps/web/coverage/048-r4/lcov.info apps/web/coverage/048-r4.info
python tools/coverage_gate.py --base c4f4f2a --python .venv/048-r4.json --lcov apps/web/coverage/048-r4.info
node_modules/.bin/playwright test --config tests/e2e/playwright.config.ts --list --project=chromium 'my-data-.*spec.ts'
```

仅针对本轮基线。正式门禁仍须使用实施前基线与完整报告。Playwright 命令只列用例。

### V5 预约与独立对账

- `my-data-follow.spec.ts` 默认跳过。经授权后才提供隔离标记 CTX_E2E_048 和 045 的 ADMIN、MEMBER 两个不同专用账号。只读用例要求 ADMIN 可见并拥有全部非表类型样本。CTX_E2E_048_GROUP_PATH 为 047 团队树逐层唯一显示名，以斜杠分隔，每层在首批可见。CTX_E2E_048_TABLE_FQN 是该组资产首批的目标全名。
- 写用例还要求独立核准 G4 与 CTX_E2E_048_G4=approved。标记只控制测试选择，不能开启生产能力。CTX_E2E_048_TABLE_ID 对应两人均拥有且初始都未关注的唯一可见表。每次写后夹具应令原索引滞后，第一次 GET 核对返回临时失败，再次 GET 已同步。测试不会设置故障、发起自动重写或请求任何范围外对象。成功闭环恢复双方初态，异常时暂停，由隔离夹具负责人按原始关系人工核查与恢复，未恢复不得验收。
- `python services/bff/tests/my_data_reconcile.py --follow < 脱敏记录.json` 仅读标准输入。字段见 `services/bff/tests/unit/test_my_data_reconcile.py` 的 follow_log。记录 A 关注、B 关注、A 取消、B 取消四个步骤。每步 writes 为该段全部写入的动作、主体和表标识。direct、following 分别从两人的直接关系与列表独立提取，counts 与 before 按总数、表、数据库排列。index 和 locked 分别记录滞后、读取失败、收敛时的原索引状态及按钮锁定情况。命令只检查独立记录间一致性，不读取凭据、不采集环境数据、不证明证据来源。禁止以测试样例充当现场结果。

## B1-R5 离线检查与预约输入

继续用上节命令，将报告名中的 048-r4 改为 048-r5，单轮基线改为 9f492f5。以下命令只核对用例收集和内存夹具，不打开浏览器、不加载预约参数。禁止去掉收集选项在未授权窗口执行。

```bash
export PYTHONPATH="$PWD/services/bff/src:$PWD/packages/py-core/src:$PWD/services/bff/tests"
python -m pytest --no-cov -q services/bff/tests/unit/test_my_data_window.py
python -m pytest --no-cov --collect-only -m cluster -q services/bff/tests/integration/test_my_data*.py
node_modules/.bin/playwright test --config tests/e2e/playwright.config.ts --list --project=chromium 'my-data-.*spec.ts'
```

### 三组 BFF 预约测试

分场次提供独立数据。经批准才由窗口维护人注入 CTX_E2E_048=1、CTX_E2E_048_ORIGIN（已批准 HTTPS 源，不含路径）和 CTX_E2E_048_INVENTORY（隔离夹具 JSON 路径）。另以受保护进程变量 CTX_E2E_048_SESSION_{A|B|C}_{ALL|PARENT|CHILD} 分别提供对应的短期浏览器会话，C 仅用 ALL。不得把会话放在清单、命令行、仓库、报告或调试输出。执行期先从 shell/session 核对租户、主体、角色与领域。清单不含响应、统计结论、审计结果或凭据。清单由独立录入记录生成，禁止反向采样被测接口作为预期。

- 通用字段 revision 为 69b4f421，parent、child 为父子域 FQN。actors.A、B、C 含 subject（签名用户 ID）、tenant、role、om（OM UUID）、groups（已核实直属实际 Group UUID 数组）。A 有本人 ViewAll，B 是 OM 管理员，C 只有织境 admin。每场先核定三者差异、授权范围和脱敏记录方式。
- 每行 asset 含 entityType、id、fqn，列以完整 FQN 为 id 并带 parentTableId。owners 是 [user 或 team, UUID] 对的数组，followers 为用户 UUID 数组，domains 为 FQN 数组，visible 为有权用户 subject 数组，deleted 为布尔值。列按父表登记所有权和领域。description 仅在有描述时填入独立核定的纯文本。明确无域用空数组，证据缺失不得填空数组。按经独立验证的跨索引稳定排序提供数组。
- T016 的 ordered 预置两人各自、共同及仅团队命中，并含删除、域外、失权、同名与仅他人关系等对照。每个主体每个标签在全部、父域、子域应依次有 10001、10000、9999 条合格非列结果。两标签各最后一行的 uniqueTerm 须能单独定位它。另用 T031 场次验证列。任何缺失前缀、重复、不可核实或截断均阻断窗口核验。
- T031 的 types 以契约 24 个 EntityType 为键，每项有 term 和 rows。每类给出本人、团队、域内、不可命中及本人关注正反样本（无独立关系的四类验证不支持），限定词后每个结果集至多 25 条。列要有同父表、同末段、不同路径的两列，另有不同父表的排除样本。域外纯标签、可见无域页面均需实物。groupPath 从可见根至目标 Group 的 UUID 数组，groupRows 为该组资产及排除对照，groupTerm 只匹配该组样本，确保个人其他资产不会干扰与 047 的集合比较。
- T045 除预约还须 CTX_E2E_048_G4=approved、独占双方均拥有而未关注的 isolatedTable UUID、唯一检索词 uniqueTerm、经核准的只读轮询间隔 interval 和时限 timeout（秒）。CTX_E2E_048_DENIAL_AUDIT 指向当场同步追加的脱敏公共审计 JSONL，仅匹配发请求后新增且同 trace 的记录，缺失即阻断。C 只作拒绝读取。A、B 使用各自会话，依次关注再取消，每步须实际观测延迟、核对直接关系与索引、检查另一人及统计。只对确认已关注且再次核权通过的表尝试一次恢复。未确认写入、延迟超时、无法恢复、意外终止均停测，交预约负责人按独立初态人工核对。不得重跑脚本代替恢复。该脚本不调整索引、不申请额外权限，不开启任何能力。

### 浏览器预约补充

T017 与 T032 沿用 045 专用账号，关闭追踪并串行分场准备。换人时两位账号首项不同。切域另需 CTX_E2E_048_DOMAIN_WRITE=approved，初始为全部领域，CTX_E2E_048_DOMAIN_NAME、CTX_E2E_048_DOMAIN_FQN 对应可见一级域，CTX_E2E_048_DOMAIN_TERM 在两标签切域前后均命中超过一页的表。失败与重载后拒绝由浏览器拦截注入，仅能证明页面反应，不能证明服务端撤权。清域必须重新读回，异常退出须复核默认域。窗口测试要求两个标签各 10001 条、同一尾项唯一词 CTX_E2E_048_LAST_TERM。列测试首屏第一个列样本与另一列同父同末段。统计失败采用单次断网注入，重试须读到真实值。不同场次的夹具要求不可混用，真实故障与权限验证仍按 V1–V6 执行。

### T059 本地离线浏览器

使用本树依赖和本机已有 Playwright Chromium。若动态库不在默认查找路径，可仅为下列 node 命令设置 LD_LIBRARY_PATH 指向已有离线库目录。本次使用 /tmp/ctx-preview/usr/lib/x86_64-linux-gnu。无需配置任何账号或启动平台。

```bash
(cd apps/web && flock /tmp/onto-phase2-b1-heavy.lock node_modules/.bin/vite build)
node tests/e2e/my-data.offline.mjs
```

脚本从本地文件路由加载两份已确认 HTML 以及当前构建。仅检查原型可追加 --prototypes。Chromium 断网，禁用 Service Worker，不监听端口，拦截所有请求并拒绝写操作。浏览器内存夹具仅用于布局、交互和权限展示，不能为 G1–G4 提供底座证据。

## 第七轮现场分场（9155e31）

仅限主协调已分配的窗口。先由窗口维护人确认候选版本已部署、HTTPS 可达且证书受信、无真实业务账号和客户数据。复用上述受保护变量。不得开 shell 跟踪、请求转储或保存浏览器追踪。默认 pytest 排除 cluster，另需 CTX_E2E_048=1。以下命令均在仓库根、已激活项目 Python 环境执行。每场独立授权，不批量执行。

**首场只读**。只需 revision、parent、child、actors 清单和三枚 ALL 短会话。A 为 ai-engineer 加本人 user.ViewAll，B 为可进入个人区的 OM 管理员，C 有织境 admin 且 OM 明确拒绝本人 ViewAll。三者独立且均能初始化外壳。原始权限需维护人独立核实，资格测试仅比对 personal 和 assets。退出后回收短会话。

```bash
export PYTHONPATH="$PWD/services/bff/src:$PWD/packages/py-core/src:$PWD/services/bff/tests"
I=services/bff/tests/integration
python -m pytest --no-cov -m cluster -qx --tb=no "$I/test_my_data_owned.py::test_window_access" "$I/test_my_data_owned.py::test_web_admin_alone_has_no_personal_access"
```

**类型与窗口**。042 的 api/shell.py get_shell_session 以 defaultDomain 刷新当前会话。相同账号三枚 Cookie 不能固定三域。维护人分别核准并设置 A、B 的默认域，逐场取新会话，结束时恢复独立登记的原值并重读。每域分两套上文 T031 和 T016 数据。分别运行下列对应命令，scope 每次只取 all、parent、child 之一。先用 --collect-only 确认选中 50 和 2 项。窗口场每域至少 1600 次分页检索，先确认预算和有效期，不与他区并跑。

```bash
scope=all
python -m pytest --no-cov -m cluster -qx --tb=no "$I/test_my_data_types.py" -k "$scope-"
python -m pytest --no-cov -m cluster -qx --tb=no "$I/test_my_data_owned.py::test_ordered_scope" -k "$scope-"
```

**浏览器**。显式指定 CTX_E2E_BASE_URL 为获准 HTTPS 源，使用 045 专用 MEMBER、ADMIN 和共享 login 帮助函数支持的登录方式。不用普通业务账号。按夹具用 -g 替换下列选择器，普通入口、同一浏览器、独立统计、统计局部失败、第 400 页、全部非表类型分别执行。切域失败保留场还需 CTX_E2E_048_DOMAIN_WRITE=approved。异常退出人工复核默认域。

```bash
node_modules/.bin/playwright test --config tests/e2e/playwright.config.ts --project=chromium --workers=1 --retries=0 --max-failures=1 --trace=off 'my-data-.*spec.ts' -g '头像入口'
```

**关注写入**。生产未注入 FollowActions，verified 默认为空。首场通过不能启用 G1–G4。需独立的同权索引、排序、可见性和直接关系证据以及获批隔离委托能力。阻塞期间不得设置写标记。G4 单独核准后才按上文 T045 和浏览器预约分别执行以下命令，两场间重新确认双方初态与审计采集。不得通过重跑恢复。

```bash
python -m pytest --no-cov -m cluster -qx --tb=no "$I/test_my_data_follow.py"
node_modules/.bin/playwright test --config tests/e2e/playwright.config.ts --project=chromium --workers=1 --retries=0 --max-failures=1 --trace=off my-data-follow.spec.ts -g '两人先后关注'
```

### 共享演示环境只读冒烟

与专用夹具完全分离。仅在主协调再次确认部署版本并授权窗口后，由开发方在仓库根执行。禁止调试日志、截图、浏览器追踪、录像和连接复用。未指定显式参数时拒绝启动。脚本只使用本次指定的两个演示账号，通过现有登录助手保留当前 Persona，禁止操作默认偏好、领域、关注、故障注入和任何其他业务写入。登录退出之外只允许检索和摘要的只读 POST。仅输出枚举与核对结果。逐个场次执行，不要用作负载测试。

```bash
export CTX_E2E_BASE_URL=https://ctx.stephenwebsite.net
export LD_LIBRARY_PATH=/tmp/ctx-preview/usr/lib/x86_64-linux-gnu
node tests/e2e/my-data.readonly.mjs --approved-read-only --scope-only
node tests/e2e/my-data.readonly.mjs --approved-read-only --owned
node tests/e2e/my-data.readonly.mjs --approved-read-only --relations
```

第一条仅核实活动 Persona 和领域状态类别。第二条至多 8 页，复核混合结果前缀、总数、表数和表与列的摘要引用及独立表集合。第三条仅在已部署 63f2256 且当前样本仍满足独立零值前提时验证数据库、表与混合关注。省略最后一项选择器的只读诊断模式额外抽查 006 正桶中最多六类的首屏与摘要，不能代替专用验收。会话结束应见两次 logout-ok。未确认退出、超时或身份变化均立即报告，不自动重跑。

如另获授权核对真实界面，使用上节相同的 HTTPS 配置执行下列命令。工程师账号 1440 像素，管理员账号 390 像素。仅在两者拥有数据均超过一页且当前关注已核实为空时适用。检查首项摘要、第二页、统计不变及切到关注后的空态。不会点击变更按钮。

```bash
node tests/e2e/my-data.readonly.mjs --approved-read-only --panel
```

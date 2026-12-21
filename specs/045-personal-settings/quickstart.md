# 045 验证指南

本轮已授权本地开发与离线检查。真实依赖、浏览器联验、部署及写入验证仍待单独预约。

## 离线评审

从仓库根目录执行，使用已有 Git、Python 和 PyYAML，不安装依赖。

```bash
git branch --show-current
cat .specify/feature.json
git diff --check 219153a HEAD
git diff --exit-code 741ff97 HEAD -- specs/phase2-prototypes/batch-1/review.{html,md}
git status --short -uall
python3 -B - <<'PY'
from pathlib import Path
import re, yaml
f = Path("specs/045-personal-settings")
p = (f / "plan.md").read_text()
s = (f / "spec.md").read_text()
for key, count in [("FR", 21), ("SC", 11)]:
    ids = set(re.findall(r"^- [*][*](" + key + r"-[0-9]{3})[*][*]", s, re.M))
    assert len(ids) == count and all(i in p for i in ids)
d = yaml.safe_load((f / "contracts/settings.yaml").read_text())
assert len(d["paths"]) == 4 and d["security"] == [{"session":[]}]
assert all(op["security"] == [{"session":[]}] for path in d["paths"].values() for op in path.values())
assert all(k.startswith("/bff/v1/settings/") for k in d["paths"])
PY
```

预期为 045-personal-settings 及同名指针，两次 diff 无输出，断言通过。按[分区协议](contracts/integration.md)与[模型](data-model.md)检查强制会话、八个可见性键和写入失败分支。无需开启本地服务。

## B1-R2-045 离线回归

在本工作树使用已准备的锁定依赖和本树源码。与其他分支共用的重型检查锁只负责本机调度。以下均为定向单元与契约检查，不启动服务。

```bash
export PYTHONPATH="$PWD/services/bff/src:$PWD/packages/py-core/src:$PWD/services/bff/tests:$PWD"
flock /tmp/onto-phase2-b1-heavy.lock python -m pytest -q \
  services/bff/tests/unit/test_settings*.py services/bff/tests/contract/test_settings*.py \
  services/bff/tests/unit/test_shell_*.py services/bff/tests/contract/test_shell_contract.py \
  services/bff/tests/unit/test_persona_current.py services/bff/tests/unit/test_persona_directory.py
flock /tmp/onto-phase2-b1-heavy.lock pnpm --filter @contexture/web test \
  src/shell/settings/__tests__ src/__tests__/shell-persona src/__tests__/shell-nav-editor \
  src/__tests__/shell-usermenu --maxWorkers=1 --no-fsModuleCache --testTimeout=15000
```

- 第二轮 047 装配使用 `timeout=None`。第六轮已接入可选受信上限，配置及入口截止点均缺时返回 503。仅测试客户端在 ASGI state 注入夹具截止点。不得用浏览器请求头或 OM 单次请求超时代替。混合检索未核准。
- 048 本人范围来自公共门禁，已验证类型集合为空，完整关注关系未确认。未知统计必须为 null。047 与 048 不凭登录实例、会话标识或令牌签发范围证明。
- 049 保留按请求绑定的本人和管理授权、审计目标。生产不预建跨请求的自定义属性实例。个人简介与个人值尚无 V7 写入证据。
- 预约后的 `tests/e2e/settings-integration.spec.ts` 使用现有 045 专用 ADMIN、MEMBER 夹具。前者是双管理员，后者无 Persona 管理权且是固定名 t045-a 的直接成员。要求 047 具备受信聚合时限，049 可读本人值。此脚本未经真实运行。

## 实施后的前置与自动化

仅限另行授权的隔离测试环境。使用仓库锁定的 Node、pnpm、Python 3.12、uv、Docker，准备真实 Keycloak、OM 2.1.1、BFF 和 Web 测试部署及指定集群上下文。按角色准备两名互不共享资料的测试用户、织境和 OM 管理身份四种组合、本人 ViewAll 与编辑权可独立撤销的夹具、重名 Persona、直接与继承策略、父子与前缀相近的领域、双标签资产和已知计数。只用测试数据。契约合入后先在失败测试提交运行对应检查，再执行全套。

```bash
uv sync --all-packages
pnpm install --frozen-lockfile
pnpm --filter @contexture/ts-api generate
pnpm --filter @contexture/ts-api check
uv run pytest services/bff/tests/contract
pnpm --filter @contexture/web test:coverage
pnpm --filter @contexture/ui test:coverage
make lint
make components-check
make patches-check
# 下列全套回归仅在预约窗口执行，make test 包含集成套件
make test
make coverage-check DIFF_BASE=219153a8b42bf65c5d83cf119ff91176bb07620f
make e2e
```

全部成功且变更行覆盖率 ≥80%。单元测试覆盖状态转换和拒绝组合，契约测试覆盖四个操作与旧客户端，真实依赖验证委托、授权、写入和审计。E2E 按下列场景复验。未接入的业务分区只能验注册、不可用状态与返回，不能记为联验通过。

### V1 入口与授权

- 在 006 设置搜索、筛选、选择和滚动。分别用有资格管理员及普通工程师从头像进资料、偏好（各 ≤2 击）、权限（≤3 击），关闭比对背景四项。核对菜单顺序、待办独立、050 禁用位置、空组隐藏、子菜单键盘、退出失败重试及仅结束织境会话。
- 按 SC-002 六组逐一对照菜单、直接锚点、跨区及直接 BFF 请求。无会话和仅 Bearer 返回 401，已知拒绝 403，未知不可用。access 的 200 只返回八个三态字段。模拟旧 visible 后撤权，业务请求仍拒绝。未知资格不显示内容。
- 四种管理员组合验证独立导航、046 管理和详情预选。仅织境管理员无本人 ViewAll 时逐个直达其余七项目标均不得加载。独立导航只列许可目标，真实读回和拒绝留稿各验一次。双管理员两条入口编辑同一对象。成员详情仅按获准 userId 请求。

### V2 编辑、深链与返回

从资料进团队再开成员详情，逐层返回检查焦点、筛选和滚动。窄屏 Esc 先收移动导航。分别用 Esc、取消、子关闭、子遮罩退出编辑，检查焦点、重开原值、无穿透。失败重试保留输入，编辑中外层操作无效。再试显式链接、未知目标、关闭、返回前撤权与换人，旧请求故意晚到，断言旧草稿、历史和数据回填均为零。首次 Persona 选择不可借 Esc 跳过。

### V3 本人资料

核验已验证非技术邮箱及 SC-003 四类隐藏情况，检查隐藏值未出现在响应。核对只读字段、缺失首选名、团队跳转、049 插槽独立失败与刷新。对未改、取消、清空、多行及包含标记的纯文本、普通失败重试、拒绝和冲突分别复验。保存后重新打开及重登比对原文，检查其他用户、其他字段与扩展值未变。伪造目标、额外字段、原始补丁均被拒绝。未确认、审批和作业均不得显示成功。

### V4 权限来源

直接授予、团队继承和重叠来源逐一对照 OM 真实摘要，允许与拒绝可重叠。重读时依次制造摘要失败、仅摘要拒绝、外层撤权、换人和迟到响应。前两组仅保留独立可读关系，后两组清全部旧数据。再测仅关系失败、空数据、未配置、恢复重读，失败无伪零计数。

### V5 Persona

按故事 4 逐项复验零项、唯一、多项稍后、有效默认、系统回退、写失败、失效、初始化与切换失败。分别选择两个重名 UUID，翻页和搜索后固定名仍对应。已设 A 再选系统默认 B，读回 B 只报已切换，刷新保留 B，重登仍多项无有效默认则重选。系统默认改为 A 后分别读回持有的 B、A、空或已失效 B，仅第一种可恢复 B。核对切换不导航、不增权。

### V6 偏好与切域

- 两用户轮换开关、手动展开、切模块、刷新、切域、850 与 851 像素切换，检查两栏同时展开零次。存储读失败回常规，写失败每次提示仅本页生效。
- 菜单应用和清除领域不打开资产面板。048 两标签各填关键词、设类型、翻页、选中，再测成功、失败、重载失权共六次。成功同会话重核后仅恢复原标签和过滤，第一页按 048 FR-009 选择。失败保留原域和视图。失权、换人、重复重载不得恢复旧意图。
- 与 047、048 对照目录、普通资产及子域、纯标签、混合索引、无领域知识页、表列六组。排除前缀兄弟域，团队资产只读，继承列不重复计数。检索浏览上限与完整统计分开按 048 验。

### V7 写路径放行矩阵

1. 客户端契约测试比较老 request、request_write、WriteOutcome 形状与行为。构造投影不同的 GET 与 PATCH，同一有效版本 1 和 1.25 分别生成 `W/"1.0"`、`W/"1.25"`，即使无强响应标签也按受信版本验证。缺失版本、布尔、非有限、来源或 UUID 不同、跨主体、通配、列表、换行、浏览器头均不能作为写条件，绝无无条件重试。
2. 真实 OM 对每项分别验证写前后版本变化、旧版本 412 和原值未被覆盖。双窗口从同一原文编辑，先提交新稿，再提交旧稿及旧稿清空，均应 409 并保留输入，禁止直接重试，提示后主动重读再编辑。再以测试同步屏障让两个本人请求同时完成最后读取，竞争写入只允许一次成功。对无关字段并发检查无覆盖。区分预检失败与存储条件零命中。
3. 逐项记录 User 简介新增、修改、清空，049 扩展增改清，046 Persona 标量和直接关系，049 Type 定义增改。使用经授权的上游真实依赖事务测试验证写中失败回滚，从公开接口复读实体、关系、历史和副作用，禁止 BFF 直查 OM 库。不能证明落库条件、版本推进和完整回滚时该项保持禁写。
4. 046 在确认后另改系统默认，再尝试设置、替换、取消及编辑原默认，必须拒绝旧确认并刷新重确认，竞争不允许误清其他记录。049 对同名追加并发不得丢失定义或重复创建。单记录 ETag 不能单独满足这两组。未证实路径返回 503 om.conditional_write_unavailable。审批延后、断线、净化或读回不一致不得计成功。
5. 按 trace_id 核对授权依据、读写结果、拒绝和冲突审计，日志与指标无原始输入、邮箱、凭据或验证符。开发方在后续 acceptance.md 逐项记录版本、结果、证据及未通过原因。

## 联审补验及证据责任

- V1。仅织境管理员与双管理员分别走独立导航和允许的预选入口。模拟 completed 但再 GET 返回默认、fallback_error、403、超时或不一致，均不报保存，不覆盖当前导航。只在读回同目标配置一致后通知并关闭。未完成写入不得抢先更新。
- V3、V5。原默认 A、当前 B、保存失败时重取 profile，确认 personalDefault 仍为已核实 A。另测已核实无默认、缺系统值、持有列表失败、重名、系统值变化和重登，分别区分 null、失败和真实引用。042 原客户端仍能读取旧结构。
- V4。令直接角色允许某操作、团队策略拒绝同一操作。核对两条路径各自的 allowedOperations 和 deniedOperations、同一策略多路径、规则数与顶部两个集合，清除一条路径后重读。缺失规则时整个摘要失败，已授权成员关系保留。
- V6。分别测试同一会话正常令牌刷新、同账号重新登录、遗漏跨标签通知、会话在应用前或重载中变化、无标记和存储拒绝。有效连续性比较仅在第一种通过。确认新旧客户端兼容，不同实例不恢复，应用前不一致不写。伪造可见标记不能扩大 048 范围或读取非自有表。对照有域与全部领域下的成员目录、/permissions/type、category=field 翻页均无 domain，普通列表仍带域。混合搜索包含符合原条件的无域知识页，排除无域普通表和不满足原 should 的页面。对 GET、POST、聚合及实体类型计数分别断言。
- V7 证据链。045 负责记录经批准的构建、依赖版本、用例、时间、脱敏 trace_id、前后版本与公开读回。先以旧条件验证预检 412。再由相应实体负责人提供同构建上游真实事务测试证据，标明两个写请求均已通过版本预检、条件更新前的同步屏障、影响行数及事务提交或回滚。若路径先锁定再校验，记录锁获取顺序和锁内版本拒绝，不能伪称命中零行分支。另在授权的事务测试中验证发生副作用后提交前失败，核对主记录、历史、关系及扩展无部分残留。公开读回和错误码只作佐证。不可定位竞争阶段或无回滚证据时该路径禁写且验收阻塞，不改上游、不直查数据库。
- 证据分段。故事阶段只跑对应本地测试，留下红测提交、转绿结果及待预约项。公共审计先通过读、写、拒绝、异常、脱敏测试。真实验证时先按实体做 V7 分项准入，跨区只补版本差异及相互影响，最终一次全套回归仍须执行。同一构建同一用例复用证据索引，范围或版本变化重测。全套自动化结束后才编写 acceptance.md，之后交负责人手验。

## 第四轮离线复核

从根目录用项目 Python 运行以下检查。输入仅限隔离留存的脱敏 JSON，禁止提交真实样本、凭据、原始请求、条件头和个人资料。

```bash
python -m pytest -q services/bff/tests/unit/test_settings_{bio_evidence,profile,outbound,audit,domain_scope}.py
python services/bff/tests/settings_bio_evidence.py < "$BIO_EVIDENCE"
corepack pnpm --filter @contexture/web exec vitest run --maxWorkers=1 src/shell/settings/__tests__/ src/features/my-data/host.test.tsx src/__tests__/shell-{usermenu,persona,domain,nav-editor}.test.tsx
```

第二条仅在取得证据后单独运行。输入形状见 services/bff/tests/unit/test_settings_bio_evidence.py 的 example()，该夹具只用于检查脚本本身。

- 根字段 build 为 69b4f421，actor 和 target 均以 self 表示已核对的本人。cases 包含 add、edit、clear、stale、stale_clear、race、extension、rollback、approval，每案使用独立 trace 代号。before、after、readback 包含数值 version、bio（空值为 null）和 extension、other_fields、other_user、history、relations、effects 的等价性代号。以独立读回核对最终快照。
- condition 为从同次读取版本归一化的弱条件示意值（如 W/"1.2"），submitted 为输入代号或清空的 null。新增、修改和清空核对 completed。旧稿与过期清空核对 precheck 冲突。并发、扩展交错与审批核对 zero_rows 或 locked_reject，所有 conflict 都需提供 winner。审批另核对 queued 与 before 相等。rollback 要求 after_update 阶段 failed 且完整快照不变。
- 脚本只核对材料内部一致性。仍须预约同构建真实事务、审批与独立读回验证，核实条件进入存储、失败回滚及副作用。不能以脚本通过启用写入或替代 T009、T035、T038、T072。

## 第五轮复跑与交接

在根目录使用锁定依赖和本地 Chromium。以下只收集真实用例并运行断网检查。共享重任务用同一把锁。Python 使用本树源码和已安装的项目解释器。

```bash
export PYTHONPATH="$PWD/services/bff/src:$PWD/packages/py-core/src:$PWD/services/bff/tests:$PWD"
python -m pytest -q services/bff/tests/unit/test_settings_lab.py
python -m pytest --collect-only -m cluster -q services/bff/tests/integration/test_{om_conditional,settings_bio,settings_scope}.py
corepack pnpm exec tsc --noEmit --skipLibCheck --strict --module esnext --moduleResolution bundler --target es2022 tests/e2e/settings-*.spec.ts
corepack pnpm exec playwright test -c tests/e2e/playwright.config.ts --list 'settings-.*spec.ts'
flock /tmp/onto-phase2-b1-heavy.lock corepack pnpm --filter @contexture/web build
node --experimental-strip-types tests/e2e/settings.offline.mjs
```

T069 需本地已有 Chromium 及动态库。本轮用 LD_LIBRARY_PATH=/tmp/ctx-preview/usr/lib/x86_64-linux-gnu 补齐本机动态库。脚本断网、禁服务工作线程、不监听端口，只处理本地文件和显式内存夹具。联合稿与分项稿各核对两种宽度的菜单、分组、资料、权限返回和偏好。构建另查键盘、焦点、层间返回、同名标签、冲突、权限部分失败、受限入口和撤权。对照交互及布局，不做像素比对。编辑入口文案按仅编辑简介取“编辑简介”。本轮未取用真实数据。

### 仅供后续获批隔离窗口

- T009、T035、T067 的三个 cluster 文件分别收集 4、8、5 例。需由获批 pytest 插件提供 settings045，接口见 services/bff/tests/settings_lab.py 的 Window 和 Lab。仓库不含该设施或凭据。逐案 open 分配独立数据并在退出时回收。先确认隔离授权和 OM 构建 69b4f421，再提供真实本人委托 OmClient、上下文、两个独立 BFF 会话及独立只读 OM 观察端（基址含 /api/v1/）。使用 t045- 专用用户与不同 UUID 对照用户。并发案两个会话对应同一人，分权案按用例分配不同主体。
- 按 stage 名联动设施的预检后屏障、更新后提交前故障、排队审批、撤权传播与恢复。mutations 按本轮请求顺序提供实际 trace、版本、命中行数及阶段，effects 独立观测副作用。屏障、事务证据或观察端缺失时阻塞，不允许回放结论。先在批准的隔离设施核实 V7 上游原子性及回滚，再按批准范围验证 BFF。新增案原简介为空，其他写案使用已有非空原文。扩展交错另需 049 授权文本属性。分权案第一主体有本人和成员读取权限、扩展值、拥有和关注各有可读记录，第二主体仅织境管理员且无本人 ViewAll。未接入设施前不得将收集或离线拒绝证据测试计作实跑。
- 真实浏览器六个文件共 17 例。预约后按授权设置 CTX_E2E_045=1。以下后缀均带 CTX_E2E_045_ 前缀，账号须为 t045- 专用夹具。ADMIN 双管理员可预选 t045-a 并关联 MEMBER，SECOND 用于换人，NAV_ONLY 无本人 ViewAll，LOGOUT_RETRY 首次退出返回服务端失败且会话仍有效。NAV_READ 可读 t045-nav-denied 且拒写，另需 NAV_DENY=1。GRANTS 和 GRANTS_REVOKE 提供直接与继承来源，恢复后替换旧角色。PREF_DOMAIN 和 DOMAIN 提供可切换的非当前根域。PERSONA_USER 和 PERSONA_CHANGE 提供同名 t045-a、t045-b，另需 PERSONA=1。BIO_USER 需 BIO=1，BIO_EXTENSION 另需 EXTENSION=1 及 t045-text。开关只控制测试选择，不能赋权。按控制台隔离步骤同步撤权、默认项与持有关系变化，脚本最多等 60 秒，以实际 BFF 读回判断结果。

## 第六轮离线复核及预约清单

### T068 宿主与成员聚合

- 047 的受信进程配置为 `BffSettings.member_aggregate_timeout_seconds`，通过 `CTX_MEMBER_AGGREGATE_TIMEOUT_SECONDS` 加载秒数。只接受有限正数且严格小于当前路由上限 60 秒（deploy/charts/bff/values.yaml 的 requestTimeout）。非法配置启动失败。未配置且无受信入口截止点时返回 members.not_configured，不发起聚合。入口截止点更早则以入口为准。禁止用浏览器传值或单次 OM 超时设置预算。
- 当前未选择生产秒数，未改部署。实际窗口须先核实网关是否更短、完整目录与权限检查耗时，再批准同时早于网关的上限。mixed_verified 仍为 False，组资产另验。不要用单元测试数字配置实际环境。
- 在 apps/web 运行 `node_modules/.bin/vitest run --maxWorkers=1 src/shell/settings/__tests__/MemberRefresh.test.tsx`。测试只替换写传输及读取夹具，使用 App 宿主、046 表单与三个活动 047 视图。保存确认后按相同 epoch 核对候选及名单各一次、受影响详情一次。随后重新读取会话、入口权限、会话及 046 直接成员。换登录或撤权必须销毁原视图，不得重放原名单。生产不注入测试写传输。
- 根目录按第五轮的 PYTHONPATH 运行 `python -m pytest -q services/bff/tests/unit/test_settings_batch.py`。使用内存 OM、模拟引擎与真实 FastAPI 生命周期。另跑同目录 test_navigation_merge.py、test_settings_profile.py、test_write_outcome.py、test_settings_outbound.py，核对目标和异常语义。

### T072–T074 真实证据分工

按 V7 → 全套自动化 → 联合核收顺序，同一构建、主体、范围及夹具版本才可共用记录。记录用例 ID、时间、实际授权依据、脱敏 trace、独立读回及失败原因。不得复用测试桩结果填充真实验证。脚本以下分别相对 services/bff/tests/integration 和 tests/e2e。

| 范围 | 已有脚本和待实测断言 |
| --- | --- |
| T072 | test_om_conditional.py、test_settings_bio.py 和第五轮 settings045 协议。核实预检、竞争、版本推进、回滚、审批及扩展交错，先取得相同构建的真实事务证据。未提供观察设施时继续阻塞。 |
| T073 | test_settings_scope.py 与 settings-*.spec.ts 覆盖主体、双窗口、授权、重登和切域。核对前述 V1–V6 及全套命令，分开记录未选中用例和真实执行结果。 |
| T074 046 与 047 | settings-integration.spec.ts 核对入口、目标及逐层返回。persona-members.spec.ts、members.spec.ts 联查移除直接成员后继承仍在、撤权与目录名单。用 test_members_assets.py、test_my_data_types.py 对账同域组资产，并检查只读。 |
| T074 048 | my-data-owned.spec.ts 两标签分别核对应用、清除和失败保留。故障拦截仅作界面验证，实际失败需另留证据。test_my_data_owned.py、test_my_data_types.py 与 my-data-filter.spec.ts 对账父域、子域、前缀兄弟、列与统计、10000 条浏览上限和未知统计。按 V6 另核纯标签、混合索引及无域页。test_my_data_follow.py 与 my-data-follow.spec.ts 核对有权表关注与撤销。 |
| T074 049 | custom-properties-edit.spec.ts 与 test_custom_properties_values.py 对照清空及整数零，核实另一用户、邻项、简介不变，重新登录独立读回。 |

T075 的正式验收文档须等自动化结束后按 US、SC、实测版本与逐步预期编写。T076 再登记负责人手验、复验与联合 PR 的评审及 CI 记录。以上索引不代表已执行。

## 第七轮现场分窗准备（未执行）

首窗只核对头像入口、关闭后焦点和页面保留，以及仅织境管理员的分区拒绝。确认 Web/BFF 同构建（本轮起点 9155e31）、Keycloak 回调登记、浏览器信任证书链、本人委托可用、Chromium 已安装。用独立进程安全注入 CTX_E2E_BASE_URL（HTTPS 源，无尾斜杠）及 CTX_E2E_045_<角色> 和对应的 CTX_E2E_045_<角色>_PASSWORD。三个专用 t045- 主体分别是 MEMBER（织境工程师，有本人 ViewAll）、ADMIN（双管理员，有本人 ViewAll）、NAV_ONLY（仅织境管理员，无本人 ViewAll）。不要在命令行、调试日志、报告或仓库写入口令。禁用浏览器调试日志、录制与凭据导出。

仅获分配窗口后在根目录执行。预检只检查输入，不登录，不判断实际授权。无 CTX_E2E_045=1 时六个文件默认跳过。单独开启总开关会选中部分需要配合改数据的场景，必须保留文件与标题筛选。

```bash
CTX_E2E_045=1 node --experimental-strip-types tests/e2e/settings-preflight.mjs MEMBER ADMIN NAV_ONLY &&
CTX_E2E_045=1 corepack pnpm exec playwright test -c tests/e2e/playwright.config.ts --project=chromium --workers=1 --retries=0 --trace=off settings-host.spec.ts -g '从头像进入|仅织境管理员'
```

首窗不修改业务数据。登录可能创建会话及触发首次同步，出现首次 Persona 选择时仅点稍后。用例结束销毁隔离浏览器上下文，窗口负责人回收测试会话及临时凭据。发生异常先停，记录脱敏用例名、构建和结果，不重试写请求。其余角色、开关与操作员同步见第五轮。撤权、默认、持有关系、切域、导航、简介及扩展值另排窗口。每项先由夹具负责人登记隔离对象及原状态，用例结束或异常时按批准的恢复流程还原并换会话独立读回。发现并发变化、结果未知或恢复失败就隔离对象，禁止强行覆盖。无法恢复的用例只用可销毁夹具。

BFF 默认排除 cluster。下列命令要求已批准的外部 pytest 插件提供 settings045，按窗口分别运行，插件模块名由现场负责人指定。第一组需要 web、om、both、member 以及撤权与恢复控制。第二组仅限 V7 专项，需同构建隔离设施和事务观察，不能在普通只读窗口试写。收集通过不证明夹具存在。

```bash
python -m pytest -p "${APPROVED_PLUGIN:?}" -m cluster -q services/bff/tests/integration/test_settings_scope.py
python -m pytest -p "${APPROVED_PLUGIN:?}" -m cluster -q services/bff/tests/integration/test_om_conditional.py services/bff/tests/integration/test_settings_bio.py
```

第七轮离线准备已核对预检单测 2 例、严格类型、ESLint 和 Prettier。Playwright 收集 17 例，首窗准确命中 3 例。pytest 收集 17 例。尚未运行任何现场场景，未改变写入门禁或任务状态。

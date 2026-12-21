# 049 · 验证指南

[规格](spec.md) · [计划和门禁](plan.md) · [路由及状态](contracts/integration.md) · [数据模型](data-model.md)

以下从仓库根运行。第七轮按授权仅在共享站点执行[独立只读冒烟](acceptance.md)，使用单独脚本与演示账号。下述专用身份、隔离快照及写入门禁均须另行授权与预约，禁止在共享环境执行。

## 1. 离线检查

使用本地 Python 3、PyYAML、jsonschema。以下脚本只解析本地文件，核实 6 个操作及全部引用。

```bash
python3 - <<'PY'
from pathlib import Path
import yaml
from jsonschema import Draft202012Validator
root = Path.cwd()
file = root / "specs/049-custom-properties/contracts/custom-properties.yaml"
spec = yaml.safe_load(file.read_text())
seen = set()
def check(obj, src):
    if isinstance(obj, list):
        for v in obj:
            check(v, src)
    if not isinstance(obj, dict):
        return
    if "$ref" in obj:
        path, _, fragment = obj["$ref"].partition("#")
        target = (src.parent / path).resolve() if path else src
        assert target.is_relative_to(root) and target.is_file()
        if (target, fragment) in seen:
            return
        seen.add((target, fragment))
        value = yaml.safe_load(target.read_text())
        if fragment:
            for part in fragment.lstrip("/").split("/"):
                value = value[part.replace("~1","/").replace("~0","~")]
        check(value, target)
    for v in obj.values():
        check(v, src)
check(spec, file)
for schema in spec["components"]["schemas"].values():
    Draft202012Validator.check_schema(schema)
ids = [op["operationId"] for path in spec["paths"].values()
       for method, op in path.items() if method in {"get","patch","post"}]
assert len(ids) == len(set(ids)) == 6
assert all((root/"contracts/openapi/bff.yaml", "/components/schemas/"+k) in seen
           for k in ["Ref","WriteOutcome"])
assert (root/"contracts/schemas/error.json","") in seen
print(len(seen), "references", len(ids), "operations")
PY
```

用浏览器断网直接打开 [分项原型](prototype/index.html#properties)。从用户类别新建整数，去资料保存 0 再清空。搜索只读枚举。文本两端加空格，内部留两个空格，重开后核对内部空格，再提交纯空白。部分失败时首次失败保留原文，第二次成功。在可编辑项点“模拟另一窗口先保存”，检查保留草稿与重新读取。对照 [联合稿](../phase2-prototypes/batch-1/review.html#properties) 复核身份切换、入口、返回与窄屏表现。示例不能验证真实授权与原子写。

## 2. 实施后的工程验证

前置条件为已按锁文件准备 Python 3.12、uv、Node 22、pnpm 11.20.0 及本地依赖，045 已提供外壳注册、公共审计与条件写能力，049 契约已合入主契约。用例收集和类型检查不计实际运行通过。依赖安装只使用经批准的来源。

```bash
uv sync --all-packages --frozen
pnpm install --frozen-lockfile
pnpm --filter @contexture/ts-api generate
pnpm --filter @contexture/ts-api check
uv run pytest services/bff/tests/unit services/bff/tests/contract -k 'custom_properties or om_client_rules or write_outcome'
pnpm --filter @contexture/web test
pnpm --filter @contexture/web build
make lint
```

先确认并提交对应失败测试，再提交最小实现并重构。每故事先跑本故事用例，全套验证另行执行。所有操作验证成功与拒绝、无会话、未知授权、无效输入、409、读取失败与写后结果未知。检查主契约中 6 个 operationId 不重复，既有 042/006 路由与生成类型兼容。用伪造身份、非法类别、额外写字段、无条件请求、原始头与越权直达验证拒绝，检查审计不含明文。不得把仅有公共测试命中视为通过。

### T055 断网 Chromium 实跑

使用已安装的 Playwright Chromium、Node 22 和本树同版本 Web 构建产物。若需重新构建，先按 §2 执行 web build。无需服务器、登录账号或现场变量。当前机器使用已有离线动态库，系统已提供依赖时可省去首行。

```bash
export FONTCONFIG_FILE=/tmp/phase2-r9.3hIwliPp/fonts.conf  # 或本机可用的中文字体配置
export LD_LIBRARY_PATH=/tmp/ctx-preview/usr/lib/x86_64-linux-gnu
flock /tmp/onto-phase2-b1-heavy.lock timeout 130s node --experimental-strip-types tests/e2e/custom-properties.offline.mjs
```

旧稿标签仅作历史回归。分类改版按 spec.md 的 FR-003 和 acceptance.md 手验步骤检查构建版，截图输出至 test-results/049-categories/。

核对 390×844、1280×844 各输出联合稿、分项原型与构建版三条通过记录。浏览器上下文断网并禁用 Service Worker，拦截 HTTP 和 WebSocket，仅读取指定目录的静态文件与内存 GET 夹具。写请求、外部地址、未匹配路径或页面异常都会失败。每个视口应有用户定义三次、表和术语定义各一次、本人值两次。此项独立于下节预约脚本，不使用已部署应用，不验证真实委托及持久化。

第八轮追加配色回归。执行上方命令前先在 apps/web 下用本地 node_modules/.bin/vite build 重建 dist。脚本在内存中打包并挂载真实 DefinitionEditor 和 ValueEditor，不提供写适配器，样式取自构建产物。等待过渡完成，再以 getComputedStyle 检查历史原型配色、构建版定义标题底线、输入焦点、编辑器按钮和本地校验错误。脚本收集两个视口差异，最终断言列表为空。需核对最终退出码，单个页面的交互通过日志不代表颜色检查已经通过。

## 3. 真实依赖与端到端验证

使用统一安排的隔离 OM 2.1.1、Keycloak 和部署流水线构建的同提交 Web/BFF。准备不同 Type 授权与本人字段授权的测试身份、隔离用户和表单、预置其他类型及精确超范围值，记录初始版本和读回快照，禁止把凭据写进仓库。定义作用于整个类型，只能在专用隔离实例验证新增。测试数据清理由环境负责人按隔离实例生命周期处理。以下为最终全套回归命令，须先完成下节独立门禁验证和对应故事实现。

```bash
uv run pytest -m cluster services/bff/tests/integration/test_custom_properties_*.py -k "not upstream_gate"
pnpm exec playwright test -c tests/e2e/playwright.config.ts --project=chromium custom-properties.spec.ts
make test
pnpm --filter @contexture/web test:coverage
pnpm --filter @contexture/ui test:coverage
make coverage-check DIFF_BASE="$(git merge-base HEAD main)"
```

浏览器套件由统一环境提供目标地址和登录条件，必须核准目标后运行。覆盖率基线以 PR 实际合并基点复核，新增和修改行至少 80%。集成与关键 E2E 必须有真实依赖，跳过、空收集及只用模拟数据均不能签收。

### 第七轮分窗执行

主协调确认部署提交、可查审计、窗口范围后才执行所选命令。每次从仓库根新开独立子进程，仅注入本窗口所需的变量。CTX_E2E_BASE_URL 必须是获批的 HTTPS 源，不含尾斜杠、用户名、口令、路径或查询串。禁止打印环境、登录响应、原值、版本、Cookie 或完整日志。以下 Python 命令沿用本机已有解释器和本树代码。浏览器使用 §2 的本机离线动态库和 headless shell。

```bash
export PYTHONPATH="$PWD/services/bff/src:$PWD/packages/py-core/src"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
py049=/root/src/OntoContexture/.venv/bin/python
```

1. 匿名 GET 窗口无需账号、预置数据或插件。固定核对 user/table/glossaryTerm 定义、本人值及 glossary/glossaryTerm 创建读取。独立客户端不跟随重定向、不继承代理或 Cookie。预期 6 项均返回 401、no-store 及标准未登录错误。对账 045 拒绝审计。未给开关时显式选择执行会失败，pytest 默认排除 cluster。

```bash
CTX_E2E_045=1 CTX_E2E_049_READ=1 "$py049" -m pytest -p pytest_asyncio.plugin -m cluster -q --tb=short -x services/bff/tests/integration/test_custom_properties_anonymous.py
```

2. 无管理入口窗口要有 CTX_E2E_045_CP_HIDDEN，具备 Web 和个人设置访问资格，属性分区为 denied。无需定义。只读脚本的登录助手默认使用隔离账号同名口令，若不符合现场登录规则须先与 045 协调。此命令只选两个视口，预期入口隐藏、直达拒绝、零属性请求。两开关缺一会跳过，账号缺失或格式不符会失败。两项都要通过。

```bash
: "${CTX_E2E_BASE_URL:?需要预约源}"
CTX_E2E_045=1 CTX_E2E_049_READ=1 node_modules/.bin/playwright test -c tests/e2e/playwright.config.ts --project=chromium --workers=1 --retries=0 custom-properties.spec.ts -g 'US1 定义读取与禁写 HIDDEN$'
```

3. 其余 52 个 cluster 用例需要现场提供函数级 cp049 插件。不得只用远程 BFF 地址替代同一客户端内的请求观测。下例仅选 T053 的 basic/glossary，CP049_PLUGIN 是现场明确交付且审查过的 Python 模块名。命令中的 node id 先通过 --collect-only 比对。禁写版定义和本人值的部分测试会向 BFF 发拒绝验证 POST/PATCH，须另获窗口，不能放入纯 GET 组。

```bash
"$py049" -m pytest -p pytest_asyncio.plugin -p "${CP049_PLUGIN:?需要预约插件}" -m cluster -q -x --tb=short 'services/bff/tests/integration/test_custom_properties_creation.py::test_creation[basic-200-glossary]'
```

4. 写入窗口依 §3 下述 G2–G4 顺序，按 node id 逐个执行。先由现场负责人确认可丢弃快照、两个副本、故障撤销及身份权限恢复方案，未确认不得开写。异常立即停止，保留脱敏审计，结果未知不重试。由夹具负责人解除故障、恢复权限并回收隔离实例，重建下一用例的独立快照，核对两端基线。禁止删除定义、回写整份扩展或还原共享环境。只读窗口结束时关闭隔离浏览器上下文、由身份负责人回收会话，无属性数据恢复操作。

### 本轮只读验收脚本

tests/e2e/custom-properties.spec.ts 使用现有 045 专用隔离身份选择器。仅收集可执行下列命令，不加载现场变量。

```bash
env -i PATH="$PATH" HOME="$PWD/.venv" node_modules/.bin/playwright test --list --project=chromium -c tests/e2e/playwright.config.ts custom-properties.spec.ts
```

实际执行须在获准的窗口设置 CTX_E2E_045 和 CTX_E2E_049_READ 均为 1。使用 045 约定的 CTX_E2E_045_CP_ 前缀，夹具名仅用 t045- 隔离账号。HIDDEN 无入口，RESTRICTED 只拒绝表，其余 READ、CREATE、EDIT、BOTH 各有三类非空定义。VALUE_DENIED、VALUE_READ、VALUE_EDIT 分别无本人查看、只读、拥有编辑权，后两组预置一个零和未填写项。此脚本验证写保护期间均无写入口，可写验收须另外完成。

创建读取按 PRESENT、EMPTY、DENIED、FAILED 分别选择隔离窗口与对应测试身份。PRESENT 只有 Type 基本查看权，分别预置 glossary.key 和 glossaryTerm.key。EMPTY 需独立空目录快照，DENIED 只有表单权，FAILED 在核准的失败夹具中验证依赖不可用。定义是全局数据，按快照用 Playwright 的 -g 选择对应状态，不用换账号冒充空目录。脚本不创建、删除或更改任何属性。浏览器断言只计 BFF 请求，仍须按实际委托审计复核上游调用。收集结果与未执行的用例均不计验收。

### 独立验证入口与证据

以下只在后续获准的隔离窗口运行。前置为 ADR、本人授权及 045 公共审计和条件写均已核定。先证明读取、写回、授权拒绝都有可关联的主体、调用方、令牌来源、授权依据、目标范围及结果，日志不含凭据、原值或版本标记。审计缺失则停止。

services/bff/tests/integration/test_custom_properties_definitions.py 和 test_custom_properties_values.py 已分别包含名为 upstream_gate 的专项测试。针对产品行为先确认并提交失败测试。独立上游能力用例仅取证，在测试范围内使用隔离会话 WebContext、045 审计接口及 request_versioned / request_write_if_match，限定专用 Type 或本人 User UUID 和预审单项补丁。测试不经过 049 生产写路由，不直接访问数据库，不接受自定义头或提权。按路径分别执行，再复验正式路由，不用测试夹具的成功代替产品成功。

```bash
uv run pytest -m cluster services/bff/tests/integration/test_custom_properties_definitions.py -k upstream_gate
uv run pytest -m cluster services/bff/tests/integration/test_custom_properties_values.py -k upstream_gate
```

### 第五轮脚本与隔离窗口交接

只收集用例时，在工作树根目录执行以下命令。pytest 默认排除 cluster，必须显式指定标记。浏览器列表按文件名核对，不能以整个工程收集数代替专项数量。

```bash
uv run --offline --no-sync pytest --collect-only -m cluster services/bff/tests/integration/test_custom_properties_*.py
env -i PATH="$PATH" HOME="$PWD/.venv" node_modules/.bin/playwright test --list --project=chromium -c tests/e2e/playwright.config.ts | grep 'custom-properties'
```

**预约前置** 现场负责方需通过专用 pytest 插件提供名为 cp049 的函数级夹具，接口见 services/bff/tests/custom_properties_gate.py 的 Window、Isolation 和 Evidence。仓内没有真实登录、撤权、故障注入或审计汇聚插件。未提供夹具不得执行，缺失即报错。收集和内存自检只证明脚本结构与判定逻辑。禁止将单测替身用于现场。每个 case 独立恢复可丢弃快照，不能在共享实例运行或用删除定义清理。

- open(case, target) 提供同源 browser 客户端，匿名组无会话。创建组按 glossary 和 glossaryTerm 分别准备 basic、empty、form_only、unknown、anonymous、revoked。basic 和 empty 仅拥有 Type.ViewBasic，前者只有对应的 target.key，后者无定义。form_only 仅有表单查看，unknown 为无法确认授权。revoked 首次可见，transition("revoke") 后同会话必须被拒绝。rights 为夹具核对的相关授权集合，不能从被测响应倒推。接口样例中的 intakeForm.ViewBasic 仅是验证侧的表单查看标识。
- table 管理组按 hidden、restricted、read、create_only、edit_only、both 准备。四组可见身份预置 t049.key，不存在 t049.new。仅在禁写版本核验 POST 拒绝，OM 写计数必须为零。只读浏览器用例独立核对搜索、清筛选不多发 BFF 请求，现场按 trace 再对账 OM。user 组按 missing_field（无字段条目且 ViewAll 允许）、field_deny、deleted、masked、roles 准备。first_extension_reads 只计首次本人 GET 的完整 extension 请求数。
- 独立门禁的 authorized 仅含本次已单独批准的 action_case。primary 和 replica 为同一隔离登录经 045 require_settings_context 验证的委托上下文与两个独立 OmClient，分别指向预审副本，限定同一类别、Type UUID、本人 UUID。管理使用 table，edit 要求 EditAll，append 同时要求 Create 与 EditAll。只允许编辑已有 t049.key 的非空描述或显示名，或向已存在的数组追加唯一 t049.new（大小写竞争组包含其全大写形式）。缺根、仅 Create、重复键和类型目录未能核实均不得发送写请求。任何门禁失败即停止该路径，不能将脚本挂到运行时。
- 本人组预置文本 t049.key、整数 t049.a~/0、超限邻项 t049.huge = 9007199254740993。zero 初值非零，clear 必须已填写，text 初值与保存内容不同。last 使用单键快照，clear 后必须独立读回空对象。race 两个请求均完成重读后放行，必须一条成功、一条 412，审计确认一次有效变更。rollback 要求 transition 在事务写入后、提交前触发真实失败，确认回滚且两端快照未变。revoked 在首次读取后撤销相应编辑权。bio 由已另行核准的 045 操作更新简介，旧属性稿不得提交。不得仅模拟 HTTP 错误。
- evidence 只返回核准的脱敏计数和核查结果。audited 表示读、写和拒绝事件所需字段均已核对。writes 和 commits 只统计本用例 049 发往 OM 的写请求与生效次数，排除 045 简介和夹具控制。rollback、relations_intact、bio_intact 需有独立事务证据、缓存与关系读回、简介核验。无法取得时不得标真。测试失败禁止上传响应内容、凭证和版本摘要。
- 浏览器写回归独立放在 tests/e2e/custom-properties-edit.spec.ts。每次只选一个用例和视口，CTX_E2E_045=1，且对应能力 CTX_E2E_049_EDIT、CTX_E2E_049_APPEND 或 CTX_E2E_049_VALUE 已单独获准为 1，简介另需 CTX_E2E_045_BIO=1。沿用 CP_ 前缀身份，编辑组无显示别名，预置 t049.key、t049.neighbor、t049.a~/0，末项组仅有非零整数值。EDIT_RETRY 和 VALUE_RETRY 在隔离依赖中首次保存返回可修正的 422，REORDER 和 REMOVED 在读后切换预置快照，禁止真实删除。BOTH 的初始快照没有 t049.new。使用同一浏览器上下文开双窗，按提交次序验证旧稿，双权同名追加并行点击并检查一条 200、一条 409。真正抵达 OM 时的交错另由 race 验证。047 用例另需 CTX_E2E_047=1、CP_VALUE_EDIT 可查成员、不同的 CP_VALUE_OTHER 可查看本人值。前者的文本非空且整数可见，另一账号使用独立浏览器上下文。不得复用管理员凭据。

#### 第六轮新增预约条件

第六轮仅离线收集 52 项（定义 17、本人值 23、创建读取 12）。每次只允许一个已审的 action_case，两个副本不得共用 HTTP 客户端。以下均须先确认隔离授权和快照，不能用内存自测替代。

- edit_display 预置非空描述和不同于 t049 display 的显示名或无显示名。先 test 原键，只改显示名。append_case_race 在两个副本分别追加 t049.new、T049.NEW。只接受一个成功和一个条件冲突，双端保留实际胜者的精确名称、描述与 string 引用。字段目录身份变化须阻断旧稿。两组均逐项核对未改内容。
- clear_ordinary 预置非 73 的合法整数。049 完成最后一次读取后，transition("ordinary") 由独立获准的普通非条件写入者把 t049.a~/0 改成 73。049 必须收到条件冲突，双端版本已推进且只保留普通写入，049 一次请求、零提交。该写入者不得由 049 代行。
- clear_pending 需真实审批挂起并返回非空申请标识，clear_unknown 需无可确认结果且未提交的响应。各有一次请求、零提交，双端版本和内容不变，不自动重试。若现场无法产生相应状态，保留阻塞。禁止记录申请标识、版本或内容。
- 049.gate 的 submitted 只代表已提交请求。成功路径另核对 049.gate.verify 读回审计，须在两端版本、内容、操作计数、邻项和关联证据通过后才记 completed，核验不通过记 failed。待审批和未确认不得计为成功。该调用方只用于测试目录内验证。

#### 预约驱动与断言（B1-R5）

- 先单独选择禁写快照或已放行的路径。禁写版用例要求可见组无编辑器、遇到权限不足为 403，仅 Create 的有效新名为 503，已存在及大小写同名为 409，委托写入为零。若已开放部分路径，应保留禁写版单独回归，不能把该组预期改成成功。上述批量命令只示意套件范围，每次按批准的场景与快照筛选。
- cp049 的 browser 必须把真实浏览器会话请求交给与 primary.om 共用专用 HTTP 客户端的同提交 BFF。只读场景用 measure_reads 在该客户端内直接观测 GET 路径及 fields，拒绝任何写尝试，结束恢复钩子。禁止另配一个不经该客户端的远程实例或用预录请求列表替代。table 可见组把真实 Playwright 异步 Locator 作为 table_panel，定位已进入表分类、搜索为空、列表已就绪的自定义属性区域。使用无显示别名、无 t049-no-match-fixture 匹配项的独立快照。脚本自行填搜索、点击清除、核对可见原键恢复和各步 OM 增量为零。冻结并发背景流量，按同一次的审计复核。创建组分别核对一次对应目标读取，匿名零次，撤权前后分开计数。本人组直接核对 extension 的 UUID 和读取次数。
- T028 的 append_missing_root、append_empty_array、append_duplicate 三个独立 table 快照分别缺少 customProperties、值为 []、存在 T049.NEW，双权、目录完整、版本可用。只读预检直接检查类别响应，依次要求拒绝不完整数据、确认空数组可构造追加计划、拒绝重名，三者均禁止发写。空数组真实并发另用 append_race 切换至空集合再验一轮。缺根无安全写路径，保持关闭。T042 的本人动作仅用 user，遮罩原值禁止进入补丁。只有独立批准的 action_case 能参与现场验证。
- 只读 Web 的每个可见组预置 t049.enum 枚举。写入 Web 的 CP_BOTH 在用户、表和术语分别预置无别名的 t049.enum、t049.neighbor，均无 t049.new。六组新增再编辑要求同时批准 EDIT 和 APPEND，每组换全新快照。CP_BOTH_RETRY 同样准备，首次新增真实拒绝 422，重试成功。CP_EDIT_RETRY、CP_VALUE_RETRY 也必须观测到 422 后 200。每次独立核对写次数、有效变更、引用及其他实体值。浏览器收到 200 不足以证明事务提交次数。
- CP_EDIT_REVOKED、CP_APPEND_REVOKED、CP_VALUE_REVOKED 由现场在读后、保存核权前撤销相应写权，仍可读。CP_EDIT 和 CP_VALUE 各加 _PENDING、_PROGRESS、_UNKNOWN 三套独立快照，分别通过审批策略、后台处理和已获批的结果不明故障触发，核对 200 待审批、200 处理中、502 未确认，禁止自动重放。只在真实可构造的条件下运行，不可用时记阻断，不拦截改写响应。
- CP_VALUE_EDIT 在写窗口使用独立初值，整数为 4，文本非空，另有 t049.huge 精确值 9007199254740993 和 t049.enum 只读项。不要复用只读窗口的零初值。双窗先在甲保留整数草稿再由乙写 0、文本或简介，冲突后重读再主动编辑。九组输入在取消非法草稿后独立重开核对原值，每个合法值再开核对。SC-007 的交错与事务证据仍按 §3 版本验证执行。
- 写浏览器脚本在核准后按用例标题选择，例如同时满足 CP_BOTH_RETRY 和对应准入条件后使用 `pnpm exec playwright test -c tests/e2e/playwright.config.ts --project=chromium custom-properties-edit.spec.ts -g '1280 .*新增取消'`。不得整批打开写权限。只收集时沿用上方 --list，不提供任何现场变量。每个实际窗口记录提交、快照标识、授权范围、用例通过与阻断数，禁记凭据和生产原值。

### 版本验证先于写能力放行

1. 分开验证 Type 编辑、Type 追加、User.extension。用相同主体、同一实体的最新数值 version 构造 045 EntityTag，核对 OM 条件为 `W/"<version>"`，版本 1 与 1.25 的编码分别为 W/"1.0"、W/"1.25"。改变 GET fields 使投影不同，确认强标签不参与写入。非数值、负值、缺失版本、跨 UUID 和通配要求拒绝且上游写入为零。
2. 两窗口从同一基线编辑。先做甲成功乙旧稿，再由测试同步点让两条请求都完成读取后并行送达 OM。证明针对相同字段至多一次有效变更，后者为可识别冲突。重读版本、属性值、Type 引用和缓存可见性。再以受控失败验证事务回滚。对同一登录会话、普通非条件写者造成版本合并的情况单独检查。仅收到 412 或仅前端禁用均不能证明原子保护。
3. 新增分别用仅 Create 和 Create 加 EditAll。公开 PUT 同名可能覆盖，禁止将它用作安全新增测试的实现。验证受控追加、空集合、同名和大小写变体并发、配置校验、已有值与引用完整性。能力不足时检查禁写、明确限制和无误报，产品成功项记为阻断。仅 Create 无安全路径时不向上游发写请求，正式路由实现后复验 503 和上游零写请求，单列 SC-002 未达、影响范围、证据及负责人待决事项。双权追加若未通过，SC-001、SC-004、SC-007 对应新增场景也保持阻断。不得以双权结果关闭仅 Create 缺口。
4. 已证实冲突返回 409，失权 403，版本能力不足 503。普通拒绝、网络中断、审批、异步任务、已写但读回错误分开验证，不能重放不明结果。所有案例核对脱敏审计、trace_id、tenant_id 以及授权依据。

## 4. 验收清单

| 路径 | 测试动作 | 预期 |
| --- | --- | --- |
| SC-001 | 三类别各新增文本与整数，搜索、改显示名和描述，检查长度 1/256/257、特殊字符、重复与跨类同名 | 六组按原键读回，零误改。未通过 G2 时明确记未达标 |
| SC-002 | 六组定义权限与三组值权限，按四种公共身份检查菜单、深链、返回、保存前撤权与切换人 | 无越权显示或写入，返回不恢复前一身份。外层有权但 Type 不可见者仍可按授权填写本人值 |
| SC-003/004 | 文本修剪及纯空白清空、0、最后项清空、重填。三条写路径注入可恢复失败并重试及取消 | 保留原始输入，读回符合 Q7，成功仅一次，其他值、他人资料和定义不变 |
| SC-005 | 术语与术语库各自读有定义、空、拒绝、失败。033 另验启用表单缺失、空字段兼容旧必填、现行优先、含点名称和无法匹配 | 八组可辨。033 不漏必填，050 非前置条件 |
| SC-006 | 枚举和复杂值按权限查看、尝试改写、清空及修改相邻字段 | 只读或不可见，不可准确显示时明确提示，无损保留 |
| SC-007 | 同定义同字段和不同字段、同值改写和清空、不同值、简介与值、并发同名新增 | 七组均无静默覆盖，必要时用户重读重填。与 045 验证双向失效 |
| SC-008 | 按故事 2 场景 9 输入九组数据，旁置超范围值与遮罩键 | 三组无损通过、六组拒绝。超限与遮罩不得伪造或回写 |

逐项在桌面与 390px 窄屏核对布局、键盘焦点、Esc、空态、加载、部分失败、禁写及重读。前期只留脱敏测试证据。全部自动化验证结束后单列编写 acceptance.md，按宪法记录前置、耗时、隔离数据、可复制命令、故事与 SC、逐步预期和实测、版本、偏差、真实阻塞及验收记录。通过后由负责人手验并独立评审。033 后续联验另行排期，不作为 049 独立验收前置，未验不得记通过。

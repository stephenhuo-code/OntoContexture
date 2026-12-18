# 049 · 验证指南

[规格](spec.md) · [计划和门禁](plan.md) · [路由及状态](contracts/integration.md) · [数据模型](data-model.md)

以下从仓库根运行。本轮仅执行定向离线验证，结果见 tasks.md。第 3–4 节须另行授权与预约。不要访问共享业务数据、重置集群或删除属性定义。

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

前置条件为已按锁文件准备 Python 3.12、uv、Node 22、pnpm 11.20.0 及本地依赖，045 已提供外壳注册、公共审计与条件写能力，049 契约已合入主契约。以下 -k 名称和浏览器用例名为预定测试命名，未落地前不可据此报告通过。依赖安装只使用经批准的来源。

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

## 3. 真实依赖与端到端验证

使用统一安排的隔离 OM 2.1.1、Keycloak 和部署流水线构建的同提交 Web/BFF。准备不同 Type 授权与本人字段授权的测试身份、隔离用户和表单、预置其他类型及精确超范围值，记录初始版本和读回快照，禁止把凭据写进仓库。定义作用于整个类型，只能在专用隔离实例验证新增。测试数据清理由环境负责人按隔离实例生命周期处理。以下为最终全套回归命令，须先完成下节独立门禁验证和对应故事实现。

```bash
uv run pytest services/bff/tests/integration -k custom_properties
pnpm exec playwright test -c tests/e2e/playwright.config.ts --project=chromium custom-properties.spec.ts
make test
pnpm --filter @contexture/web test:coverage
pnpm --filter @contexture/ui test:coverage
make coverage-check DIFF_BASE="$(git merge-base HEAD main)"
```

浏览器套件由统一环境提供目标地址和登录条件，必须核准目标后运行。覆盖率基线以 PR 实际合并基点复核，新增和修改行至少 80%。集成与关键 E2E 必须有真实依赖，跳过、空收集及只用模拟数据均不能签收。

### 本轮只读验收脚本

tests/e2e/custom-properties.spec.ts 使用现有 045 专用隔离身份选择器。仅收集可执行下列命令，不加载现场变量。

```bash
env -i PATH="$PATH" HOME="$PWD/.venv" node_modules/.bin/playwright test --list --project=chromium -c tests/e2e/playwright.config.ts custom-properties.spec.ts
```

实际执行须在获准的窗口设置 CTX_E2E_045 和 CTX_E2E_049_READ 均为 1。使用 045 约定的 CTX_E2E_045_CP_ 前缀，夹具名仅用 t045- 隔离账号。HIDDEN 无入口，RESTRICTED 只拒绝表，其余 READ、CREATE、EDIT、BOTH 各有三类非空定义。VALUE_DENIED、VALUE_READ、VALUE_EDIT 分别无本人查看、只读、拥有编辑权，后两组预置一个零和未填写项。此脚本验证写保护期间均无写入口，可写验收须另外完成。

创建读取按 PRESENT、EMPTY、DENIED、FAILED 分别选择隔离窗口与对应测试身份。PRESENT 只有 Type 基本查看权，分别预置 glossary.key 和 glossaryTerm.key。EMPTY 需独立空目录快照，DENIED 只有表单权，FAILED 在核准的失败夹具中验证依赖不可用。定义是全局数据，按快照用 Playwright 的 -g 选择对应状态，不用换账号冒充空目录。脚本不创建、删除或更改任何属性。浏览器断言只计 BFF 请求，仍须按实际委托审计复核上游调用。收集结果与未执行的用例均不计验收。

### 独立验证入口与证据

以下只在后续获准的隔离窗口运行。前置为 ADR、本人授权及 045 公共审计和条件写均已核定。先证明读取、写回、授权拒绝都有可关联的主体、调用方、令牌来源、授权依据、目标范围及结果，日志不含凭据、原值或版本标记。审计缺失则停止。

在 services/bff/tests/integration/test_custom_properties_definitions.py 和 test_custom_properties_values.py 分别建立名含 upstream_gate 的测试。针对产品行为先确认并提交失败测试。独立上游能力用例仅取证，在测试范围内使用隔离会话 WebContext、045 审计接口及 request_versioned / request_write_if_match，限定专用 Type 或本人 User UUID 和预审单项补丁。测试不经过 049 生产写路由，不直接访问数据库，不接受自定义头或提权。按路径分别执行，再复验正式路由，不用测试夹具的成功代替产品成功。

```bash
uv run pytest services/bff/tests/integration/test_custom_properties_definitions.py -k upstream_gate
uv run pytest services/bff/tests/integration/test_custom_properties_values.py -k upstream_gate
```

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

# 049 · 验证指南

[规格](spec.md) · [计划和门禁](plan.md) · [路由及状态](contracts/integration.md) · [数据模型](data-model.md)

当前仅可验设计和离线原型。以下从仓库根运行。第 2–4 节为未来实施并获准使用隔离环境后的验证步骤，本轮未运行。不要访问共享业务数据、重置集群或删除属性定义。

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

前置条件为已按锁文件准备 Python 3.12、uv、Node 22、pnpm 11.20.0 及本地依赖，045 已提供最终注册与条件写能力，049 契约已合入主契约。以下 -k 名称和浏览器用例名为预定测试命名，未落地前不可据此报告通过。依赖安装只使用经批准的来源。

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

先观察对应失败测试，再提交最小实现。所有操作验证成功与拒绝、无会话、未知授权、无效输入、409、读取失败与写后结果未知。检查主契约中 6 个 operationId 不重复，既有 042/006 路由与生成类型兼容。用伪造身份、非法类别、额外写字段、无条件请求、原始头与越权直达验证拒绝，检查审计不含明文。不得把仅有公共测试命中视为通过。

## 3. 真实依赖与端到端验证

使用统一安排的隔离 OM 2.1.1、Keycloak 和部署流水线构建的同提交 Web/BFF。准备不同 Type 授权与本人字段授权的测试身份、隔离用户和表单、预置其他类型及精确超范围值，记录初始版本和读回快照，禁止把凭据写进仓库。定义作用于整个类型，只能在专用隔离实例验证新增。测试数据清理由环境负责人按隔离实例生命周期处理。

```bash
uv run pytest services/bff/tests/integration -k custom_properties
pnpm exec playwright test -c tests/e2e/playwright.config.ts --project=chromium custom-properties.spec.ts
make test
pnpm --filter @contexture/web test:coverage
pnpm --filter @contexture/ui test:coverage
make coverage-check DIFF_BASE=14c66fc
```

浏览器套件由统一环境提供目标地址和登录条件，必须核准目标后运行。覆盖率基线以 PR 实际合并基点复核，新增和修改行至少 80%。集成与关键 E2E 必须有真实依赖，跳过、空收集及只用模拟数据均不能签收。

### 版本验证先于写能力放行

1. 分开验证 Type 编辑、Type 追加、User.extension。用相同主体、同一实体的最新数值 version 构造 045 EntityTag，核对 OM 条件为 `W/"<version>"`，版本 1 与 1.25 的编码分别为 W/"1.0"、W/"1.25"。改变 GET fields 使投影不同，确认强标签不参与写入。非数值、负值、缺失版本、跨 UUID 和通配要求拒绝且上游写入为零。
2. 两窗口从同一基线编辑。先做甲成功乙旧稿，再由测试同步点让两条请求都完成读取后并行送达 OM。证明针对相同字段至多一次有效变更，后者为可识别冲突。重读版本、属性值、Type 引用和缓存可见性。再以受控失败验证事务回滚。对同一登录会话、普通非条件写者造成版本合并的情况单独检查。仅收到 412 或仅前端禁用均不能证明原子保护。
3. 新增分别用仅 Create 和 Create 加 EditAll。公开 PUT 同名可能覆盖，禁止将它用作安全新增测试的实现。验证受控追加、空集合、同名和大小写变体并发、配置校验、已有值与引用完整性。能力不足时检查禁写、明确限制和无误报，产品成功项记为阻断。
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

逐项在桌面与 390px 窄屏核对布局、键盘焦点、Esc、空态、加载、部分失败、禁写及重读。后续 acceptance.md 记录前置、耗时、隔离数据、每步证据、版本、偏差和真实阻塞，提交独立评审与负责人手验。

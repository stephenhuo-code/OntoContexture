# 047 验证指南

工作目录为仓库根。当前仅授权离线静态检查与内存测试。评审时对照[接口边界](contracts/integration.md)、[字段与状态](data-model.md)及[验收口径](spec.md)。原型数字仅为示意。

## 当前可执行的离线检查

使用本地已有 Python、PyYAML 和 jsonschema，仅读取工作树。检查七个操作、参数、引用、Schema、正反例与 006 类型范围。此检查不代替正式 OpenAPI 合约测试。

```bash
python3 -B - <<'PY'
import ast, json, re, yaml
from pathlib import Path
from jsonschema import Draft202012Validator as Validator, FormatChecker
root = Path("specs/047-members")
file = root / "contracts/members.yaml"
api = yaml.safe_load(file.read_text())
assert api["openapi"] == "3.1.0" and api["security"] == [{"session": []}]
assert len(api["paths"]) == 7
def resolve(ref):
    if ref.startswith("#/"):
        target = api
        for key in ref[2:].split("/"):
            target = target[key]
        return target
    assert ref == "../../../contracts/schemas/error.json"
    return json.loads((file.parent / ref).read_text())
for ref in re.findall(r"""\$ref: ['"]?([^'"\s]+)""", file.read_text()):
    resolve(ref)
ops = set()
for path, methods in api["paths"].items():
    assert path.startswith("/bff/v1/members/") and list(methods) == ["get"]
    op = methods["get"]
    ops.add(op["operationId"])
    assert set(op["responses"]) == set("200 401 403 404 409 422 502 503 504".split())
    params = [resolve(p["$ref"]) for p in op["parameters"]]
    assert {p["name"] for p in params if p["in"]=="path" and p["required"]} == set(re.findall(r"{(\w+)}",path))
    assert path in (root/"contracts/integration.md").read_text()
assert len(ops) == 7
response = api["components"]["responses"]["MemberError503"]
error = response["content"]["application/json"]["schema"]
assert all(op["get"]["responses"]["503"]["$ref"] == "#/components/responses/MemberError503" for op in api["paths"].values())
rule = dict(error, allOf=[resolve("../../../contracts/schemas/error.json"), error["allOf"][1]])
assert resolve(error["allOf"][0]["$ref"]) == api["components"]["schemas"]["MemberError"]
Validator.check_schema(rule)
check = Validator(rule)
for code in ("members.not_configured", "members.access_unknown", "members.unavailable"):
    assert check.is_valid(dict(code=code, message="x", trace_id="t"))
assert not check.is_valid(dict(code="members.other", message="x", trace_id="t"))
assert not check.is_valid(dict(code="members.unavailable", message="x"))
schemas = api["components"]["schemas"]
for name, schema in schemas.items():
    Validator.check_schema(schema)
def valid(name, data):
    schema = dict(schemas[name], components=api["components"])
    return Validator(schema, format_checker=FormatChecker()).is_valid(data)
uid = "00000000-0000-4000-8000-000000000001"
ref = dict(id=uid, type="user", name="x")
assert valid("UserRef", ref) and not valid("UserRef", dict(ref, email="x"))
assert valid("MemberPath",[uid]) and not valid("MemberPath",[uid,uid])
node = dict(team=dict(ref,type="team"),teamType="Group",path=[uid],hasVisibleChildren=False)
assert valid("TeamNode",node) and not valid("TeamNode",dict(node,userCount=1))
team = dict(node=node,defaultRoles=dict(state="ready",value=[]))
assert not valid("TeamDetail",team)
assert valid("TeamDetail",dict(team,defaultPersona=dict(state="ready",value=None)))
assert valid("MemberAssetPage",dict(state="ready",items=[]))
assert valid("MemberAssetPage",dict(state="unverified"))
assert not valid("MemberAssetPage",dict(state="unverified",items=[]))
tree = ast.parse(Path("services/bff/src/contexture_bff/adapters/om_search.py").read_text())
types = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.AnnAssign) and n.target.id=="ENTITY_TYPES")
assert set(schemas["TeamAsset"]["properties"]["entityType"]["enum"]) == set(types)-{"tableColumn"}
print(len(ops), "GET", len(schemas), "schemas OK")
PY
```

## 实现后准备与自动化

仅在后续实现获准、正式契约合入及隔离测试窗口开放后执行。需 Python 3.12、uv、Node ≥22、pnpm 11.20.0、容器测试依赖，以及项目已授权的测试身份和真实 OM、索引、身份服务。先确认 045 公共审计、目录及混合策略、注册与可见性注入，以及 046 判重和写后失效协议。缺少必要能力时关闭受影响功能并阻断验收。下面生成与校验步骤由主协调在本区契约失败测试先提交后按 045 → 047 → 046 → 048 → 049 集成，合并后重生成。以下命令假定测试名称含 members，比较基线为本地 main。测试未收集、跳过、依赖缺失均须单独记录。

```bash
uv sync --all-packages --frozen
pnpm install --frozen-lockfile
pnpm --filter @contexture/ts-api generate
pnpm --filter @contexture/ts-api check
uv run pytest services/bff/tests/{unit,contract,integration} -k members
pnpm --filter @contexture/web test
make lint
make test
pnpm --filter @contexture/web test:coverage
pnpm --filter @contexture/ui test:coverage
make coverage-check DIFF_BASE="$(git merge-base HEAD main)"
pnpm --filter @contexture/web build
```

首次契约和行为测试应在实现前按预期失败并独立提交。实现后复跑全绿且新增及修改行覆盖率至少 80%。另在授权的隔离集群由项目测试流程执行 `make e2e`，核实真实依赖集成与浏览器路径均实际执行。不得用模拟上游代替集成。故障与乱序可先在单元或契约层注入，真实依赖无法安全复现的部分列为待验。

## 场景与判定

准备可回收的测试夹具，记录可见实体的类型、UUID、直接关系、路径与领域作为独立预期。使用正常登录流程，等待已知索引更新，分开记录更新前后的表现。每项逐页收集后核对完整集合及重复数，检查 BFF 响应和页面两层。无需在 047 内建档或修改关系。

1. **V1 · SC-001**　桌面和窄屏从菜单与直达各验证用户及团队查看权的四种组合。双允许默认用户，单允许只见获准标签，双拒隐藏且直达被拒。再撤销 personal、置权限未知、切身份和重放旧目标。仅团队权对照有成员组和空组，节点、摘要、提示、分页和直达均无人数及个人引用。Esc 逐层恢复来源和焦点，切身份不恢复旧页。
2. **V2 · SC-002**　混入 044 及其他来源、删除、Bot、同名和不可见对象，令命中跨两页且中间页经授权裁剪后为空。检索姓名、用户名、中文组合输入、混合大小写、空白和字面特殊字符。核对全页、清空、切域及 046 候选的集合一致性。跨页选择保持，失败不清草稿。改变已读前缀后续页应失效并提示重读。
3. **V3 · SC-003**　从用户、组成员和具备 046 管理权的直接成员三个入口打开同一用户。选择适用入口核对无分配、仅直接、仅继承、重叠和多团队继承。分别检查角色、Persona、组默认值、不可见来源及无显示名回退。令重名对象分处不同页，核对 Q3 固定名，再消除重名。检查撤权后不会沿管理入口读取详情。
4. **V4 · SC-004**　同一部门挂两个父级，含两组、跨组成员及同名不同 ID。逐路径展开、收起、返回，再依次隐藏一条和全部父路径。只剩完整路径，最后节点不出现且不提升。指定失效路径不得跳转。部门、分部和业务单元按可见成员并集验证，组织根不汇总。注入循环和停滞游标应停止并提示，不能递归失控。
5. **V5 · SC-005**　选组与 048 按相同可见范围及归属对账。全部域、父域、子域分别覆盖同名前缀兄弟、无域普通资产、无域知识页面、标签、列、同名异 ID、仅个人拥有、仅关注、他组和重复命中。单独对照 042 纯标签豁免与混合查询。跨 10,000 条核对排序、去重与末页。切域成功清旧选择，失败保留原范围。摘要重查 ID 与归属，个人引用按权裁剪。管理员与普通用户查看前后核对目录、角色、Persona、所有权及关注关系均未改变。
6. **V6 · SC-006**　分别复现空数据、无匹配、局部失败、整体失败、拒绝及待配置。对比已执行且精确零命中、超时或分片失败、缺分片或合成零结果。仅第一类显示空，其余分别提示失败或暂时无法核实。后页失败保留已授权区域。恢复后重试，逆序送达旧搜索、旧路径和旧身份响应，旧内容出现次数须为零。

### 联审补充反例

- V1、V6 对照接入协议的三种 503，验证仅 members.not_configured 提示联系管理员，members.access_unknown 清空受影响的旧资料、历史及缓存，members.unavailable 保留获准的独立区域。检查读取和拒绝公共审计包含受信主体、调用方、令牌来源、授权依据、目标范围及结果，不含凭据。
- V2、V4、V5 核验公共客户端出站参数。目录和成员关系不注入领域，仍以本人授权。切换浏览领域和 OM 保存领域分别对账，记录服务端限制。dataAsset 必须仅一次应用混合条件，保留原过滤，禁止无域普通资产。用受控时钟和真实请求分别核验预算来源、共享期限、深页重放及取消，按数据模型记录分位数与新增调用数。缺期限禁用，超时返回 504，不得截断。
- V3 在 046 移除直接关系时保留旧详情在途请求，确认成功后调用 047 失效接口，再放行旧响应。打开中与重新打开两种情况均需重取，只保留已核实继承。重取失败不得复活旧值或重复写入，切身份后旧通知无效。
- V5、V6 用精确非零候选分别覆盖全部合法排除、只首批排除、归属证据缺失、索引与权威记录矛盾。依次应为已核实空、继续取后页有效行、不可核实、不可核实。执行失败单独显示错误，不可核实不得通过 G4。

按 [G1–G6](plan.md) 保存脱敏的预期差异、测试版本、实际覆盖率、性能读数、审计及 trace 关联证据，检查日志无敏感参数。测试结束由夹具所有者清理隔离数据并复核。前期仅留脱敏测试证据，T066 完成全部自动化验证后由 T067 单独编写完整手验文档 acceptance.md，T068 再进行负责人手验并记录结论，缺证据不得通过。

## D1–D4 离线夹具矩阵

| 范围 | 输入 | 独立预期 |
| --- | --- | --- |
| D1 | personal 通过，用户和团队按允许/拒绝两两组合 | 双允许优先用户，单允许只见对应标签，双拒绝隐藏。用户未知或撤权清引用，保留获准团队 |
| D2 | 044 用户甲、其他来源同名乙、删除用户及 Bot，空中间页仍有 after | 可见集合为甲乙两个 ID，搜索大小写与首尾空白不改变集合 |
| D3 | 父 A、B 同指组 G，G 与组 H 共享甲 | 两条路径独立，同父去重，汇总甲一次，撤 A 仅 B，撤 B 不提升 G |
| D4 | P、Q 同显示名异固定名分处两页，P 直接且经 G 继承 | 两处 P 均标固定名，046 移除直接关系并重取后仅保留 G 来源。移除重名后显示简名 |

## 本分支离线复跑

在仓库根目录使用已安装的本地依赖。只跑 047 的内存 ASGI、单元和 jsdom 用例，禁止将以下结果当作真实 OM、浏览器端到端或跨分支放行证据。

```bash
python -m pytest -q services/bff/tests/contract/test_members_api.py services/bff/tests/unit/test_members*.py --cov=contexture_bff.app.{member_access,member_assets,member_models,member_paging,member_tree,members} --cov=contexture_bff.api.members --cov=contexture_bff.adapters.om_members --cov-report=term-missing --cov-report=json:.venv/047-coverage.json
pnpm --filter @contexture/web exec vitest run src/features/members DirectMembers.test.tsx CandidateReadiness.test.tsx src/shell/settings/__tests__/batch.test.tsx --maxWorkers=1 --coverage '--coverage.include=src/features/members/**/*.{ts,tsx}' '--coverage.exclude=**/*.test.*' --coverage.reportsDirectory=coverage/members --coverage.reporter=text --coverage.reporter=lcov
cp apps/web/coverage/members/lcov.info apps/web/coverage/047-lcov.info
python -m tools.coverage_gate --base c4f4f2a --python .venv/047-coverage.json --lcov apps/web/coverage/047-lcov.info
pnpm --filter @contexture/ts-api check
flock /tmp/onto-phase2-b1-heavy.lock node_modules/.bin/tsc -p apps/web/tsconfig.json --noEmit
```

- V1、V6 在 test_members_api.py 逐路径核对 session_only、projection 和 operation_failures。断连与提前到期通过测试夹具模拟。MembersSection.test.tsx 验证受限标签、关闭详情释放层和中止。
- V2、V3 联看 test_members_users.py、MemberDirectory.test.tsx，检查输入法、过期响应、Persona 同名、限定 epoch 的失效重取及撤权后重新分页。
- V4 联看 test_members_tree.py、TeamDirectory.test.tsx，检查多父独立展开、按 ID 定位、后页成员返回焦点及团队单权不读用户。
- V5、V6 联看 test_members_asset_pages.py、TeamAssets.test.tsx，检查 10,001 条合成候选、零结果证据、组归属、域变更、个人引用撤权、后页失败和摘要清除。真实样本需另行预约。

## B1-R2-047 验证与联验前检查

成员前端测试集中在 `apps/web/src/features/members/__tests__/`。使用 Vitest 文件选择器 `src/features/members`，不需要运行真实服务。MemberIntegration.test.tsx 连接 045 的实际 App、设置宿主与 046 的直接关系差异函数，以内存响应核对从三处打开、Esc 返回、身份切换、直接分配移除和继承保留。对照联合稿与本区 members、teamDirectory、memberInfo、showTeam、memberChoices，检查单个分区标题、默认值未设置、受限引用、重名文案、路径选中与键盘焦点。窄屏实际布局、真实写后结果与现场审计仍待预约。

### 混合检索规则的离线诊断

以下命令只调用本树纯函数。c4f4f2a 输出 BLOCKED，f502391 已合入无域页面条件，不能据此启用混合检索。公共规则改变后再复跑并对照 tests/unit/test_members_asset_scope.py 的纯标签及显式页面反例。规则满足也不代表真实搜索能力通过。

```bash
python - <<'PY'
import json
from contexture_bff.adapters.om_client import apply_domain_rule
from contexture_bff.adapters.om_search import Criteria, query_params
raw = query_params(Criteria(page_size=100, sort_order="asc"))
params, _ = apply_domain_rule("GET", "/search/query", raw, None, "D", "auto")
assert params["index"] == "dataAsset"
rules = json.loads(params["query_filter"])["query"]["bool"]["must"][-1]["bool"]["should"]
page = {"bool":{"must":[{"term":{"entityType":"page"}}],"must_not":{"exists":{"field":"domains.fullyQualifiedName"}}}}
print("含无域页面条件" if page in rules else "BLOCKED: dataAsset 缺少无域页面条件")
PY
```

### 预约浏览器验证

Playwright 规范文件为 `tests/e2e/members.spec.ts`，与现有项目浏览器入口一致。当前仅可在无凭据环境以 `playwright test -c tests/e2e/playwright.config.ts --list --project=chromium members.spec.ts` 发现用例。发现数量不计验收。

待授权隔离窗口先由夹具负责人核实专用账号和独立预期，再在测试进程使用 CTX_E2E_047 前缀。开关 CTX_E2E_047 设为 1。后缀 BOTH、USERS、TEAMS、NEITHER 对应四种资源权限，均须有个人空间权限。SUBJECT 是两类用户可见身份都能准确命中的唯一测试账号。所有账号名以 t047- 开头。PATH_A、PATH_B 为同组两条可见完整路径，USER_IDS 为该组完整可见成员，BOTH_ASSETS、TEAMS_ASSETS 为按各自身份及同域与 048 独立对账的非空预期资产集合。每个路径和集合使用逗号分隔的 OM UUID。不得使用被测响应反填预期。浏览器覆盖 390 和 1280 两种宽度，检查成员请求无写入、名单无权时直达被拒、资产摘要无个人引用。现场补充记录身份重登、索引实况、批准预算和性能、审计及关系快照，按 G2–G6 验收。

## 第四轮复验（B1-R4-047）

从仓库根运行上文定向命令。使用锁文件对应的本树依赖。047 Web 测试已全部放在 __tests__。按文件名选取外区测试，兼容外区迁移。重型检查使用同一把锁串行运行。

```bash
python -m pytest -q --no-cov services/bff/tests/contract/test_members_api.py -k 'route_deadline or disconnect or budget or joint_runtime'
python -m pytest -q --no-cov services/bff/tests/unit/test_members_asset*.py
python -m pytest -q --no-cov services/bff/tests/contract/verify_members_joint.py
python -m pytest --no-cov -m cluster --collect-only services/bff/tests/integration/test_members*.py
pnpm exec playwright test -c tests/e2e/playwright.config.ts --list --project=chromium members.spec.ts
```

第三条是必须显式运行的联合门禁。合入 045 前 c4f4f2a 的预期观察为 5 失败、3 通过。不得据此放行。使用 045 的 2ca07bd 增量离线复验 8 项通过，在 f502391 直接复跑 8 项全部通过，含此前失败的 5 项。test_joint_runtime 同时核对公共审计 row_count，已确认空集为 0、单条为 1，失败及拒绝时省略。另联跑 test_joint_runtime 与 test_group_domain_not_pure_tag。既有测试和 CI 范围不变。

### 原型与操作核对

在联合稿和分项原型对照 members、teamDirectory、memberInfo、showTeam、memberChoices。用 Playwright 文件中的 390、1280 四种权限组合检查入口、标题、导航、仅获准的标签、搜索、Esc 返回及无写入口。仅团队身份不应有人员链接、可访问名称、人数或名单请求。新增的团队树检查要求 EMPTY_PATH（空组）及 PATH_A 各层有唯一可访问名称且在首屏页，SUBJECT 在组成员首页，SUBJECT_ID 为独立核验的同一账号 UUID。HIDDEN_SUBJECT、HIDDEN_ID 是同组不可见测试账号及其 UUID。PATH_B 与 PATH_A 的终点相同。查看网络响应与页面层次，焦点应回到同一成员。内存组件测试只能确认文案、状态、禁用及焦点，窄屏实际布局仍待浏览器复验。

### 预约脚本的独立输入

仅在获批窗口由运行器设置 CTX_E2E_047=1，并通过受控进程注入以下同前缀加下划线的值，禁止落盘、打印或附入报告。未授权时只执行收集，不读取会话。

- ORIGIN 为批准的隔离 BFF HTTPS 源，不带路径。SESSION_BOTH、SESSION_USERS、SESSION_TEAMS、SESSION_NEITHER、SESSION_EXPIRED、SESSION_OTHER_DOMAIN 是对应专用身份的短期会话。OTHER_DOMAIN 与 BOTH 同一主体且浏览域不同，EXPIRED 必须已失效。客户端仅发 GET，禁止跳转。
- DIRECTORY、SUBJECT_ID、ROLE_DIRECT、ROLE_INHERITED、PERSONA_DIRECT、PERSONA_INHERITED、USER_IDS、BOTH_ASSETS、TEAMS_ASSETS 分别按独立 OM 目录、用户、直接与继承关系、组成员、同域资产快照准备非空 UUID 列表。组资产按 048 同身份同域组归属子集核对。HIDDEN_PATH 是被隐藏父边阻断的完整路径，PATH_A、PATH_B 见上文。
- 授权后按 T063、T064 串行运行上述四份 integration 文件，移除收集选项并保留 cluster 标记。仅在隔离窗口由夹具负责人执行撤权、切域、关联关系调整及还原。另取脱敏审计、OM 页游标、授权边、索引分片及前后关系快照，按 V1–V6 对账。BFF 投影不暴露底座分片、隐藏总数或敏感字段，脚本本身不能证明底座证据齐全。

### 合入前复现 045 兼容性检查

以下命令仅从本地 Git 对象取两个已审核模块，临时目录位于本树被忽略的 .venv 下。其余组件和测试使用当前工作树。在仓库根、已设置项目 Python 导入路径的离线环境运行。测试使用内存传输，输出不能替代真实索引、记录审查或最终集成版本。

```bash
set -e
tmp=$(mktemp -d .venv/047-joint.XXXXXX)
git show 2ca07bd:services/bff/src/contexture_bff/audit.py > "$tmp/audit.py"
git show 2ca07bd:services/bff/src/contexture_bff/adapters/om_client.py > "$tmp/om_client.py"
python - "$tmp" <<'PY'
import contexture_bff, contexture_bff.adapters, sys, pytest
for package in (contexture_bff, contexture_bff.adapters):
    package.__path__.insert(0, sys.argv[1])
raise SystemExit(pytest.main([
    "-q", "--no-cov", "--tb=short",
    "services/bff/tests/contract/verify_members_joint.py",
    "services/bff/tests/contract/test_members_api.py",
    "services/bff/tests/unit/test_members_asset_scope.py",
    "services/bff/tests/unit/test_members_audit.py",
    "services/bff/tests/unit/test_members_paging.py",
    "-k", "joint or group_domain or verified_count or admission_uses_same or test_members_paging or test_members_audit",
]))
PY
```

对照 .github/workflows/ci.yml 的 coverage 作业及第 140 行起的 Syft、许可、Grype 和 Trivy 步骤，保留合并基线的 Python、Web、UI、Bash 报告。本区覆盖率只统计当前基线差异。CI 及离线交付验收需要单独提供产物，禁止根据本机静态检查推定通过。

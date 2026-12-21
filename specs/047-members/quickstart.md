# 047 验证指南

工作目录为仓库根。当前仅授权本地静态检查、内存测试与断网浏览器对照。评审时对照[接口边界](contracts/integration.md)、[字段与状态](data-model.md)及[验收口径](spec.md)。原型数字仅为示意。

## 当前可执行的离线检查

使用本地已有 Python、PyYAML 和 jsonschema，仅读取工作树。下方历史脚本检查分区快照中的七个操作、参数、引用、Schema、正反例与 006 类型范围。新增组织 GET、管理员查询和字段以 contracts/openapi/bff.yaml 为准，运行 python -m pytest -q services/bff/tests/contract/test_members_read_extensions.py 检查正式增量。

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

仅在正式契约合入及隔离测试窗口开放后执行。需 Python 3.12、uv、Node ≥22、pnpm 11.20.0、容器测试依赖，以及项目已授权的测试身份和真实 OM、索引、身份服务。先确认 045 公共审计、目录及混合策略、注册与可见性注入，以及 046 判重和写后失效协议。缺少必要能力时关闭受影响功能并阻断验收。下面生成与校验步骤由主协调在本区契约失败测试先提交后按 045 → 047 → 046 → 048 → 049 集成，合并后重生成。以下命令假定测试名称含 members，比较基线为本地 main。测试未收集、跳过、依赖缺失均须单独记录。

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

1. **V1 · SC-001**　桌面和窄屏从菜单与直达各验证用户及团队查看权的四种组合。双允许显示团队、用户和管理员卡，单允许只见获准分类，双拒隐藏且直达被拒。再撤销 personal、置权限未知、切身份和重放旧目标。仅团队权对照有成员组和空组，节点、摘要、提示、分页和直达均无人数及个人引用。Esc 逐层恢复来源和焦点，切身份不恢复旧页。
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
| D1 | personal 通过，用户和团队按允许/拒绝两两组合 | 双允许显示三张分类卡，单允许只见对应分类，双拒绝隐藏。用户未知或撤权清引用，保留获准团队 |
| D2 | 044 用户甲、其他来源同名乙、删除用户及 Bot，空中间页仍有 after | 可见集合为甲乙两个 ID，搜索大小写与首尾空白不改变集合 |
| D3 | 父 A、B 同指组 G，G 与组 H 共享甲 | 两条路径独立，同父去重，汇总甲一次，撤 A 仅 B，撤 B 不提升 G |
| D4 | P、Q 同显示名异固定名分处两页，P 直接且经 G 继承 | 两处 P 均标固定名，046 移除直接关系并重取后仅保留 G 来源。移除重名后显示简名 |

## 本分支离线复跑

在仓库根目录使用已安装的本地依赖。只跑 047 的内存 ASGI、单元和 jsdom 用例，禁止将以下结果当作真实 OM、浏览器端到端或跨分支放行证据。

```bash
flock /tmp/onto-phase2-b1-heavy.lock python -m pytest -q services/bff/tests/contract/test_members*.py services/bff/tests/unit/test_members*.py services/bff/tests/unit/test_settings_{audit,domain_scope,outbound}.py --cov=contexture_bff.app.{member_access,member_assets,member_models,member_paging,member_tree,members} --cov=contexture_bff.api.members --cov=contexture_bff.adapters.om_members --cov-report=term-missing --cov-report=json:.venv/047-coverage.json
flock /tmp/onto-phase2-b1-heavy.lock corepack pnpm --filter @contexture/web exec vitest run src/features/members DirectMembers.test.tsx CandidateReadiness.test.tsx src/shell/settings/__tests__/batch.test.tsx --maxWorkers=1 --coverage '--coverage.include=src/features/members/**/*.{ts,tsx}' '--coverage.exclude=**/*.test.*' --coverage.reportsDirectory=coverage/members --coverage.reporter=text --coverage.reporter=lcov
cp apps/web/coverage/members/lcov.info apps/web/coverage/047-lcov.info
python -m tools.coverage_gate --base 9f492f5 --python .venv/047-coverage.json --lcov apps/web/coverage/047-lcov.info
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
python -m pytest -q --no-cov services/bff/tests/contract/test_members_joint.py
python -m pytest --no-cov -m cluster --collect-only services/bff/tests/integration/test_members*.py
pnpm exec playwright test -c tests/e2e/playwright.config.ts --list --project=chromium members.spec.ts
```

第三条为联合门禁。第五轮起随 pytest 默认收集。合入 045 前 c4f4f2a 的预期观察为 5 失败、3 通过。不得据此放行。使用 045 的 2ca07bd 增量离线复验 8 项通过，在 f502391 直接复跑 8 项全部通过，含此前失败的 5 项。test_joint_runtime 同时核对公共审计 row_count，已确认空集为 0、单条为 1，失败及拒绝时省略。另联跑 test_joint_runtime 与 test_group_domain_not_pure_tag。既有测试和 CI 范围不变。

### 原型与操作核对

在联合稿和分项原型对照 members、teamDirectory、memberInfo、showTeam、memberChoices。用 Playwright 文件中的 390、1280 四种权限组合检查入口、标题、导航、仅获准的分类、搜索、Esc 返回及无写入口。仅团队身份不应有人员链接、可访问名称、人数或名单请求。新增的团队树检查要求 EMPTY_PATH（空组）及 PATH_A 各层有唯一可访问名称且在首屏页，SUBJECT 在组成员首页，SUBJECT_ID 为独立核验的同一账号 UUID。HIDDEN_SUBJECT、HIDDEN_ID 是同组不可见测试账号及其 UUID。PATH_B 与 PATH_A 的终点相同。查看网络响应与页面层次，焦点应回到同一成员。内存组件测试只能确认文案、状态、禁用及焦点，窄屏实际布局仍待浏览器复验。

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
    "services/bff/tests/contract/test_members_joint.py",
    "services/bff/tests/contract/test_members_api.py",
    "services/bff/tests/unit/test_members_asset_scope.py",
    "services/bff/tests/unit/test_members_audit.py",
    "services/bff/tests/unit/test_members_paging.py",
    "-k", "joint or group_domain or verified_count or admission_uses_same or test_members_paging or test_members_audit",
]))
PY
```

对照 .github/workflows/ci.yml 的 coverage 作业及第 140 行起的 Syft、许可、Grype 和 Trivy 步骤，保留合并基线的 Python、Web、UI、Bash 报告。本区覆盖率只统计当前基线差异。CI 及离线交付验收需要单独提供产物，禁止根据本机静态检查推定通过。

## 第五轮复验（基线 9f492f5）

本节覆盖旧轮次的临时装配说明。直接使用本树的正式公共模块，无需替换 Python 导入。重测共用 /tmp/onto-phase2-b1-heavy.lock，分组串行。使用锁文件对应的离线依赖。只允许在本树安装。先执行“本分支离线复跑”，再核对下列选择器。下面命令不连接真实环境。

```bash
python -m pytest -q --no-cov services/bff/tests/contract/{test_members_api,test_members_joint}.py
python -m pytest -q --no-cov services/bff/tests/unit/test_members_window.py
python -m pytest --no-cov -m cluster --collect-only services/bff/tests/integration/test_members*.py
env -i PATH="$PATH" HOME="$PWD/.venv" node_modules/.bin/playwright test -c tests/e2e/playwright.config.ts --list --project=chromium members.spec.ts
node_modules/.bin/tsc --noEmit --target es2022 --module esnext --moduleResolution bundler --strict --skipLibCheck --types node tests/e2e/members.spec.ts
flock /tmp/onto-phase2-b1-heavy.lock corepack pnpm --filter @contexture/web build
node --experimental-strip-types tests/e2e/members.offline.mjs
```

- T001、T011。test_formal_audit_across_routes 逐个核对七个操作、成功 no-store、本人会话、撤权后不读、拒绝脱敏、资源范围和确认行数。test_joint_runtime、test_safe_read_metrics、test_route_deadline_and_revocation、test_members_joint.py 关联公共策略和 OTel。联看 unit/test_settings_{domain_scope,audit,outbound,composition}.py。同步 TestClient 需要本地进程通信。若卡在 AnyIO portal，不能当作成功。
- T060。最后一条脚本仅加载两份本地 HTML 及构建目录，用内存夹具回应全部请求，浏览器上下文断网。需要本地 Playwright Chromium 与动态库。本机通过 LD_LIBRARY_PATH=/tmp/ctx-preview/usr/lib/x86_64-linux-gnu 提供已有库。分别在 390、1280 对照联合稿和分项的 members、teamDirectory 标题、姓名搜索、团队信息。构建版四组权限核对标题、标签、禁止请求、无横向溢出、Enter、详情“团队继承”、Esc 返回和焦点。真实浏览器会话、实际数据和产品手验仍属后续门禁。
- 046。MemberDirectory.test.tsx 的 refreshes active lists、TeamDirectory.test.tsx 的 refreshes only、MemberIntegration.test.tsx 的 verified diff 覆盖相同 epoch 的实际刷新函数、未确认不刷新、旧页迟到及取消。DirectMembers.test.tsx、CandidateReadiness.test.tsx 和 src/shell/settings/__tests__/batch.test.tsx 联看受控选择、表单资格、宿主返回。合入 046 参数透传后再验整条链。

### 预约联验任务与用例映射

以下只描述未来经批准的运行窗口。真实脚本已编写，尚未执行。禁止预录响应、模拟成功、绕开受信预算或混合读取开关。对应 Python 文件均在 services/bff/tests/integration，浏览器脚本均在 tests/e2e/members.spec.ts。独立核验人使用获批观察手段，脚本不访问上游。需要现场证据而不能取得时停在未验收。

| 编写任务 | 入口及离线收集数 | 真实输入、判定与执行任务 |
| --- | --- | --- |
| T015 | test_members_access.py，7 项 | T063。四组合与未登录、失效会话。REVOKE 同会话先允许，再由授权人员撤销用户查看权。核对 045 入口、请求 403、本人委托及同 trace 新增审计的操作、资源、依据、行数与拒绝。 |
| T016 | 设置入口与成员独立资格、直达无来源与键盘关闭、重登、独立管理资格，19 项 | T065。390 和 1280 各四种权限，从菜单与直达复验，Esc 关闭。切换到无权主体后不读旧名单。SHELL_ADMIN 仅织境管理员且无用户团队权，OM_ADMIN 仅 OM 管理员，均有 personal。 |
| T025 | test_members_users.py，2 项 | T063。同一主体两种领域，比较入口和两种分页大小的完整集合，观察原始 OM 翻页及目录与权限请求无 domain。核对非同步用户、排除对象、字段拒绝、直接与继承关系及来源。独立复核读前读后完整用户数。 |
| T026 | 046 直接成员与两条 047 入口，1 项 | T065。CHANGE_ADMIN 为独立 OM 管理员。用 OVERLAP 的 UUID 在 Persona 首屏打开直接成员，对照用户及组入口。按窗口一提示由另一获准操作者经已放行的 046 仅移除直接分配，查管理详情反证名单移除，仍可读团队继承。窗口二撤销用户查看及 OM 管理权，保留团队查看，复读拒绝。脚本没有写请求。 |
| T038 | test_members_teams.py，4 项 | T064。验证多父关系、明确路径与无路径定位、隐藏一条或全部父路径、禁止提升、部门跨组交集和去重。观察带后续游标的空可见中间页后仍有授权子组。 |
| T039 | 团队树的完整路径、不提升、部门名单、授权树异常，8 项 | T065。比较有成员组和空组的受限响应、提示、链接与可访问名称。两条路径同时展开后收起一侧，另一侧仍选中。故障隔离夹具须保证根团队首批存在回边或重复游标，返回 502、提示重试、不伪空。 |
| T051 | test_members_assets.py，7 项 | T064。两个身份对账，另取大组超过 10000 条的独立 UUID 清单，核对排序、边界及末页摘要，非本组直达 404。分片失败、缺失、搜索结果 timed_out 与成功零命中分开验证。 |
| T052 | 两条完整路径、只读组资产摘要，4 项 | T065。两路径全页对照、仅团队身份摘要不含用户，管理员无写入口。普通人与 OM 管理员同会话核对 048 表类型拥有和关注，比较目录引用、成员、角色、Persona、归属、摘要与关注前后快照。 |

准备与运行限制如下。

1. 保留“预约脚本的独立输入”的规则，所有后缀均加 CTX_E2E_047_。仅经受控进程临时提供会话，不在命令、终端输出或报告中包含凭据。Python 角色用 SESSION_ 加角色名，浏览器角色传专用 t047- 账号。浏览器 CTX_E2E_BASE_URL 与 ORIGIN 须为同一核定 HTTPS 源。CLIENT_SECONDS 为现场运行器获批的客户端等待秒数，不参与 BFF 聚合。AUDIT 指现场受保护、仅输出公共审计事件的一行一条 JSON 追加流文件，AUDIT_SECONDS 为采集等待时限。必须透传标准 traceparent，脚本先定位末尾再发请求。窗口内不能轮换文件，禁止预填结论。
2. T063、T064 使用独立终端、单进程、pytest -s -m cluster --no-cov，逐文件及必要时逐用例执行。make e2e 不含这四个 Python 文件。现场核验人按实际请求输入非凭据主体标识、请求数、原始页数、空中间页数及用户数，另留脱敏关联证据。冻结其他写入，统计前后 OM 完整用户数及 UUID 差集。FIELD_LIMITED 可见目标和团队但 roles 读取被明确拒绝。DIRECTORY 至少三人且原始目录多页，EXCLUDED_USERS 含删除、Bot、不可见对象，NON_SYNC_USERS 为非 044 来源，SUBJECT_TEAMS 与 SOURCES_ 后接继承 Persona UUID（连字符换下划线）的列表分别核对团队与来源。HIDDEN_ID 是对象级拒绝的已建档用户。
3. PATH_A 与 PATH_B 从两个不同顶层经同一部门到同一组。各层名称在当前分支唯一且位于首屏。GROUP_LABEL 为该组可访问名，SUBJECT 在成员首页且跨组。ONE_PARENT 仅 A 可见，NO_PARENT 两条皆不可见但仍有该组对象权限。DEPARTMENT_PATH 的直属可见组按原始顺序给出 VISIBLE_CHILDREN，DEPARTMENT_USERS 为跨组唯一用户集合。TEAM_CYCLE、STALLED_CURSOR 有用户及团队查看权。故障由隔离窗口提供，脚本只读。如无法安全提供，记录阻塞。
4. LARGE_PATH 对应独立大组，LARGE_ASSETS_FILE 为核验人提供的完整可见清单，每行一个 UUID，避免长环境变量截断。OUTSIDE_ASSETS 为已确认不属于该组的 UUID。PARTIAL_SHARDS、MISSING_SHARDS、SEARCH_TIMEOUT 仅用于对应故障隔离窗口，核实实际故障来源。查询整体 504 不能当作局部 timed_out。EMPTY_PATH 需同时满足空成员与真实空资产。另按 V5 改变浏览域分别核实 D、D.sub、D2、无域页面与非页面、标签及列。
5. T065 先按用例单独排演，再按仓库要求串行联验。确保 046 写入门禁另获放行并有夹具恢复安排，CHANGE_MS 必须覆盖两阶段观察及恢复前的只读检查。无法执行真实变化时不得通过。BOTH 和 OM_ADMIN 需属于指定组，分别准备 BOTH_GROUP_TABLES、BOTH_OTHER_TABLES、OM_ADMIN_GROUP_TABLES、OM_ADMIN_OTHER_TABLES，前者为该组可见表，后者为组外独立归属差集。048 在同一身份和领域通过只读 POST /bff/v1/my-data/search 逐页读取，遇不完整、超出窗口或未核实即阻断。对账夹具须在可完整核对的窗口内，跨万排序另由 T051 执行。所有现场变更均由授权人员按窗口还原，独立保留完整前后快照。

## 第六轮离线复核与现场计量

本轮只验证内存组合。无部署变更，禁止从测试参数选择生产值。配置入口与错误边界见 [第六轮契约](contracts/integration.md#b1-r6-受信时限与混合检索)。

1. 联合树合入 045 配置后，在无真实凭据的测试进程使用 load_settings(BffSettings)。仅设置夹具租户与组织，CTX_SECRETS_DIR 指向不存在的测试目录。先删除 CTX_MEMBER_AGGREGATE_TIMEOUT_SECONDS，再依次传空串、0、负数、NaN、inf、true、带单位值、60、超过 60 的值。首例为 None，后九例须报字段 ValidationError，不得依赖路由返回。有限区间内的测试值应原样传给运行时。用 045 test_settings_batch.py 的 invalid_member_budget、member_budget_lifespan、member_budget_earlier_ingress_wins 复核启动链。
2. 本轮仅读取 045 3c74430 的 contexture_bff.settings 和 main 两个模块，在独立 Python 进程中按模块名加载，其余使用本树代码。对齐 FakeSessions 与 user_context 的 local 租户，复用 Services.bind_settings_reads(cfg)、create_app、ASGITransport 和 OmClient 的 MockTransport。配置缺省且伪造头时 GET users 返回 503、无 OM 请求。注入合法测试秒数后依次读取本人、本人单体权限、用户权限、团队权限和用户目录，返回 200。租户不匹配先拒绝 403。另跑 12 项配置检查及 29 项 budget、deadline、admission_limit、services_default、joint_runtime 路由回归。未连接外部服务。
3. 本树复验命令如下。全量与实际 CI 由主协调安排。

```bash
flock /tmp/onto-phase2-b1-heavy.lock python -m pytest -q --no-cov services/bff/tests/{contract,unit}/test_members*.py
python -m pytest -q --no-cov -m cluster --collect-only services/bff/tests/integration/test_members*.py
node_modules/.bin/playwright test -c tests/e2e/playwright.config.ts --list --project=chromium '/members\.spec\.ts$'
(cd apps/web && node_modules/.bin/vitest run src/features/members DirectMembers.test.tsx CandidateReadiness.test.tsx src/shell/settings/__tests__/{batch,JointSections}.test.tsx --maxWorkers=1)
```

### T064 现场脚本新增前置

沿用第五轮隔离窗口和命名规则。仅获批后以 pytest -s 串行运行。下列值均由现场核准，禁止填写预录结论。未经授权仅收集。

- test_observed_replay_costs 使用 BOTH、DIRECTORY、PATH_A、PATH_B，新增 CTX_E2E_047_DEEP_PATH 为比 A 更深的完整可见路径，CTX_E2E_047_SAMPLES 为批准的正整数重复数。保持目录稳定，确保独立清单有多页。按本次 traceparent 关联 members.read、BFF 入口耗时与同一进程峰值。输入来源、有效预算秒、BFF 耗秒、调用数、峰值字节。保留同一时基的入口时间加有效预算所得截止点、上游实数与脱敏样本，分别汇总首末页、无匹配、双路径和深层定位的客户端秒数最近秩 p50/p95、最大调用数、峰值和最小 BFF 余量。采集不到任一原始证据则阻断。
- test_observed_stop 使用 CTX_E2E_047_SESSION_SLOW 对应的隔离慢读夹具。CTX_E2E_047_DISCONNECT_SECONDS 为已批准的客户端断读间隔，须晚于上游首次调用且早于有效时限。正常 CLIENT_SECONDS 应足够观察 BFF 的 504。分别核对客户端断读及聚合超时的同 trace 入口、停止点与后续上游记录，停止前须有调用，停止后新增为零。核对 504 来源及差距。此故障演练独立于正常规模测量，后者任何超时均阻断。
- PARTIAL_SHARDS 需明确 failed 分片，列表及摘要均为 502 upstream.unavailable。MISSING_SHARDS 列表 unverified、摘要同一 502。SEARCH_TIMEOUT 需证实搜索返回 timed_out，列表及摘要均为 504 members.timeout。禁止用入口超时替代。手动核对同一 trace 的底座证据，保留脱敏结果。

## 第七轮分窗执行单（9155e31）

先由主协调确认窗口、同一部署版本的 Web 与 BFF、核准入口和恢复责任人。开关、账号及独立清单沿用第五轮准备规则，计量沿用第六轮。每个窗口单独注入所需值。不要在共享 shell 导出、回显会话或启用调试追踪。以下命令从仓库根目录运行，Python 采用已激活的锁定依赖环境。

**未预约**。仅运行下列离线检查。Python 默认排除 cluster，显式选择但未启用 CTX_E2E_047=1 时 23 项均应跳过。开关开启后缺少本项输入必须失败。浏览器默认跳过，独立检查使用虚构地址和 --list 验证预约源，既不启动浏览器也不读取现场会话。

```bash
python -m pytest -q --no-cov services/bff/tests/unit/test_members_window.py
python -m pytest -q --no-cov --collect-only -m cluster services/bff/tests/integration/test_members*.py
node --test tests/e2e/members.window.mjs
```

**现场命令**。仅在明确分配的窗口内定义下列两个函数并单独选择对应行。Python 需独立交互终端，浏览器要求 CTX_E2E_BASE_URL 与 CTX_E2E_047_ORIGIN 均为同一规范 HTTPS 源，无末尾斜杠。勿用裸 members.spec.ts 匹配，会带上 persona-members.spec.ts。不要在本区独立窗口运行 make e2e，其后续项目会停 OM，且不会执行这四份 BFF 脚本。联合全量须由主协调另行安排。

```bash
members047_bff() {
  python -m pytest -s -m cluster --no-cov --tb=short "services/bff/tests/integration/test_members_$1.py" -k "$2"
}
members047_web() {
  pnpm exec playwright test -c tests/e2e/playwright.config.ts --project=chromium --workers=1 '/members\.spec\.ts$' -g "$1"
}
```

| 分窗及用途 | 单独执行 | 额外前置 |
| --- | --- | --- |
| T063 会话 | `members047_bff access session_loss` | 无会话和 EXPIRED，预期两目录均 401。无需资产能力。 |
| T063 四权 | `members047_bff access entry_and_request_permissions` | BOTH、USERS、TEAMS、NEITHER 均有个人空间资格。先核准实际入口与聚合时限，缺省 503 不得当成拒绝成功。 |
| T063 目录 | `members047_bff users 'user_set or no_new_profiles'` | BOTH、OTHER_DOMAIN、USERS、FIELD_LIMITED，先冻结写入，按 T025 提供对象、角色和 Persona 快照。 |
| T063 撤权 | `members047_bff access revoked` | REVOKE、同 trace 审计追加流、另一个授权操作者及独立恢复权限。 |
| T064 树 | `members047_bff teams 'multi_parent or complete_paths or union_beyond'` | BOTH、ONE_PARENT、NO_PARENT，完整路径和部门跨组独立清单。 |
| T064 正常计量 | `members047_bff teams observed_replay_costs` | BOTH、深层路径、稳定多页目录、获批采样及实时观测。 |
| T064 停止计量 | `members047_bff teams observed_stop` | SLOW 和专门隔离慢读窗口，不能影响正常计量。 |
| T064 资产 | `members047_bff assets 'not incomplete_index'` | 先过下述 G4 前提，BOTH、TEAMS、空组和过万清单。 |
| T064 索引故障 | `members047_bff assets 'incomplete_index and PARTIAL_SHARDS'` | 分别替换末项为 MISSING_SHARDS、SEARCH_TIMEOUT，三个单独隔离场景。 |
| T065 四权与重登 | `members047_web '设置入口与成员独立资格|直达无来源与键盘关闭|重登后|独立管理资格'` | 四权账号、SUBJECT、SHELL_ADMIN、OM_ADMIN，首次可仅选设置入口与成员独立资格。 |
| T065 团队 | `members047_web '团队树的完整路径|不提升|部门名单'` | T039 正常多父、隐藏与空组夹具。 |
| T065 资产 | `members047_web '两条完整路径、跨页名单|只读组资产摘要'` | G4 与 048 同域查询已放行，T052 前后快照。 |
| T065 关联变更 | `members047_web '046 直接成员'` | T026 两阶段另批，CHANGE_ADMIN、OVERLAP、CHANGE_MS 及 046 写入和恢复均已核准。 |
| T065 树故障 | `members047_web 'TEAM_CYCLE 授权树异常'` | 另窗替换为 STALLED_CURSOR，须有独立故障夹具。 |

**G4 前提**。9155e31 的 main.py 传 mixed_verified=False。仅恢复集群或配置预算都不能打开混合检索。先由获准核验方提供同主体的原始 dataAsset 条件、权限与实际执行证据，核对同组、类型、域和无域页、精确总数、分片、排序及过万续页。交主协调和 045 核准装配后再通过七路由中的两个资产操作复验。禁止通过预约开关绕过。故障若无独立隔离来源，标记阻塞，禁止在共享环境制造故障。

**结束与异常恢复**。每窗先保存独立脱敏基线，核对主体、领域、可见用户、团队边、角色、Persona 直接与继承、组资产及关注。只读窗口结束复查相同快照。预约撤权或变更中途失败也须停止下一窗，由原授权操作者从独立管理会话按变更逆序恢复权限与直接关系，再核对继承未变、入口重新可见、详情和审计一致。故障由隔离夹具负责人撤销并验证正常请求。任何差异保留脱敏证据并阻断后续窗口。最后关闭专用会话，清除临时注入并释放冻结。不得以重建数据、重启服务或追加权限替代恢复。

# 047 验证指南

工作目录为仓库根。当前只可执行离线静态检查。评审时对照[接口边界](contracts/integration.md)、[字段与状态](data-model.md)及[验收口径](spec.md)。原型数字仅为示意。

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

仅在后续实现获准、正式契约合入及隔离测试窗口开放后执行。需 Python 3.12、uv、Node ≥22、pnpm 11.20.0、容器测试依赖，以及项目已授权的测试身份和真实 OM、索引、身份服务。对照 G1 先确认 045 注册和 046 消费契约。以下命令假定测试名称含 members，比较基线为本地 main。测试未收集、跳过、依赖缺失均须单独记录。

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

按 [G1–G6](plan.md) 保存脱敏的预期差异、测试版本、实际覆盖率、性能读数、审计及 trace 关联证据，检查日志无敏感参数。测试结束由夹具所有者清理隔离数据并复核。将差距及负责人验收结论写入后续 acceptance.md，缺证据的项目不得标为通过。

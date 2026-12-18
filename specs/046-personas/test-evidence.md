# 046 本地开发验证记录

基线 2dd8ba8，规格 ed6862a，方案 f3c1faf，联合稿 741ff97，联审 aaa903b。只对照离线原型的结构、交互及状态。requirements.md 已检查 16/16。测试只用合成数据和内存替身，未运行真实依赖。

架构 G1 尚无 ADR-0003 §5 放行记录。G2 创建、资料和关系事务及 G3 跨记录默认均未证明。配置写保持关闭。G4 联合验证、真实权限及负责人验收尚未执行。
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
flock /tmp/onto-phase2-b1-heavy.lock corepack pnpm --filter @contexture/web exec vitest run \
  --maxWorkers=1 src/features/personas src/features/members/MemberDirectory.test.tsx \
  src/shell/settings/batch.test.tsx --coverage --coverage.include='src/features/personas/*.{ts,tsx}' \
  --coverage.reportsDirectory=/tmp/046-r2-coverage
git diff --no-color -U0 fead068 | "$PY" specs/046-personas/check_changed_lines.py \
  /tmp/046-r2-bff.json /tmp/046-r2-coverage/lcov.info
```

### 尚未验收

G1、G2、G3 均未获准。所有新增管理写保持拒绝，内存回调没有证明唯一性、条件落库、审批、回滚、跨记录默认原子性或真实离组效果。047 目前仅支持详情失效，活动候选与名单失效、候选状态上报及服务端复核未完成。045 生产持有刷新未接入。实际授权、两管理员竞争、原型桌面与窄屏、焦点链、时延、真实写入及手验仍待核。未运行全仓回归，未更改既有 006 建议词契约差异。详见 [交接](contracts/integration.md#b1-r2-046-联合基线接入)。

### 本轮最终检查

`835fa67` 将字段归一化独立提取，复用同一 UUID 集合校验和渲染成员。Web 最终 8 文件 45 项通过，含 045 注册和 047 详情。046 Web 行覆盖率 92.20%（272/295）。相对 fead068 的可执行改动行覆盖率为 Web 166/183（90.71%），BFF 14/15（93.33%）。脚本负例对缺失报告、无可计量行均返回非零。TypeScript、046 ESLint、Prettier、Python Ruff 和 git diff --check 通过。未据此认定 T066 全局检查通过。

045 待核对的 042 路径为 `services/bff/src/contexture_bff/adapters/om_shell.py` 的 save_navigation。单体缺 fullyQualifiedName 时仍可回退到 name，当前测试验证有真实 FQN 的读回。未在 046 改动共享路径。

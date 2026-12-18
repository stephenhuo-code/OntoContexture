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

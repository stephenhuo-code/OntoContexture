# 046 本地开发验证记录

基线 2dd8ba8，规格 ed6862a，方案 f3c1faf，联合稿 741ff97，联审 aaa903b。只对照离线原型的结构、交互及状态。requirements.md 已检查 16/16。测试只用合成数据和内存替身，未运行真实依赖。

架构 G1 尚无 ADR-0003 §5 放行记录。G2 创建、资料和关系事务及 G3 跨记录默认均未证明。配置写保持关闭。G4 联合验证、真实权限及负责人验收尚未执行。
基础契约红测：test_personas_contract.py 共 8 项因缺少七项操作和 PersonaBaseline 失败。

199bdfe → a9b74ab：七操作和模型 8/8 通过。仅在本区增量生成并 check，跨分支最终重生成待主协调。内存夹具复现旧 offset 在 101 条时返回 200 行、仅 100 个唯一 UUID。新路由、授权、审计及目录测试共 25 项红测（缺模块或路由）。前端客户端测试缺少 api.ts，收集失败。045 公共审计尚未联验，测试仅替代输出端。

88edc87 → c3cc518：BFF 定向 33 项、前端读取 4 项通过。c2029d6 → 0e70927：前端分区测试因 index 缺失收集失败，再运行管理分区与读取共 9 项通过。改用字段别名并复测 046 及 042 shell 契约和名单共 75 项通过。Web tsc、分区 ESLint 通过。定向 Pyright 按本树源码及现有 Python 依赖路径执行，0 错误、20 警告。无真实服务调用。

旧 offset 缺陷用 persona_fixtures.py 子类复现，未改变共用 om_fake.py 的旧行为。046 已导出 list_navigation_personas(om, ctx)、collisions(rows)、PersonasAdapter 与 personaLabel。旧 042 实际接入、真实权限、045 审计和 047 成员详情待联验。缺少公共审计时管理请求拒绝 503，管理写均未开放。暂未声称通过整套验收。

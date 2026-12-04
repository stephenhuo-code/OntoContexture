# Omnigent 补丁登记

发布分支 `ctx/v0.24.0` 相对上游 `v0.24.0` 的每个提交都必须在此登记（宪法 VI、ADR-0002）。CI 核对两者一一对应。
按 ADR-0002 / ADR-0003 的 2026-11-01 方案 B，前后端定制都优先配置与官方扩展；补丁主要增加扩展接口，
功能实现独立放在 `extensions/omnigent-plugins/` 等扩展包。织境业务页面留在 `apps/web/`，不复制上游 UI。

| # | 提交 | 目的 | 上游 issue / PR | 状态 | 能否随上游升级 | 删除条件 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 5c9ede5531 | 测试：MCP 请求头提供器扩展点（`tests/tools/test_mcp.py`，测试先行） | 暂不提（负责人 2026-12-03 决定，见 007 acceptance L10） | 已实施，已推送 `ctx/v0.24.0` | 能：与补丁 2 一起删除 | 上游提供等价扩展点后删除 |
| 2 | ac4075c7ea | 007：`omnigent/tools/mcp.py` 增加入口点组 `omnigent.mcp_header_providers`，HTTP MCP 连接合并提供器返回的请求头（配置中的头优先）；功能实现在 `extensions/omnigent-plugins`（委托令牌）。只加扩展缝隙，21 行 | 暂不提（同上） | 已实施 | 能：上游接受等价扩展点后改用官方实现 | 上游发布等价扩展点（或 runner 提供公开的服务端令牌接口与请求头钩子）后删除，并回归 E4 |

待评估的扩展需求（不是已决定或已实施的补丁）：

- 007：签名身份桥接（官方扩展点 `AuthProvider`，无补丁）、同会话集成与未交付执行能力限制（ASGI 包装，无补丁）。
  另：`contexture_omnigent.mcp_headers` 使用 runner 私有的 `_make_auth_token_factory` 取服务端令牌，不是补丁，但升级时须回归（E4）。
- 012：rollout 持久化与恢复、按会话的标准令牌交换及续期、OTel 输出与关闭对外遥测、安全执行沙箱。

实际补丁逐项登记上表。

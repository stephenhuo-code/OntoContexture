# contexture-omnigent

织境对 Omnigent v0.18.0 的扩展包（007 Agent 工作台与页面助手）。

| 模块 | 用途 | 扩展点 |
| --- | --- | --- |
| `auth.py` | 只信任 Keycloak 签名令牌识别用户 | `create_app(auth_provider=…)` |
| `guard.py` | 未开放能力（终端、定时任务、分享等）由服务端拒绝 | ASGI 中间件 |
| `mcp_headers.py` | 按会话注入短期委托令牌 | `omnigent.mcp_header_providers` entry point（最小补丁提供） |
| `launcher.py` | 装配上述扩展的自有启动模块 | 替代官方 `deploy/docker/entrypoint.py` |

运行时由 Omnigent 镜像提供 `omnigent` 本体；镜像构建见 `third_party/omnigent/build/`。
各模块在 007 的 T024–T040 中按测试先行实现。

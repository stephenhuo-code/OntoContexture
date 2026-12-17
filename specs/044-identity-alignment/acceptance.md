# 044 身份与组织对齐：验收文档（草稿，T040 完成前持续补充）

## 开发方验证

### 改动前基线（T001，2026-12-17，起点提交 `8414097`）

| 检查 | 结果 |
| --- | --- |
| `services/bff` 单元 + 契约测试 | 369 passed |
| `uv run ruff check .`、`ruff format --check .` | 通过 |
| `uv run pyright` | 0 errors（579 warnings，均为既有） |
| `corepack pnpm lint`（eslint + prettier） | 通过 |

说明：开发机 PATH 中没有 `pnpm`，`make lint` 的最后一步需用 `corepack pnpm lint` 替代执行；结论相同。

# 实验清单（007 T003）

E1–E8 在 DOKS 上使用的 Kubernetes 清单与脚本。只用于实验，不进入生产部署；实验结束执行 T017 删除对应资源。

- 命名空间：`agent-spike`（Omnigent server 与实验用 PostgreSQL）、`agent-spike-sandboxes`（托管沙箱 runner）。
- 清单中不写任何凭证；Secret 由脚本从 `.env.cloud` 或集群已有 Secret 生成，不落盘。

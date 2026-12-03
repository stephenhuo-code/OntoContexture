# Omnigent 镜像构建

版本与发布分支见 `../UPSTREAM.yaml`（`ctx/v0.24.0`，镜像版本 `image_version`）。
克隆织境仓库后拉取子仓库：`git submodule update --init --depth 1 third_party/omnigent/src`

| 脚本 | 产物 | 运行环境 |
| --- | --- | --- |
| `build-images.sh [server\|host\|all]` | `<云端仓库>/omnigent-server:<image_version>`（含 `kubernetes` 沙箱提供方）与 `omnigent-host:<image_version>`（托管沙箱的 runner） | 开发机，经集群内 BuildKit 构建并推送（需要 `.env.cloud`、集群已启动） |
| `build-embed.sh` | `apps/web/vendor/omnigent-embed/`（OmnigentApp 官方嵌入包，不入库） | web 镜像构建或工具箱（需要 node 22、pnpm） |

镜像构建方式（007 T002，`Dockerfile.ctx`）：

- 基础镜像是同一上游版本的官方镜像（`ghcr.io/omnigent-ai/omnigent-server-kubernetes`、`omnigent-host`），按摘要锁定；
  不重新构建 harness CLI 与 SPA。
- 用子仓库当前检出（须为发布分支 `ctx/v0.24.0`）的 `omnigent` 包源码覆盖镜像中已安装的包（server 为 `/build` 可编辑安装，host 为 site-packages），因此 `PATCHES.md` 登记的补丁随之生效；
  没有补丁时与上游一致。
- 叠加 `extensions/omnigent-plugins` 与 `packages/py-core`，以镜像内现有依赖为约束安装，不升级官方锁定的依赖。

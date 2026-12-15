# OpenMetadata 镜像构建

从 `../src`（子仓库，分支 `ctx/2.1.1`）构建镜像，版本号见 `../UPSTREAM.yaml` 的 `image_version`。

```bash
git submodule update --init --depth 1 third_party/openmetadata/src
third_party/openmetadata/build/build.sh server      # openmetadata-server（Maven 构建，含界面）
third_party/openmetadata/build/build.sh ingestion   # openmetadata-ingestion（上游 Dockerfile）
```

服务端首次构建约需 30–60 分钟（下载 Maven 与 npm 依赖），之后有缓存。

Fuseki 不在此构建：OM 2.1 起上游改为发布镜像 `openmetadata/fuseki`（在 open-metadata/jena 构建），织境按 digest 锁定使用（`deploy/components/fuseki/component.yaml`，031 research R5）。

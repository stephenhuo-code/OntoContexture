#!/usr/bin/env bash
# 构建 openmetadata-server 与 openmetadata-ingestion 镜像（版本取自 UPSTREAM.yaml 的 image_version）。
# 用法：third_party/openmetadata/build/build.sh [server|ingestion|airflow|all]
# Fuseki 不再在此构建：OM 2.1 起使用上游发布镜像 openmetadata/fuseki（deploy/components/fuseki，031 research R5）
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=$(awk '/^image_version:/{print $2}' UPSTREAM.yaml)
REGISTRY=${CTX_REGISTRY:-contexture}
TARGET=${1:-all}

[ -f src/pom.xml ] || { echo "子仓库未检出：git submodule update --init --depth 1 third_party/openmetadata/src"; exit 1; }

if [[ $TARGET == server || $TARGET == all ]]; then
  COMMIT=$(git -C src rev-parse HEAD)
  docker build -f build/Dockerfile.server --build-arg SOURCE_COMMIT="$COMMIT" \
    -t "$REGISTRY/openmetadata-server:$VERSION" .
fi
if [[ $TARGET == ingestion || $TARGET == all ]]; then
  # 采集镜像直接使用上游 Dockerfile（构建上下文为子仓库根目录）
  docker build -f src/ingestion/operators/docker/Dockerfile -t "$REGISTRY/openmetadata-ingestion:$VERSION" src
fi
if [[ $TARGET == airflow || $TARGET == all ]]; then
  # 织境 Airflow 采集镜像（005，research R2）：Airflow 3.3.2 + managed-apis + 五类连接器，从子仓库源码安装
  docker build -f build/Dockerfile.airflow -t "$REGISTRY/openmetadata-ingestion-airflow:$VERSION" src
fi

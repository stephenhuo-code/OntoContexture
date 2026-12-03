#!/usr/bin/env bash
# 构建实验层镜像（E4）：<仓库>/omnigent-host:v0.18.0-ctx.0-spike007-mcp
set -euo pipefail
SPIKE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$SPIKE/../../../.." && pwd)
source "$ROOT/third_party/omnigent/build/build-images.sh"
ctx_load_config; ctx_require_pool_open
dir=$(mktemp -d); cp -r "$SPIKE/proto/ctx_spike_mcp" "$dir/"; cp "$SPIKE/Dockerfile.spike" "$dir/Dockerfile"
omnigent_build spike "$dir" "$CTX_CLOUD_REGISTRY/omnigent-host:v0.18.0-ctx.0-spike007-mcp${1:+-$1}" \
  "$CTX_CLOUD_REGISTRY/omnigent-host:v0.18.0-ctx.0-spike007"
ctx_buildkit_down; rm -rf "$dir"

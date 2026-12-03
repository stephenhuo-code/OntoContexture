#!/usr/bin/env bash
# Omnigent 官方嵌入产物（007 T002 / T061）：从锁定源码构建 OmnigentApp 嵌入包，输出到 apps/web/vendor/omnigent-embed/（不入库）。
# 在 web 镜像构建或工具箱中运行（需要 node 22 与 pnpm）；本机没有 pnpm 时直接失败并说明原因。
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
SRC=$HERE/../src
OUT=$ROOT/apps/web/vendor/omnigent-embed
command -v pnpm >/dev/null || { echo "错误：需要 pnpm（在 web 镜像构建或工具箱中运行）" >&2; exit 2; }
[[ -f $SRC/web/vite.embed.config.ts ]] || { echo "错误：子仓库未拉取或缺少 web/vite.embed.config.ts" >&2; exit 2; }
pnpm --dir "$SRC" install --frozen-lockfile --filter web
pnpm --dir "$SRC/web" build:embed
dist=dist-embed   # web/vite.embed.config.ts 的 outDir（v0.24.0 核对）
rm -rf "$OUT"; mkdir -p "$OUT"
cp -r "$SRC/web/$dist/." "$OUT/"
echo "嵌入产物：$OUT"

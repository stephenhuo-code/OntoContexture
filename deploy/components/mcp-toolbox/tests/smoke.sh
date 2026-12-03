#!/usr/bin/env bash
# 冒烟测试：Toolbox 就绪，MCP 端点列出平台默认工具 doris_ctx_sql（宪法 VIII：测试环境工具不在平台默认配置中）
set -euo pipefail
source "$(dirname "$0")/../../smoke-lib.sh"
NS=contexture
kubectl -n $NS rollout status deployment/mcp-toolbox --timeout=180s
curl_in -X POST http://mcp-toolbox:5000/mcp -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' | grep -q '"doris_ctx_sql"' && echo "toolbox OK"

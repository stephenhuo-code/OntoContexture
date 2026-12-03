#!/usr/bin/env bash
# 模拟源系统（003）的命名空间与凭证：已存在的不覆盖。由 tools/up.sh 与 make mock-data 调用。
set -euo pipefail
CTX=${KUBE_CONTEXT:-kind-contexture}
NS=mock-sources
k() { kubectl --context "$CTX" "$@"; }
rand() { openssl rand -hex 12; }
k get namespace "$NS" >/dev/null 2>&1 || k create namespace "$NS" >/dev/null
ensure() {  # ensure <名称> <kubectl create secret generic 的其余参数...>
  local name=$1; shift
  k -n "$NS" get secret "$name" >/dev/null 2>&1 || k -n "$NS" create secret generic "$name" "$@" >/dev/null
}
ensure mock-mes --from-literal=root-password="$(rand)"
ensure mock-qms-superuser --type=kubernetes.io/basic-auth --from-literal=username=postgres \
  --from-literal=password="$(rand)"
ensure mock-dw-reader --from-literal=password="$(rand)"
# 005：只读元数据账号与 viewlab 视图测试库的账号（mockfactory provision-005）
ensure mock-readonly --from-literal=mes-meta-ro="$(rand)" --from-literal=qms-meta-ro="$(rand)" \
  --from-literal=viewlab-ro="$(rand)" --from-literal=viewlab-noview="$(rand)"
# 007：Agent 只读查询账号（mockfactory provision-007 建号）
ensure mock-agent-readonly --from-literal=mes-agent-ro="$(rand)" --from-literal=qms-agent-ro="$(rand)"
# 007：测试环境数据源的凭证复制到平台命名空间，供 MCP Toolbox 叠加配置使用（宪法 VIII：只在测试环境存在）
PLATFORM_NS=${CTX_PLATFORM_NAMESPACE:-contexture}
val() { k -n "$NS" get secret "$1" -o jsonpath="{.data.$2}" | base64 -d; }
k -n "$PLATFORM_NS" create secret generic agent-testenv-db \
  --from-literal=DW_PASSWORD="$(val mock-dw-reader password)" \
  --from-literal=MES_PASSWORD="$(val mock-agent-readonly mes-agent-ro)" \
  --from-literal=QMS_PASSWORD="$(val mock-agent-readonly qms-agent-ro)" \
  --dry-run=client -o yaml | k apply -f - >/dev/null

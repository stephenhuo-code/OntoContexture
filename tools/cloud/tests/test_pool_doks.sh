#!/usr/bin/env bash
# T091（030 修订 R1）：DOKS 节点池驱动（FR-039～FR-041、research R20）。doctl 只出现在 tools/cloud/pool/doks.sh。
source "$REPO_ROOT/tools/cloud/common.sh"
source "$REPO_ROOT/tools/cloud/pool/doks.sh"
stub_log_init
CTX_CLOUD_POOL_CLUSTER=my-cluster CTX_CLOUD_NODE_POOL=elastic-pool CTX_CLOUD_POOL_MAX=6
POOL_JSON='[{"name":"elastic-pool","auto_scale":true,"min_nodes":0,"max_nodes":6}]'
doctl() {
  stub_record "doctl $*"
  case "$*" in *"node-pool get"*) printf '%s' "$POOL_JSON" ;; esac
  return "${DOCTL_STATUS:-0}"
}
ctx_kubectl() {
  case "$*" in
    *"get node n1 "*) echo 7f3c-node-uuid ;;
    *"get node n2 "*) echo "" ;;
  esac
}

test_open_sets_autoscale_range_zero_to_max_on_elastic_pool_only() {
  ctx_pool_open
  assert_eq "doctl kubernetes cluster node-pool update my-cluster elastic-pool --auto-scale --min-nodes 0 --max-nodes 6" "$(stub_calls)"
}

test_close_sets_autoscale_max_to_zero() {
  ctx_pool_close
  assert_eq "doctl kubernetes cluster node-pool update my-cluster elastic-pool --auto-scale --min-nodes 0 --max-nodes 0" "$(stub_calls)"
}

test_open_and_close_propagate_doctl_failure() {
  DOCTL_STATUS=1
  ctx_pool_open && fail "doctl 失败应返回非 0"
  ctx_pool_close && fail "doctl 失败应返回非 0"
  return 0
}

test_max_reads_pool_and_treats_omitted_field_as_zero() {
  assert_eq 6 "$(ctx_pool_max)"
  assert_contains "$(stub_calls)" "doctl kubernetes cluster node-pool get my-cluster elastic-pool -o json"
  # 本机 doctl v2.1.0 实测：值为 0 时 JSON 省略 max_nodes
  POOL_JSON='[{"name":"elastic-pool","auto_scale":true}]'
  assert_eq 0 "$(ctx_pool_max)"
}

test_max_fails_when_doctl_fails() {
  DOCTL_STATUS=1
  ctx_pool_max >/dev/null && fail "读取失败不应当作上限 0"
  return 0
}

test_delete_node_uses_doks_node_id_label_and_drains() {
  ctx_pool_delete_node n1
  assert_eq "doctl kubernetes cluster node-pool delete-node my-cluster elastic-pool 7f3c-node-uuid --force" "$(stub_calls)"
  assert_not_contains "$(stub_calls)" "skip-drain"
}

test_delete_node_without_id_label_fails_without_calling_doctl() {
  ctx_pool_delete_node n2 && fail "缺少 node-id 标签时应失败"
  assert_eq "" "$(stub_calls)"
}

test_doctl_only_appears_in_pool_driver() {
  local hits
  hits=$(grep -rlw doctl "$REPO_ROOT/tools/cloud" --include='*.sh' | grep -v -e '/tests/' -e '/pool/doks.sh$' -e '/install-tools.sh$' || true)
  assert_eq "" "$hits" "doctl 只能出现在 pool/doks.sh（宪法：云厂商专用参数集中）"
}

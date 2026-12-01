#!/usr/bin/env bash
# T091（030 修订 R1）：DOKS 节点池驱动（FR-039～FR-041、research R20）。doctl 只出现在 tools/cloud/pool/doks.sh。
source "$REPO_ROOT/tools/cloud/common.sh"
source "$REPO_ROOT/tools/cloud/pool/doks.sh"
stub_log_init
CTX_CLOUD_POOL_CLUSTER=my-cluster CTX_CLOUD_NODE_POOL=elastic-pool CTX_CLOUD_POOL_MAX=6
POOL_JSON='[{"name":"elastic-pool","auto_scale":true,"min_nodes":0,"max_nodes":6}]'
REJECT_CLOSE=0   # 前 N 次“上限 0”被拒（实测 422：number of nodes out of min/max range）
doctl() {
  stub_record "doctl $*"
  case "$*" in
    *"node-pool get"*) printf '%s' "$POOL_JSON" ;;
    *"--max-nodes 0"*)
      if ((REJECT_CLOSE > 0)); then
        REJECT_CLOSE=$((REJECT_CLOSE - 1))
        # 被拒期间自动扩缩又加了一个节点
        POOL_JSON='[{"count":1,"max_nodes":2,"nodes":[{"id":"n-new","status":{"state":"running"}}]}]'
        echo "validation error: number of nodes out of min/max range" >&2; return 1
      fi ;;
    *"delete-node"*) POOL_JSON='[{"max_nodes":2,"nodes":[{"id":"n-new","status":{"state":"deleting"}}]}]' ;;
  esac
  return "${DOCTL_STATUS:-0}"
}

test_open_sets_autoscale_range_zero_to_max_on_elastic_pool_only() {
  ctx_pool_open
  assert_eq "doctl kubernetes cluster node-pool update my-cluster elastic-pool --auto-scale --min-nodes 0 --max-nodes 6" "$(stub_calls)"
}

# R20 实测（2026-12-01）：上限不能低于当前节点数（422）；delete-node 立即把期望节点数减 1；
# 只剩 kube-system 托管组件时自动扩缩不回收节点。所以关闭 = 上限压到当前数 → 逐个删除运行中的节点 → 上限 0。
UPD="doctl kubernetes cluster node-pool update my-cluster elastic-pool --auto-scale --min-nodes 0 --max-nodes"
DEL="doctl kubernetes cluster node-pool delete-node my-cluster elastic-pool"

test_close_clamps_max_deletes_running_nodes_then_sets_max_zero() {
  POOL_JSON='[{"count":2,"max_nodes":6,"nodes":[{"id":"a","status":{"state":"running"}},{"id":"b","status":{"state":"running"}},{"id":"c","status":{"state":"deleting"}}]}]'
  ctx_pool_close >/dev/null
  local c; c=$(stub_calls | grep -v "node-pool get")
  assert_eq "$UPD 2"$'\n'"$DEL a --force"$'\n'"$DEL b --force"$'\n'"$UPD 0" "$c"
  assert_not_contains "$c" "skip-drain"
}

test_close_with_no_nodes_only_sets_max_zero() {
  POOL_JSON='[{"max_nodes":6}]'
  ctx_pool_close >/dev/null
  assert_eq "$UPD 0" "$(stub_calls | grep -v "node-pool get")"
}

test_close_retries_when_autoscaler_adds_a_node_before_max_zero() {
  POOL_JSON='[{"max_nodes":6}]' REJECT_CLOSE=1 CTX_POOL_RETRY_SLEEP=0
  ctx_pool_close >/dev/null 2>&1 || fail "重试后应成功"
  local c; c=$(stub_calls)
  assert_contains "$c" "$DEL n-new --force"
  assert_eq 2 "$(grep -c -- "--max-nodes 0" <<< "$c")"
}

test_close_gives_up_after_repeated_rejection() {
  POOL_JSON='[{"max_nodes":6}]' REJECT_CLOSE=99 CTX_POOL_RETRY_SLEEP=0
  ctx_pool_close >/dev/null 2>&1 && fail "持续被拒时应失败"
  assert_eq 5 "$(stub_calls | grep -c -- "--max-nodes 0")"
}

test_open_and_close_propagate_doctl_failure() {
  DOCTL_STATUS=1 CTX_POOL_RETRY_SLEEP=0
  ctx_pool_open && fail "doctl 失败应返回非 0"
  ctx_pool_close >/dev/null 2>&1 && fail "doctl 失败应返回非 0"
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


test_doctl_only_appears_in_pool_driver() {
  local hits
  hits=$(grep -rlw doctl "$REPO_ROOT/tools/cloud" --include='*.sh' | grep -v -e '/tests/' -e '/pool/doks.sh$' -e '/install-tools.sh$' || true)
  assert_eq "" "$hits" "doctl 只能出现在 pool/doks.sh（宪法：云厂商专用参数集中）"
}

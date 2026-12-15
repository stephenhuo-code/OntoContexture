#!/usr/bin/env bash
# T076/T077：cloud-stop / cloud-start / cloud-status（FR-032～FR-038、R13、R7、R18）
source "$REPO_ROOT/tools/cloud/lifecycle.sh"
stub_log_init
FAKE=$(mktemp -d)
# 假集群：每个 namespace 一个文件，行格式 “Kind/名称 副本数 停止注解”
printf 'Deployment/contexture-bff 1 \nDeployment/web 1 \nStatefulSet/doris-be 1 \nStatefulSet/opensearch 1 \n' > "$FAKE/contexture"
printf 'StatefulSet/mock-mes 1 \n' > "$FAKE/mock-sources"
printf 'Deployment/buildkitd 0 \n' > "$FAKE/contexture-build"
: > "$FAKE/contexture-ci"
printf 'Deployment/envoy-gateway 1 \nDeployment/envoy-contexture-contexture-1 1 \n' > "$FAKE/envoy-gateway-system"
printf 'Deployment/cert-manager 1 \nDeployment/cert-manager-webhook 1 \n' > "$FAKE/cert-manager"
printf 'Deployment/cnpg-cloudnative-pg 1 \n' > "$FAKE/cnpg-system"
printf 'Deployment/doris-operator 1 \n' > "$FAKE/doris-system"
printf 'cron-reindex true \nctx-nightly false \n' > "$FAKE/cronjobs"
NODES=0 BLOCKERS="" STATE_DEV=false TOOLBOX_RUNNING="" LIFECYCLE=running
ctx_load_config() { CTX_CLOUD_NAMESPACE=contexture CTX_CLOUD_NODE_LABEL=example.com/pool CTX_CLOUD_NODE_POOL=elastic CTX_LOG_DIR=$(mktemp -d); }
ctx_state_get() { case $1 in devMode.active) echo "$STATE_DEV" ;; lifecycle.state) echo "$LIFECYCLE" ;; stableVersion.source) echo pipeline ;; stableVersion.bffTag) echo git-abc ;; stableVersion.dirty) echo false ;; esac; }
ctx_state_set() { stub_record "state $*"; }
ctx_dev_reset() { stub_record "dev-reset"; }
ctx_run_smoke_tests() { stub_record "smoke"; }
ctx_lc_wait_ready() { stub_record "wait-ready $*"; }
ctx_kubectl() {
  local ns=contexture args=("$@") i s="$*"
  for ((i = 0; i < ${#args[@]}; i++)); do [[ ${args[i]} == -n ]] && ns=${args[i + 1]}; done
  case "$*" in
    *"get deploy,statefulset"*) cat "$FAKE/$ns" 2>/dev/null ;;
    *"annotate "*)
      stub_record "annotate -n $ns ${s##*annotate }"
      # 模拟 CNPG webhook 尚未就绪：前 N 次解除休眠被拒（T082 实测 connection refused）
      if [[ $s == *hibernation- && -s $FAKE/hib-fail ]]; then
        local n; n=$(cat "$FAKE/hib-fail")
        if ((n > 0)); then echo $((n - 1)) > "$FAKE/hib-fail"; return 1; fi
      fi ;;
    *"scale "*) stub_record "scale -n $ns ${s##*scale }" ;;
    *"get nodes"*) for ((i = 0; i < NODES; i++)); do echo "node/n$i"; done ;;
    *"get pods"*"--field-selector=spec.nodeName"*) printf '%s' "$BLOCKERS" ;;
    *"get pod contexture-toolbox"*) printf '%s' "$TOOLBOX_RUNNING" ;;
    *"get clusters.postgresql.cnpg.io"*) printf 'contexture/pg %s\nmock-sources/mock-qms %s\n' "${HIBERNATED:-}" "${HIBERNATED:-}" ;;
    # 定时任务：名称、是否暂停、生命周期暂停标记（OM Chart 的 cron-reindex 默认即暂停，031 T035 实测）
    *"get cronjob"*) cat "$FAKE/cronjobs" ;;
    *"patch cronjob"*) stub_record "patch cronjob ${s##*patch cronjob }" ;;
    *"get certificate"*) echo True ;;
    # 真实 kubectl：namespace 中没有 Deployment 时 wait --all 报 “no matching resources found” 并返回 1
    *"get deploy -o name"*) grep "^Deployment/" "$FAKE/$ns" 2>/dev/null | cut -d" " -f1 || true ;;
    *"wait --for=condition=Available deployment --all"*) stub_record "kubectl -n $ns wait deployment"; grep -q "^Deployment/" "$FAKE/$ns" 2>/dev/null || { echo "error: no matching resources found" >&2; return 1; } ;;
    *"rollout status"*) stub_record "kubectl $*" ;;
    *) stub_record "kubectl -n $ns $*" ;;
  esac
}

line_of() { stub_calls | grep -n -- "$1" | head -1 | cut -d: -f1; }

test_stop_records_replicas_then_scales_to_zero() {
  ctx_lc_stop >/dev/null
  local c; c=$(stub_calls)
  assert_contains "$c" "annotate -n contexture deployment/contexture-bff contexture.io/stopped-replicas=1"
  assert_contains "$c" "scale -n contexture deployment/contexture-bff --replicas=0"
  assert_contains "$c" "annotate -n contexture-build deployment/buildkitd contexture.io/stopped-replicas=0"
}

test_stop_order_controllers_workloads_cnpg_then_remaining_controllers() {
  ctx_lc_stop >/dev/null
  [[ $(line_of "scale -n doris-system") -lt $(line_of "scale -n contexture statefulset/doris-be") ]] || fail "Doris operator 须先停"
  [[ $(line_of "scale -n envoy-gateway-system deployment/envoy-gateway ") -lt $(line_of "scale -n envoy-gateway-system deployment/envoy-contexture") ]] ||
    fail "Envoy Gateway 控制器须先于代理停止"
  [[ $(line_of "scale -n contexture deployment/web") -lt $(line_of "cnpg.io/hibernation=on") ]] || fail "工作负载须先于 PostgreSQL 停止"
  [[ $(line_of "cnpg.io/hibernation=on") -lt $(line_of "scale -n cnpg-system") ]] || fail "CNPG 休眠须在 operator 停止前"
  [[ $(line_of "cnpg.io/hibernation=on") -lt $(line_of "scale -n cert-manager") ]] || fail "cert-manager 最后停止"
  assert_contains "$(stub_calls)" "patch cronjob ctx-nightly"
}

# 031 T035 云端实测：停止时把所有定时任务暂停、启动时全部恢复，会把 Chart 默认暂停的 OM cron-reindex 也打开；
# 回滚演练中它用旧规格（2.1.1 镜像）每 5 分钟运行一次，把刚恢复的 2.0.3 库再次迁移到 2.1.1。只恢复由停止操作暂停的
test_stop_suspends_only_active_cronjobs_and_marks_them() {
  ctx_lc_stop >/dev/null
  local c; c=$(stub_calls)
  assert_contains "$c" 'patch cronjob ctx-nightly --type merge -p {"spec":{"suspend":true}}'
  assert_contains "$c" "annotate -n contexture cronjob/ctx-nightly contexture.io/lifecycle-suspended=true"
  assert_not_contains "$c" "cron-reindex"
}

test_start_resumes_only_cronjobs_suspended_by_stop() {
  printf 'cron-reindex true \nctx-nightly true true\n' > "$FAKE/cronjobs"
  CTX_CLOUD_NAMESPACE=contexture ctx_lc_resume >/dev/null
  local c; c=$(stub_calls)
  assert_contains "$c" 'patch cronjob ctx-nightly --type merge -p {"spec":{"suspend":false}}'
  assert_contains "$c" "annotate -n contexture cronjob/ctx-nightly contexture.io/lifecycle-suspended-"
  assert_not_contains "$c" "cron-reindex"
  printf 'cron-reindex true \nctx-nightly false \n' > "$FAKE/cronjobs"
}

test_stop_never_touches_dev_or_system_namespaces() {
  ctx_lc_stop >/dev/null
  assert_not_contains "$(stub_calls)" "-n dev "
  assert_not_contains "$(stub_calls)" "-n kube-system"
}

test_stop_waits_for_pool_to_reach_zero_and_records_stopped() {
  ctx_lc_stop >/dev/null
  assert_contains "$(stub_calls | tail -1)" "lifecycle.state=stopped"
}

test_stop_timeout_reports_blocking_pods_and_exits_4() {
  NODES=1 BLOCKERS=$'other-ns\tsomething-0\n' CTX_LC_TIMEOUT=1 CTX_LC_POLL=1
  assert_status 4 ctx_lc_stop
  assert_contains "$OUTPUT" "something-0"
}

test_stop_confirms_when_dev_mode_or_toolbox_running_and_ends_dev_mode() {
  STATE_DEV=true
  CONFIRM= assert_status 3 ctx_lc_stop
  assert_not_contains "$(stub_calls)" "scale"
  STATE_DEV=false TOOLBOX_RUNNING=pod/contexture-toolbox
  CONFIRM= assert_status 3 ctx_lc_stop
  STATE_DEV=true TOOLBOX_RUNNING=
  CONFIRM=yes ctx_lc_stop >/dev/null
  [[ $(line_of dev-reset) -lt $(line_of "scale ") ]] || fail "须先结束开发模式"
}

test_stop_is_idempotent_when_already_stopped() {
  LIFECYCLE=stopped
  printf 'Deployment/web 0 1\n' > "$FAKE/contexture"
  ctx_lc_stop >/dev/null
  assert_not_contains "$(stub_calls)" "annotate -n contexture deployment/web contexture.io/stopped-replicas=0"
}

test_start_restores_recorded_replicas_in_reverse_order_and_runs_smoke() {
  for f in "$FAKE"/*; do sed -i -E 's#^([^ ]+) ([0-9]+) $#\1 0 \2#' "$f"; done
  HIBERNATED=on
  LIFECYCLE=stopped
  ctx_lc_start >/dev/null
  local c; c=$(stub_calls)
  assert_contains "$c" "scale -n contexture deployment/contexture-bff --replicas=1"
  assert_contains "$c" "annotate -n contexture deployment/contexture-bff contexture.io/stopped-replicas-"
  [[ $(line_of "scale -n cnpg-system") -lt $(line_of "cnpg.io/hibernation-") ]] || fail "CNPG operator 须先恢复"
  [[ $(line_of "cnpg.io/hibernation-") -lt $(line_of "scale -n contexture deployment/contexture-bff") ]] || fail "数据库须先于工作负载恢复"
  [[ $(line_of "scale -n envoy-gateway-system deployment/envoy-gateway ") -lt $(line_of "scale -n envoy-gateway-system deployment/envoy-contexture") ]] ||
    fail "R3：先恢复 Envoy Gateway 控制器，再恢复代理副本"
  assert_contains "$c" "smoke"
  assert_contains "$(stub_calls | tail -1)" "lifecycle.state=running"
}

test_status_reports_state_dev_mode_version_nodes_and_residue() {
  NODES=2 TOOLBOX_RUNNING=pod/contexture-toolbox STATE_DEV=true
  local out; out=$(ctx_lc_status)
  assert_contains "$out" "运行状态"
  assert_contains "$out" "开发模式（无本地进程）"
  assert_contains "$out" "git-abc"
  assert_contains "$out" "流水线"
  assert_contains "$out" "弹性池节点：2"
  assert_contains "$out" "contexture-toolbox"
}

# resume：只恢复（解除休眠、按注解恢复副本、恢复定时任务），不等待、不跑冒烟测试；cloud-deploy 部署前调用
test_resume_restores_annotated_workloads_without_waiting_or_smoke() {
  printf 'Deployment/envoy-gateway 1 \nDeployment/envoy-contexture-contexture-1 0 1\n' > "$FAKE/envoy-gateway-system"
  ctx_lc_resume >/dev/null
  local calls; calls=$(stub_calls)
  assert_contains "$calls" "scale -n envoy-gateway-system deployment/envoy-contexture-contexture-1 --replicas=1"
  assert_contains "$calls" "annotate -n envoy-gateway-system deployment/envoy-contexture-contexture-1 contexture.io/stopped-replicas-"
  assert_not_contains "$calls" "smoke"
  assert_not_contains "$calls" "wait-ready"
}

test_resume_is_a_no_op_when_nothing_is_stopped() {
  ctx_lc_resume >/dev/null
  assert_not_contains "$(stub_calls)" "scale "
}

# T082 实测：弹性池为 0 时恢复 CNPG operator 后立即解除休眠，webhook 尚未就绪（connection refused），启动在 3 秒内失败
test_start_waits_for_operator_rollout_before_unhibernating() {
  for f in "$FAKE"/*; do sed -i -E 's#^([^ ]+) ([0-9]+) $#\1 0 \2#' "$f"; done
  HIBERNATED=on
  ctx_lc_resume >/dev/null
  local roll; roll=$(line_of "cnpg-system rollout status")
  [[ -n $roll ]] || fail "未等待 CNPG operator 就绪"
  [[ $(line_of "scale -n cnpg-system") -lt $roll && $roll -lt $(line_of "cnpg.io/hibernation-") ]] || fail "须在恢复 operator 后、解除休眠前等待"
}

test_unhibernate_retries_until_webhook_accepts() {
  echo 2 > "$FAKE/hib-fail"; HIBERNATED=on
  CTX_LC_RETRY_SLEEP=0 ctx_lc_cnpg off >/dev/null 2>&1 || fail "webhook 就绪后应成功"
  [[ $(stub_calls | grep -c "contexture cluster.postgresql.cnpg.io/pg cnpg.io/hibernation-") -eq 3 ]] || fail "应重试到成功（共 3 次）"
}

# T082 实测：mock-sources 只有 StatefulSet、contexture-ci 为空，wait --all 返回 1，环境已就绪但 cloud-start 判定失败
test_wait_ready_skips_namespaces_without_deployments() {
  eval "$(sed -n '/^ctx_lc_wait_ready()/,/^}/p' "$REPO_ROOT/tools/cloud/lifecycle.sh")"
  ctx_report_unschedulable() { stub_record "report-unschedulable"; }
  ctx_lc_wait_ready || fail "没有 Deployment 的 namespace 不应判为未就绪"
  assert_not_contains "$(stub_calls)" "report-unschedulable"
  assert_contains "$(stub_calls)" "kubectl -n mock-sources rollout status statefulset"
  assert_contains "$(stub_calls)" "kubectl -n contexture wait deployment"
}

# T082 实测：已停止时再执行 cloud-stop，CNPG operator 已停，给已休眠的集群再加注解被 webhook 拒绝（connection refused），重复停止失败
test_stop_skips_clusters_already_hibernated() {
  HIBERNATED=on
  ctx_lc_cnpg on >/dev/null || fail "已休眠的集群不应再加注解"
  assert_not_contains "$(stub_calls)" "hibernation=on"
}

test_stop_hibernates_clusters_not_yet_hibernated() {
  ctx_lc_cnpg on >/dev/null
  assert_contains "$(stub_calls)" "annotate -n contexture cluster.postgresql.cnpg.io/pg cnpg.io/hibernation=on"
}

# ---------- 030 修订 R1（T093）：节点池驱动——停止后整个集群缩到 0（FR-039～FR-042、research R20） ----------
use_pool_driver() {
  CTX_CLOUD_POOL_DRIVER=stub CTX_CLOUD_POOL_MAX=6
  ctx_pool_open() { stub_record "pool-open"; return "${POOL_OPEN_STATUS:-0}"; }
  ctx_pool_close() { stub_record "pool-close"; NODES=0; return "${POOL_CLOSE_STATUS:-0}"; }   # 驱动负责删除节点
  ctx_pool_max() { echo "${POOL_MAX:-6}"; }
}

test_r1_stop_closes_pool_after_all_contexture_controllers_stopped() {
  use_pool_driver
  ctx_lc_stop >/dev/null
  local close; close=$(line_of "pool-close")
  [[ -n $close ]] || fail "配置驱动时停止须关闭弹性池"
  [[ $(line_of "scale -n cert-manager") -lt $close ]] || fail "须在织境控制器全部停止后关闭弹性池"
  [[ $close -lt $(line_of "lifecycle.state=stopped") ]] || fail "关闭弹性池后才记录已停止"
  assert_not_contains "$(stub_calls)" "pool-delete-node"
}

test_r1_stop_with_only_system_pods_on_pool_closes_and_waits_for_zero_nodes() {
  use_pool_driver
  NODES=2 BLOCKERS=$'kube-system	coredns-abc
kube-system	konnectivity-agent-x
' CTX_LC_POLL=1 CTX_LC_TIMEOUT=3
  local out; out=$(ctx_lc_stop)
  assert_contains "$(stub_calls)" "pool-close"
  assert_contains "$out" "弹性池节点：0"
  assert_contains "$(stub_calls | tail -1)" "lifecycle.state=stopped"
}

test_r1_stop_fails_without_recording_stopped_when_pool_close_fails() {
  use_pool_driver
  POOL_CLOSE_STATUS=1
  assert_status 1 ctx_lc_stop
  assert_contains "$OUTPUT" "关闭弹性池失败"
  assert_not_contains "$(stub_calls)" "lifecycle.state=stopped"
}

test_r1_stop_keeps_pool_open_and_reports_foreign_workloads() {
  use_pool_driver
  NODES=1 BLOCKERS=$'other-ns\tsomething-0\nkube-system\tcoredns-abc\n' CTX_LC_TIMEOUT=1 CTX_LC_POLL=1
  assert_status 4 ctx_lc_stop
  assert_contains "$OUTPUT" "something-0"
  assert_not_contains "$(stub_calls)" "pool-close"
}

test_r1_stop_ignores_terminating_contexture_pods_when_deciding_to_close() {
  use_pool_driver
  NODES=1 BLOCKERS=$'contexture\tweb-123\ncert-manager\tcert-manager-1\n' CTX_LC_POLL=1 CTX_LC_TIMEOUT=3
  ctx_lc_stop >/dev/null
  assert_contains "$(stub_calls)" "pool-close"
}

test_r1_stop_without_driver_never_touches_pool() {
  ctx_pool_close() { stub_record "pool-close"; }
  ctx_lc_stop >/dev/null
  assert_not_contains "$(stub_calls)" "pool-"
}

test_r1_resume_opens_pool_before_restoring_anything() {
  use_pool_driver
  for f in "$FAKE"/*; do sed -i -E 's#^([^ ]+) ([0-9]+) $#\1 0 \2#' "$f"; done
  ctx_lc_resume >/dev/null
  local open; open=$(line_of "pool-open")
  [[ -n $open && $open -lt $(line_of "scale -n cnpg-system") ]] || fail "须先开放弹性池再恢复控制器"
}

test_r1_resume_fails_without_restoring_when_pool_cannot_open() {
  use_pool_driver
  POOL_OPEN_STATUS=1
  for f in "$FAKE"/*; do sed -i -E 's#^([^ ]+) ([0-9]+) $#\1 0 \2#' "$f"; done
  ctx_lc_resume >/dev/null 2>&1 && fail "开放弹性池失败时 resume 应失败"
  assert_not_contains "$(stub_calls)" "scale "
}

test_r1_status_shows_pool_limit_when_driver_configured() {
  use_pool_driver
  POOL_MAX=0
  assert_contains "$(ctx_lc_status)" "弹性池上限：0（已关闭）"
  POOL_MAX=6
  assert_contains "$(ctx_lc_status)" "弹性池上限：6（已开放）"
}

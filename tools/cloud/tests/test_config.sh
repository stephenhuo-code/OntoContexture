#!/usr/bin/env bash
# T008：.env.cloud 校验（contracts/cloud-config.md；FR-004、FR-005）
source "$REPO_ROOT/tools/cloud/common.sh"

kubectl() {  # 桩：已知上下文 ctx-ok，且 API 可达
  case "$*" in
    *"config get-contexts -o name"*) echo ctx-ok ;;
    *"get --raw /version"*) echo '{}' ;;
    *) return 0 ;;
  esac
}

write_env() {  # write_env <目录> [覆盖的 键=值 ...]
  local dir=$1; shift
  : > "$dir/kubeconfig"; chmod 600 "$dir/kubeconfig"
  {
    echo "CTX_CLOUD_KUBECONFIG=$dir/kubeconfig"
    echo "CTX_CLOUD_CONTEXT=ctx-ok"
    echo "CTX_CLOUD_NODE_LABEL=example.com/node-pool"
    echo "CTX_CLOUD_NODE_POOL=elastic"
    echo "CTX_CLOUD_STORAGE_CLASS=standard-rwo"
    echo "CTX_CLOUD_DOMAIN=ctx.example.com"
    echo "CTX_CLOUD_ACME_EMAIL=ops@example.com"
    echo "CTX_CLOUD_REGISTRY=registry.example.com/ctx"
    echo "CTX_CLOUD_REGISTRY_READ_TOKEN=secret-read-token-value"
    echo "CTX_CLOUD_REGISTRY_WRITE_TOKEN=secret-write-token-value"
  } > "$dir/env"
  local kv
  for kv in "$@"; do
    sed -i "/^${kv%%=*}=/d" "$dir/env"
    [[ $kv == *= ]] || echo "$kv" >> "$dir/env"
  done
  printf '%s' "$dir/env"
}

test_valid_config_loads_with_defaults() {
  local d; d=$(tmpdir)
  ctx_load_config "$(write_env "$d")"
  assert_eq contexture "$CTX_CLOUD_NAMESPACE" "namespace 默认值"
  assert_eq production "$CTX_CLOUD_ACME_SERVER" "签发器默认值"
}

test_missing_required_key_exits_2() {
  local d; d=$(tmpdir)
  assert_status 2 ctx_load_config "$(write_env "$d" CTX_CLOUD_DOMAIN=)"
  assert_contains "$OUTPUT" CTX_CLOUD_DOMAIN
}

test_kubeconfig_must_be_mode_600() {
  local d; d=$(tmpdir); local env; env=$(write_env "$d"); chmod 644 "$d/kubeconfig"
  assert_status 2 ctx_load_config "$env"
  assert_contains "$OUTPUT" 600
}

test_unknown_context_exits_2() {
  local d; d=$(tmpdir)
  assert_status 2 ctx_load_config "$(write_env "$d" CTX_CLOUD_CONTEXT=ctx-missing)"
  assert_contains "$OUTPUT" ctx-missing
}

test_local_domains_are_rejected() {
  local d; d=$(tmpdir)
  assert_status 2 ctx_load_config "$(write_env "$d" CTX_CLOUD_DOMAIN=localhost)"
  assert_status 2 ctx_load_config "$(write_env "$d" CTX_CLOUD_DOMAIN=sso.127.0.0.1.nip.io)"
  assert_status 2 ctx_load_config "$(write_env "$d" CTX_CLOUD_DOMAIN=not_a_domain)"
}

test_acme_server_must_be_staging_or_production() {
  local d; d=$(tmpdir)
  assert_status 2 ctx_load_config "$(write_env "$d" CTX_CLOUD_ACME_SERVER=prod)"
  ctx_load_config "$(write_env "$d" CTX_CLOUD_ACME_SERVER=staging)"
}

test_errors_never_echo_token_values() {
  local d; d=$(tmpdir)
  assert_status 2 ctx_load_config "$(write_env "$d" CTX_CLOUD_DOMAIN=localhost)"
  assert_not_contains "$OUTPUT" secret-read-token-value
  assert_not_contains "$OUTPUT" secret-write-token-value
}

test_missing_env_file_exits_2_with_hint() {
  assert_status 2 ctx_load_config /nonexistent/.env.cloud
  assert_contains "$OUTPUT" ".env.cloud.example"
}

test_confirm_requires_yes() {
  CONFIRM=yes ctx_confirm "删除" </dev/null
  CONFIRM= assert_status 3 ctx_confirm "删除"
}

# T092（030 修订 R1）：节点池驱动配置（FR-039）
test_pool_driver_defaults_to_none_with_no_op_hooks() {
  local d; d=$(tmpdir)
  ctx_load_config "$(write_env "$d")"
  assert_eq 6 "$CTX_CLOUD_POOL_MAX" "上限默认值"
  ctx_pool_enabled && fail "未配置驱动时不应启用"
  ctx_pool_open || fail "未配置驱动时 open 为空操作"
  ctx_pool_close || fail "未配置驱动时 close 为空操作"
  ctx_require_pool_open || fail "未配置驱动时不应拦截命令"
}

test_pool_driver_doks_loads_driver() {
  local d; d=$(tmpdir)
  ctx_load_config "$(write_env "$d" CTX_CLOUD_POOL_DRIVER=doks CTX_CLOUD_POOL_CLUSTER=my-cluster CTX_CLOUD_POOL_MAX=4)"
  ctx_pool_enabled || fail "应启用驱动"
  assert_eq 4 "$CTX_CLOUD_POOL_MAX"
  assert_contains "$(declare -f ctx_pool_close)" "doctl"
}

test_unknown_pool_driver_exits_2() {
  local d; d=$(tmpdir)
  assert_status 2 ctx_load_config "$(write_env "$d" CTX_CLOUD_POOL_DRIVER=nope CTX_CLOUD_POOL_CLUSTER=c)"
  assert_contains "$OUTPUT" CTX_CLOUD_POOL_DRIVER
  assert_status 2 ctx_load_config "$(write_env "$d" 'CTX_CLOUD_POOL_DRIVER=../common' CTX_CLOUD_POOL_CLUSTER=c)"
}

test_pool_driver_requires_cluster() {
  local d; d=$(tmpdir)
  assert_status 2 ctx_load_config "$(write_env "$d" CTX_CLOUD_POOL_DRIVER=doks)"
  assert_contains "$OUTPUT" CTX_CLOUD_POOL_CLUSTER
}

test_pool_max_must_be_positive_integer() {
  local d v; d=$(tmpdir)
  for v in 0 -1 abc 1.5; do
    assert_status 2 ctx_load_config "$(write_env "$d" CTX_CLOUD_POOL_MAX=$v)"
    assert_contains "$OUTPUT" CTX_CLOUD_POOL_MAX
  done
}

test_require_pool_open_refuses_when_pool_closed() {
  CTX_CLOUD_POOL_DRIVER=doks
  ctx_pool_max() { echo 0; }
  assert_status 2 ctx_require_pool_open
  assert_contains "$OUTPUT" "make cloud-start"
  ctx_pool_max() { echo 6; }
  ctx_require_pool_open || fail "已开放时不应拦截"
  ctx_pool_max() { return 1; }
  assert_status 2 ctx_require_pool_open
}

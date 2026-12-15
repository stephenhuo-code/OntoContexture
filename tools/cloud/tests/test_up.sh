#!/usr/bin/env bash
# tools/up.sh（make up / make down，本地 kind）：031 起纳入 bash 覆盖率统计（宪法 I 变更行门禁）。
# up 需要本机 Docker、kind 与 .env.local，工具箱中无法运行；这里覆盖 down 分支，kind 以 PATH 桩替代。
stub_log_init

fake_kind() {
  local bin; bin=$(tmpdir)
  printf '#!/usr/bin/env bash\nprintf "kind %%s\\n" "$*" >> "%s"\n' "$STUB_LOG" > "$bin/kind"
  chmod +x "$bin/kind"
  printf '%s' "$bin"
}

test_down_deletes_default_cluster() {
  local bin; bin=$(fake_kind)
  PATH="$bin:$PATH" CTX_KIND_CLUSTER= "$REPO_ROOT/tools/up.sh" down
  assert_eq "kind delete cluster --name contexture" "$(stub_calls)"
}

test_down_uses_cluster_name_from_environment() {
  local bin; bin=$(fake_kind)
  PATH="$bin:$PATH" CTX_KIND_CLUSTER=ctx-test "$REPO_ROOT/tools/up.sh" down
  assert_eq "kind delete cluster --name ctx-test" "$(stub_calls)"
}

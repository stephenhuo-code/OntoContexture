#!/usr/bin/env bash
# T036：缺少 uv 的开发机上执行 make lint / make test，提示改用云端命令（FR-001a）
no_uv_path() {
  local d; d=$(tmpdir); local c
  for c in make sh bash env cat; do ln -s "$(command -v "$c")" "$d/$c"; done
  printf '%s' "$d"
}

test_lint_without_uv_points_to_cloud_lint() {
  local p; p=$(no_uv_path)
  assert_status 2 env PATH="$p" make -s -C "$REPO_ROOT" lint
  assert_contains "$OUTPUT" "make cloud-lint"
}

test_test_without_uv_points_to_cloud_test() {
  local p; p=$(no_uv_path)
  assert_status 2 env PATH="$p" make -s -C "$REPO_ROOT" test
  assert_contains "$OUTPUT" "make cloud-test"
}

# 031 T018：OM 升级的运维命令
test_om_targets_dispatch_to_scripts() {
  local out
  out=$(make -n -s -C "$REPO_ROOT" cloud-om-backup cloud-om-post-upgrade)
  assert_contains "$out" "tools/cloud/om_backup.sh backup"
  assert_contains "$out" "tools/cloud/toolbox.sh om-post-upgrade"
  out=$(make -n -s -C "$REPO_ROOT" cloud-om-restore DIR=/b/20261215)
  assert_contains "$out" "tools/cloud/om_backup.sh restore /b/20261215"
}

test_om_inventory_export_writes_out_and_compare_runs_locally() {
  local out
  out=$(make -n -s -C "$REPO_ROOT" cloud-om-inventory ACTION=export OUT=/tmp/before.json)
  assert_contains "$out" "tools/cloud/toolbox.sh om-inventory > /tmp/before.json"
  out=$(make -n -s -C "$REPO_ROOT" cloud-om-inventory ACTION=compare BEFORE=a.json AFTER=b.json)
  assert_contains "$out" "python -m tools.om_inventory compare a.json b.json"
}

test_om_inventory_requires_action_arguments() {
  assert_status 2 make -s -C "$REPO_ROOT" cloud-om-inventory ACTION=export
  assert_contains "$OUTPUT" "OUT="
  assert_status 2 make -s -C "$REPO_ROOT" cloud-om-restore
  assert_contains "$OUTPUT" "DIR="
}

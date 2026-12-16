#!/usr/bin/env bash
# 031 T016：OM 与 Airflow 元数据库的备份与恢复（FR-005、FR-007，data-model §3）
source "$REPO_ROOT/tools/cloud/om_backup.sh"
stub_log_init
ctx_load_config() { CTX_CLOUD_NAMESPACE=contexture CTX_CLOUD_CONTEXT=ctx CTX_CLOUD_KUBECONFIG=/k; }
ctx_kubectl() {
  stub_record "kubectl $*"
  case "$*" in
    "get pod -l cnpg.io/cluster=pg,cnpg.io/instanceRole=primary -o name") echo "pod/pg-1" ;;
    *"pg_dump"*"-d openmetadata"*) printf 'OMDUMP' ;;
    *"pg_dump"*"-d airflow"*) printf 'AFDUMP' ;;
    *"pg_restore"*) cat >/dev/null ;;
    *"psql"*) : ;;
    "get deploy openmetadata -o jsonpath={.metadata.labels.helm\.sh/chart}") echo "openmetadata-2.0.3" ;;
    "get deploy openmetadata -o jsonpath="*) echo "registry/contexture/openmetadata-server:2.0.3-ctx.2" ;;
  esac
}

backup_dir() { find "$CTX_OM_BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d | head -1; }

test_backup_dumps_both_databases_with_private_permissions() {
  export CTX_OM_BACKUP_DIR; CTX_OM_BACKUP_DIR=$(tmpdir)/b; ctx_om_backup_main backup >/dev/null
  local d; d=$(backup_dir)
  assert_eq "700" "$(stat -c %a "$d")" "备份目录权限"
  assert_eq "OMDUMP" "$(cat "$d/openmetadata.dump")"
  assert_eq "AFDUMP" "$(cat "$d/airflow.dump")"
  assert_eq "600" "$(stat -c %a "$d/openmetadata.dump")" "文件权限"
  assert_eq "600" "$(stat -c %a "$d/manifest.json")"
  local c; c=$(stub_calls)
  assert_contains "$c" "exec -i pg-1 -c postgres -- pg_dump -Fc -d openmetadata"
  assert_contains "$c" "exec -i pg-1 -c postgres -- pg_dump -Fc -d airflow"
}

test_backup_manifest_records_versions_sizes_and_checksums() {
  export CTX_OM_BACKUP_DIR; CTX_OM_BACKUP_DIR=$(tmpdir)/b; ctx_om_backup_main backup >/dev/null
  local d m; d=$(backup_dir); m=$(cat "$d/manifest.json")
  assert_eq "2.0.3-ctx.2" "$(jq -r .om_image_tag <<< "$m")"
  assert_eq "openmetadata-2.0.3" "$(jq -r .om_chart <<< "$m")"
  assert_eq "6" "$(jq -r '.files[] | select(.database=="openmetadata") | .size' <<< "$m")"
  assert_eq "$(sha256sum "$d/airflow.dump" | cut -d' ' -f1)" \
    "$(jq -r '.files[] | select(.database=="airflow") | .sha256' <<< "$m")"
}

test_backup_output_has_no_credentials() {
  CTX_OM_BACKUP_DIR=$(tmpdir)/b assert_status 0 ctx_om_backup_main backup
  assert_not_contains "$OUTPUT" "password"
  assert_not_contains "$(stub_calls)" "secret"
}

test_restore_requires_confirmation_and_changes_nothing_without_it() {
  export CTX_OM_BACKUP_DIR; CTX_OM_BACKUP_DIR=$(tmpdir)/b; ctx_om_backup_main backup >/dev/null
  local d; d=$(backup_dir); : > "$STUB_LOG"
  CONFIRM= assert_status 3 ctx_om_backup_main restore "$d"
  assert_not_contains "$(stub_calls)" "scale"
  assert_not_contains "$(stub_calls)" "pg_restore"
}

test_restore_scales_down_then_restores_both_databases() {
  export CTX_OM_BACKUP_DIR; CTX_OM_BACKUP_DIR=$(tmpdir)/b; ctx_om_backup_main backup >/dev/null
  local d; d=$(backup_dir); : > "$STUB_LOG"
  CONFIRM=yes ctx_om_backup_main restore "$d" >/dev/null
  local c; c=$(stub_calls)
  assert_contains "$c" "scale deploy openmetadata --replicas=0"
  assert_contains "$c" "scale deploy,sts -l release=airflow --replicas=0"
  assert_contains "$c" "pg_restore -d openmetadata"
  assert_contains "$c" "pg_restore -d airflow"
  [[ $(grep -n 'scale deploy openmetadata' <<< "$c" | cut -d: -f1) -lt $(grep -n pg_restore <<< "$c" | head -1 | cut -d: -f1) ]] ||
    fail "须先缩容再恢复"
  assert_not_contains "$c" "helm"
}

# 031 T035 云端实测：--clean 按备份逐个删除对象，新版本迁移改动过的约束与分区（如 thread_entity_legacy 上的约束、
# 分区表 activity_stream 的继承约束）与备份冲突，pg_restore 失败。须先重建 public schema（权限同 PostgreSQL 15+ 默认）
test_restore_recreates_public_schema_before_each_restore() {
  export CTX_OM_BACKUP_DIR; CTX_OM_BACKUP_DIR=$(tmpdir)/b; ctx_om_backup_main backup >/dev/null
  local d; d=$(backup_dir); : > "$STUB_LOG"
  CONFIRM=yes ctx_om_backup_main restore "$d" >/dev/null
  local c db reset; c=$(stub_calls)
  for db in openmetadata airflow; do
    reset="exec -i pg-1 -c postgres -- psql -v ON_ERROR_STOP=1 -d $db -c DROP SCHEMA public CASCADE; CREATE SCHEMA public AUTHORIZATION pg_database_owner; GRANT USAGE ON SCHEMA public TO PUBLIC;"
    assert_contains "$c" "$reset"
    [[ $(grep -nF -- "$reset" <<< "$c" | cut -d: -f1) -lt $(grep -n "pg_restore -d $db" <<< "$c" | cut -d: -f1) ]] ||
      fail "$db 须先重建 schema 再恢复"
  done
  assert_not_contains "$c" "--clean"
}

# 031 T035 云端实测：OM 的 cron-reindex 等任务 Pod 完成后不删除，按标签等待删除会一直超时（300 秒）；只等仍在运行的 Pod
test_restore_waits_only_for_pods_still_running() {
  export CTX_OM_BACKUP_DIR; CTX_OM_BACKUP_DIR=$(tmpdir)/b; ctx_om_backup_main backup >/dev/null
  local d; d=$(backup_dir); : > "$STUB_LOG"
  CONFIRM=yes ctx_om_backup_main restore "$d" >/dev/null
  local c; c=$(stub_calls)
  assert_contains "$c" "wait --for=delete pod -l app.kubernetes.io/name=openmetadata --field-selector=status.phase!=Succeeded,status.phase!=Failed"
  assert_contains "$c" "wait --for=delete pod -l release=airflow --field-selector=status.phase!=Succeeded,status.phase!=Failed"
}

test_restore_rejects_tampered_backup() {
  export CTX_OM_BACKUP_DIR; CTX_OM_BACKUP_DIR=$(tmpdir)/b; ctx_om_backup_main backup >/dev/null
  local d; d=$(backup_dir); printf 'X' >> "$d/airflow.dump"; : > "$STUB_LOG"
  CONFIRM=yes assert_status 1 ctx_om_backup_main restore "$d"
  assert_contains "$OUTPUT" "校验"
  assert_not_contains "$(stub_calls)" "pg_restore"
}

test_restore_without_directory_is_usage_error() {
  CONFIRM=yes assert_status 2 ctx_om_backup_main restore
  assert_status 2 ctx_om_backup_main bogus
}

# 031：升级与回滚前清空 Fuseki 数据卷（2.1 起镜像与挂载路径改变；RDF 由 OM 的 RdfIndexApp 重建）
test_fuseki_reset_requires_confirmation() {
  CONFIRM= assert_status 3 ctx_om_backup_main fuseki-reset
  assert_not_contains "$(stub_calls)" "delete"
}

test_fuseki_reset_scales_down_and_deletes_volume() {
  CONFIRM=yes ctx_om_backup_main fuseki-reset >/dev/null
  local c; c=$(stub_calls)
  assert_contains "$c" "scale sts fuseki --replicas=0"
  assert_contains "$c" "delete pvc data-fuseki-0 --ignore-not-found"
  [[ $(grep -n 'scale sts fuseki' <<< "$c" | cut -d: -f1) -lt $(grep -n 'delete pvc' <<< "$c" | cut -d: -f1) ]] ||
    fail "须先缩容再删除数据卷"
}

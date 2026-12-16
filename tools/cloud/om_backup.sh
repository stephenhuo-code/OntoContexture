#!/usr/bin/env bash
# 031：OM 升级前备份、回滚时恢复 OpenMetadata 与 Airflow 的元数据库（FR-005、FR-007，data-model §3）。
#   backup：在 CNPG 集群 pg 的主实例内对 openmetadata、airflow 两库执行 pg_dump -Fc，写到集群外的开发机
#           $CTX_OM_BACKUP_DIR/<时间戳>/（目录 700、文件 600），并生成 manifest.json（版本、镜像、Chart、大小、SHA-256）。
#   restore <目录>：须确认；校验 SHA-256 后把 OM 与 Airflow 缩到 0，重建 public schema 后 pg_restore。
#           切回 2.0.3 配置与升级后重建不在本脚本内（quickstart 第 5 步）。
#   fuseki-reset：须确认；停止 Fuseki 并删除其数据卷（升级与回滚部署前执行）。
# 数据库连接走 Pod 内本地套接字（postgres 用户），不读取、不输出任何凭证。
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source "$HERE/common.sh"

CTX_OM_DATABASES=(openmetadata airflow)

ctx_om_pg_primary() {
  local pod
  pod=$(ctx_kubectl get pod -l cnpg.io/cluster=pg,cnpg.io/instanceRole=primary -o name)
  [[ -n $pod ]] || ctx_die "$CTX_EXIT_FAILED" "找不到 CNPG 集群 pg 的主实例 Pod"
  printf '%s' "${pod#pod/}"
}

ctx_om_backup() {
  local root=${CTX_OM_BACKUP_DIR:-$HOME/.cache/contexture/om-backups}
  local ts dir pod db image chart files=()
  ts=$(date -u +%Y%m%dT%H%M%SZ)
  dir=$root/$ts
  mkdir -p "$root"
  (umask 077; mkdir "$dir")
  chmod 700 "$dir"
  pod=$(ctx_om_pg_primary)
  for db in "${CTX_OM_DATABASES[@]}"; do
    ctx_log "备份数据库 $db（$pod）"
    (umask 077; ctx_kubectl exec -i "$pod" -c postgres -- pg_dump -Fc -d "$db" > "$dir/$db.dump") ||
      ctx_die "$CTX_EXIT_FAILED" "pg_dump $db 失败"
    chmod 600 "$dir/$db.dump"
    files+=("$(jq -cn --arg db "$db" --arg file "$db.dump" --argjson size "$(stat -c %s "$dir/$db.dump")" \
      --arg sha "$(sha256sum "$dir/$db.dump" | cut -d' ' -f1)" '{database: $db, file: $file, size: $size, sha256: $sha}')")
  done
  image=$(ctx_kubectl get deploy openmetadata -o jsonpath='{.spec.template.spec.containers[0].image}')
  chart=$(ctx_kubectl get deploy openmetadata -o 'jsonpath={.metadata.labels.helm\.sh/chart}')
  (umask 077; printf '%s\n' "${files[@]}" | jq -s --arg ts "$ts" --arg image "$image" --arg tag "${image##*:}" \
    --arg chart "$chart" --arg ns "$CTX_CLOUD_NAMESPACE" \
    '{taken_at: $ts, namespace: $ns, om_image: $image, om_image_tag: $tag, om_chart: $chart, files: .}' > "$dir/manifest.json")
  chmod 600 "$dir/manifest.json"
  ctx_log "备份完成：$dir"
  printf '  OM 镜像 %s，Chart %s\n' "${image##*:}" "$chart"
}

ctx_om_restore() {
  local dir=$1 pod db expected actual
  [[ -f $dir/manifest.json ]] || ctx_die "$CTX_EXIT_CONFIG" "$dir 中没有 manifest.json"
  for db in "${CTX_OM_DATABASES[@]}"; do
    expected=$(jq -r --arg db "$db" '.files[] | select(.database == $db) | .sha256' "$dir/manifest.json")
    actual=$(sha256sum "$dir/$db.dump" 2>/dev/null | cut -d' ' -f1)
    [[ -n $expected && $expected == "$actual" ]] || ctx_die "$CTX_EXIT_FAILED" "$db.dump 的 SHA-256 校验不通过，拒绝恢复"
  done
  ctx_confirm "将停止 OpenMetadata 与 Airflow，并用 $dir 中的备份（OM $(jq -r .om_image_tag "$dir/manifest.json")）覆盖数据库 ${CTX_OM_DATABASES[*]}。"
  ctx_log "停止 OpenMetadata 与 Airflow"
  ctx_kubectl scale deploy openmetadata --replicas=0
  ctx_kubectl scale deploy,sts -l release=airflow --replicas=0
  # 已完成的任务 Pod（如 OM 的 cron-reindex）不会被删除，只等仍在运行的 Pod
  local running='--field-selector=status.phase!=Succeeded,status.phase!=Failed'
  ctx_kubectl wait --for=delete pod -l app.kubernetes.io/name=openmetadata "$running" --timeout=300s || true
  ctx_kubectl wait --for=delete pod -l release=airflow "$running" --timeout=300s || true
  pod=$(ctx_om_pg_primary)
  for db in "${CTX_OM_DATABASES[@]}"; do
    ctx_log "恢复数据库 $db"
    # 先重建 public schema（权限同 PostgreSQL 15+ 默认）：新版本迁移改动过的约束与分区与备份不一致，pg_restore --clean
    # 按备份逐个删除时失败（T035 实测：分区表 activity_stream 的继承约束、thread_entity_legacy 上已存在的约束）
    ctx_kubectl exec -i "$pod" -c postgres -- psql -v ON_ERROR_STOP=1 -d "$db" -c \
      "DROP SCHEMA public CASCADE; CREATE SCHEMA public AUTHORIZATION pg_database_owner; GRANT USAGE ON SCHEMA public TO PUBLIC;" \
      >/dev/null || ctx_die "$CTX_EXIT_FAILED" "重建 $db 的 public schema 失败"
    ctx_kubectl exec -i "$pod" -c postgres -- pg_restore -d "$db" < "$dir/$db.dump" ||
      ctx_die "$CTX_EXIT_FAILED" "pg_restore $db 失败"
  done
  ctx_log "恢复完成。下一步：在 2.0.3 的工作树执行 make cloud-deploy，再执行 make cloud-om-post-upgrade（quickstart 第 5 步）"
}

# 升级到 2.1.1 与回滚到 2.0.3 前执行：两版 Fuseki 镜像的数据目录布局与挂载路径不同（031 research R5），
# 旧数据卷不能直接沿用。RDF 是派生数据，部署后由 make cloud-om-post-upgrade 的 RdfIndexApp 重建，无需备份。
ctx_om_fuseki_reset() {
  ctx_confirm "将停止 Fuseki 并删除其数据卷 data-fuseki-0（RDF 派生数据，之后由 make cloud-om-post-upgrade 重建）。"
  ctx_kubectl scale sts fuseki --replicas=0
  ctx_kubectl wait --for=delete pod/fuseki-0 --timeout=300s || true
  ctx_kubectl delete pvc data-fuseki-0 --ignore-not-found
  ctx_log "已删除 Fuseki 数据卷；make cloud-deploy 会恢复副本并新建数据卷"
}

ctx_om_backup_main() {
  local action=${1:-}
  case $action in
    backup) ctx_load_config; ctx_om_backup ;;
    restore)
      [[ -n ${2:-} ]] || ctx_die "$CTX_EXIT_CONFIG" "用法：tools/cloud/om_backup.sh restore <备份目录>"
      ctx_load_config; ctx_om_restore "$2" ;;
    fuseki-reset) ctx_load_config; ctx_om_fuseki_reset ;;
    *) ctx_die "$CTX_EXIT_CONFIG" "用法：tools/cloud/om_backup.sh <backup|restore <备份目录>|fuseki-reset>" ;;
  esac
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
  set -euo pipefail
  ctx_om_backup_main "$@"
fi

#!/usr/bin/env bash
# 冒烟测试：Fuseki 就绪，openmetadata 数据集存在（031：OM 发布镜像不保证带 wget，改由集群内 curl 探测）
set -euo pipefail
source "$(dirname "$0")/../../smoke-lib.sh"
kubectl -n contexture rollout status statefulset/fuseki --timeout=300s
curl_in http://fuseki:3030/\$/ping >/dev/null && echo "fuseki OK"
curl_in -o /dev/null -w '%{http_code}' "http://fuseki:3030/openmetadata/query?query=ASK%7B%7D" | grep -qE '^(200|401)$' \
  && echo "fuseki 数据集 openmetadata OK"

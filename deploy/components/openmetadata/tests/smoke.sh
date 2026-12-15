#!/usr/bin/env bash
# 冒烟测试：OM 健康检查通过，搜索与 RDF 已连接；005：OM 的 pipeline service client 已启用并能连通 Airflow 3.3.2；
# 031 FR-012：服务端与 managed-apis 版本一致（OM_VERSION，默认 2.1.1；服务端要求采集端主次版本一致）
set -euo pipefail
source "$(dirname "$0")/../../smoke-lib.sh"
NS=contexture
OM_VERSION=${OM_VERSION:-2.1.1}
kubectl -n $NS rollout status deployment/openmetadata --timeout=900s
curl_in http://openmetadata:8586/healthcheck | grep -q '"healthy":true' && echo "openmetadata OK"
curl_in http://openmetadata:8585/api/v1/system/version | grep -q "\"version\":\"$OM_VERSION" \
  && echo "openmetadata 版本 $OM_VERSION OK"

enabled=$(kubectl -n $NS exec deployment/openmetadata -c openmetadata -- sh -c 'echo "$PIPELINE_SERVICE_CLIENT_ENABLED"')
[[ ${enabled//\"/} == true ]] || { echo "PIPELINE_SERVICE_CLIENT_ENABLED=$enabled"; exit 1; }
# OM 的 AirflowRESTClient 使用的版本探测接口（AirflowRESTClient.java:195-201）；OM 镜像无 curl，用 JDK 自带工具不便，改用 bash /dev/tcp。
# 031：2.1.1 的 managed-apis 对 health-auth 要求认证（routes/health_auth.py requires_access_decorator），与 OM 一样用容器内
# AIRFLOW_USERNAME / AIRFLOW_PASSWORD 做 Basic 认证；凭证只在容器内使用，不输出
kubectl -n $NS exec deployment/openmetadata -c openmetadata -- bash -c \
  'a=$(printf "%s:%s" "$AIRFLOW_USERNAME" "$AIRFLOW_PASSWORD" | base64 -w0); exec 3<>/dev/tcp/airflow-api-server/8080
   printf "GET /pluginsv2/api/v2/openmetadata/health-auth HTTP/1.0\r\nHost: airflow-api-server\r\nAuthorization: Basic %s\r\n\r\n" "$a" >&3; cat <&3' \
  | grep -q "\"status\": *\"healthy\", *\"version\": *\"$OM_VERSION" && echo "openmetadata → airflow（managed-apis $OM_VERSION）OK"

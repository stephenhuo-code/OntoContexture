#!/usr/bin/env bash
# 云端集群 Secret（030 FR-003、FR-010、research R14）：沿用 tools/up.sh 的名称与键，已存在的不覆盖（避免密码变化导致数据不可读）；
# 镜像仓库凭证每次按 .env.cloud 刷新。开发机无 Python，全部用 bash + openssl 生成。
# 自带 Keycloak 的管理员密码由 Keycloak Chart 自行生成并保留（keycloak-keycloak-admin，helm.sh/resource-policy: keep）。
# 用法：source common.sh; source secrets.sh; ctx_ensure_secrets

ctx_rand() { openssl rand -hex "${1:-16}"; }
# Fernet 密钥：32 字节随机数的 urlsafe base64
ctx_fernet_key() { openssl rand -base64 32 | tr '+/' '-_'; }

# 已存在则跳过：ctx_secret_ensure <namespace> <名称> <create secret 的其余参数...>
ctx_secret_ensure() {
  local ns=$1 name=$2; shift 2
  ctx_kubectl -n "$ns" get secret "$name" >/dev/null 2>&1 && return 0
  ctx_kubectl -n "$ns" create secret "$@" >/dev/null
}

# 每次按最新值覆盖：ctx_secret_apply <namespace> <create secret 的参数...>
ctx_secret_apply() {
  local ns=$1; shift
  ctx_kubectl -n "$ns" create secret "$@" --dry-run=client -o yaml | ctx_kubectl -n "$ns" apply -f - >/dev/null
}

ctx_secret_value() {  # ctx_secret_value <namespace> <名称> <键>
  ctx_kubectl -n "$1" get secret "$2" -o jsonpath="{.data.$3}" | base64 -d
}

# 007：Omnigent server 的数据库与 runner 令牌密钥；runner 环境（Secret omnigent-creds，托管沙箱注入为环境变量）
# Omnigent 镜像标签：与部署（values/cloud.yaml.gotmpl）一致，默认取 UPSTREAM.yaml 锁定的版本
ctx_omnigent_tag() {
  if [[ -n ${CTX_CLOUD_OMNIGENT_TAG:-} ]]; then echo "$CTX_CLOUD_OMNIGENT_TAG"; return; fi
  awk '/^image_version:/{print $2}' "$CTX_REPO_ROOT/third_party/omnigent/UPSTREAM.yaml"
}

ctx_omnigent_secrets() {  # ctx_omnigent_secrets <平台 namespace>
  local ns=$1 svc="svc.cluster.local"
  ctx_secret_ensure "$ns" omnigent-runner-token generic omnigent-runner-token --from-literal=secret="$(ctx_rand 32)"
  ctx_secret_apply "$ns" generic omnigent-db \
    --from-literal=url="postgresql+psycopg://omnigent:$(ctx_secret_value "$ns" pg-omnigent password)@pg-rw.$ns.$svc:5432/omnigent"
  ctx_secret_apply omnigent-sandboxes generic omnigent-creds \
    --from-literal=OMNIGENT_RUNNER_ENV_PASSTHROUGH="$OMNIGENT_RUNNER_PASSTHROUGH" \
    --from-literal=HARNESS_OPENAI_AGENTS_USE_RESPONSES=false \
    --from-literal=CTX_GATEWAY_URL="http://ai-gateway.$ns.$svc:8080" \
    --from-literal=CTX_GATEWAY_LLM_URL="http://ai-gateway.$ns.$svc:8080/v1" \
    --from-literal=CTX_GATEWAY_LLM_KEY="$(ctx_secret_value "$ns" agent-llm-key key)" \
    --from-literal=CTX_SUBJECT_TOKEN_URL="http://contexture-bff.$ns.$svc:8081/bff/internal/v1/agent-subject-token" \
    --from-literal=CTX_TOKEN_URL="http://keycloak-keycloak.$ns.$svc:8080/realms/digital-workforce/protocol/openid-connect/token" \
    --from-literal=CTX_AGENT_CLIENT_ID=contexture-agent-default \
    --from-literal=CTX_AGENT_CLIENT_SECRET="$(ctx_secret_value "$ns" agent-oidc client-secret)"
}

# runner 进程只接收这些环境变量（Agent 定义中的 ${VAR} 与 MCP 委托请求头提供器所需，E3 / E5）
OMNIGENT_RUNNER_PASSTHROUGH=HARNESS_OPENAI_AGENTS_USE_RESPONSES,CTX_GATEWAY_URL,CTX_GATEWAY_LLM_URL,CTX_GATEWAY_LLM_KEY,CTX_SUBJECT_TOKEN_URL,CTX_TOKEN_URL,CTX_AGENT_CLIENT_ID,CTX_AGENT_CLIENT_SECRET

ctx_ensure_secrets() {
  local ns=$CTX_CLOUD_NAMESPACE db registry_host
  # mock-sources：ci-toolbox 在其中创建 cloud-mock-data 所需的授权，须先于 helmfile 同步存在（T052 实测）
  for n in "$ns" contexture-ci contexture-build mock-sources omnigent-sandboxes; do
    ctx_kubectl get namespace "$n" >/dev/null 2>&1 || ctx_kubectl create namespace "$n" >/dev/null
  done
  # 007：Omnigent runner 的沙箱命名空间按受限 Pod 安全级别执行（E3）
  ctx_kubectl label namespace omnigent-sandboxes --overwrite app.kubernetes.io/part-of=contexture \
    pod-security.kubernetes.io/enforce=restricted pod-security.kubernetes.io/enforce-version=latest \
    pod-security.kubernetes.io/warn=restricted pod-security.kubernetes.io/audit=restricted >/dev/null

  for db in openmetadata langfuse airflow bff keycloak omnigent; do
    ctx_secret_ensure "$ns" "pg-$db" generic "pg-$db" --type=kubernetes.io/basic-auth \
      --from-literal=username="$db" --from-literal=password="$(ctx_rand)"
  done
  # 自带 Keycloak：客户端密钥由部署生成并导入 Keycloak（本地由 .env.local 提供）
  ctx_secret_ensure "$ns" bff-oidc generic bff-oidc --from-literal=client-secret="$(ctx_rand)"
  # 007：默认 Agent 客户端密钥（Keycloak 导入与 Omnigent runner 共用）
  ctx_secret_ensure "$ns" agent-oidc generic agent-oidc --from-literal=client-id=contexture-agent-default \
    --from-literal=client-secret="$(ctx_rand)"
  ctx_secret_ensure "$ns" om-oidc generic om-oidc --from-literal=client-id=contexture-openmetadata \
    --from-literal=client-secret="$(ctx_rand)"
  # 工具与 e2e 的导入服务账号：Keycloak 导入时创建（keycloak Chart 的 import.provisionerSecret），本地由负责人手工创建
  ctx_secret_ensure "$ns" keycloak-provisioner generic keycloak-provisioner \
    --from-literal=client-id=contexture-provisioner --from-literal=client-secret="$(ctx_rand)"
  ctx_secret_ensure "$ns" om-secrets generic om-secrets --from-literal=fernet-key="$(ctx_fernet_key)" \
    --from-literal=airflow-password="$(ctx_rand 12)"
  ctx_secret_ensure "$ns" fuseki-auth generic fuseki-auth --from-literal=admin-password="$(ctx_rand 12)" \
    --from-literal=openmetadata-password="$(ctx_rand 12)"
  ctx_secret_ensure "$ns" doris-root generic doris-root --from-literal=username=root --from-literal=password="$(ctx_rand 12)"
  ctx_secret_ensure "$ns" doris-reader generic doris-reader --from-literal=username=ctx_reader \
    --from-literal=password="$(ctx_rand 12)"
  ctx_secret_ensure "$ns" langfuse-secrets generic langfuse-secrets --from-literal=salt="$(ctx_rand)" \
    --from-literal=encryption-key="$(ctx_rand 32)" --from-literal=nextauth-secret="$(ctx_rand 32)"
  ctx_secret_ensure "$ns" langfuse-init generic langfuse-init --from-literal=public-key="pk-lf-$(ctx_rand 12)" \
    --from-literal=secret-key="sk-lf-$(ctx_rand)" --from-literal=admin-password="$(ctx_rand 12)"
  ctx_secret_ensure "$ns" langfuse-clickhouse generic langfuse-clickhouse --from-literal=password="$(ctx_rand)"
  ctx_secret_ensure "$ns" airflow-secrets generic airflow-secrets --from-literal=fernet-key="$(ctx_fernet_key)" \
    --from-literal=api-secret-key="$(ctx_rand)" --from-literal=jwt-secret="$(ctx_rand 32)"

  # 由上面的 Secret 派生，每次刷新
  local lf_pk lf_sk
  lf_pk=$(ctx_secret_value "$ns" langfuse-init public-key)
  lf_sk=$(ctx_secret_value "$ns" langfuse-init secret-key)
  ctx_secret_apply "$ns" generic otel-langfuse --from-literal=auth="$(printf '%s:%s' "$lf_pk" "$lf_sk" | base64 -w0)"
  ctx_secret_apply "$ns" generic airflow-metadata \
    --from-literal=connection="postgresql://airflow:$(ctx_secret_value "$ns" pg-airflow password)@pg-rw:5432/airflow?sslmode=disable"
  # 007：默认 Agent 访问网关模型入口的虚拟 key（网关与 Omnigent runner 共用）
  ctx_secret_ensure "$ns" agent-llm-key generic agent-llm-key --from-literal=key="$(ctx_rand)"
  ctx_secret_apply "$ns" generic ai-gateway-model --from-literal=host="${MODEL_HOST:-api.deepseek.com:443}" \
    --from-literal=model="${MODEL_NAME:-deepseek-chat}" --from-literal=api-key="${MODEL_API_KEY:-unset}"

  # bff：挂载为文件（CTX_SECRETS_DIR）；OM 机器人令牌由 cloud-seed 写入
  ctx_secret_ensure "$ns" bff-secrets generic bff-secrets --from-literal=ctx_om_token=""
  local patch
  patch=$(jq -cn --arg cs "$(ctx_secret_value "$ns" bff-oidc client-secret)" \
    --arg db "postgresql+asyncpg://bff:$(ctx_secret_value "$ns" pg-bff password)@pg-rw:5432/bff" \
    '{stringData: {ctx_client_secret: $cs, ctx_database_url: $db}}')
  ctx_kubectl -n "$ns" patch secret bff-secrets --type merge -p "$patch" >/dev/null

  # 工具箱（contexture-ci）运行 seed / e2e / mockfactory 所需的端点与凭证，以环境变量注入（不上传任何凭证文件，R12）
  ctx_secret_apply contexture-ci generic toolbox-env \
    --from-literal=KEYCLOAK_URL="https://sso.${CTX_CLOUD_DOMAIN:-}" \
    --from-literal=KEYCLOAK_REALM=digital-workforce \
    --from-literal=KEYCLOAK_PROVISIONER_CLIENT_ID=contexture-provisioner \
    --from-literal=KEYCLOAK_PROVISIONER_CLIENT_SECRET="$(ctx_secret_value "$ns" keycloak-provisioner client-secret)" \
    --from-literal=CONTEXTURE_BFF_CLIENT_SECRET="$(ctx_secret_value "$ns" bff-oidc client-secret)" \
    --from-literal=CTX_E2E_BASE_URL="https://${CTX_CLOUD_DOMAIN:-}" \
    --from-literal=CTX_CLOUD_NAMESPACE="$ns" \
    --from-literal=CONTEXTURE_AGENT_CLIENT_SECRET="$(ctx_secret_value "$ns" agent-oidc client-secret)" \
    --from-literal=CTX_AGENT_LLM_KEY="$(ctx_secret_value "$ns" agent-llm-key key)" \
    --from-literal=CTX_TENANT_ID=local \
    --from-literal=CTX_OMNIGENT_SERVER_IMAGE="${CTX_CLOUD_REGISTRY}/omnigent-server:$(ctx_omnigent_tag)"

  ctx_omnigent_secrets "$ns"

  # 镜像仓库：拉取用只读令牌（平台、工具箱与 Omnigent runner），推送用读写令牌（集群内构建）；每次刷新
  registry_host=${CTX_CLOUD_REGISTRY%%/*}
  for n in "$ns" contexture-ci omnigent-sandboxes; do
    ctx_secret_apply "$n" docker-registry docr-pull --docker-server="$registry_host" \
      --docker-username=contexture --docker-password="$CTX_CLOUD_REGISTRY_READ_TOKEN"
  done
  if [[ -n ${CTX_CLOUD_REGISTRY_WRITE_TOKEN:-} ]]; then
    ctx_secret_apply contexture-build docker-registry docr-push --docker-server="$registry_host" \
      --docker-username=contexture --docker-password="$CTX_CLOUD_REGISTRY_WRITE_TOKEN"
  fi
}

#!/usr/bin/env bash
# 部署 007 实验环境（T008）。用法：up.sh [server 镜像] [host 镜像]；默认使用上游官方 v0.24.0 镜像（按摘要）。
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
K="kubectl --kubeconfig ${CTX_CLOUD_KUBECONFIG:-$HOME/.kube/doks.yaml}"
SERVER_IMAGE=${1:-ghcr.io/omnigent-ai/omnigent-server-kubernetes:v0.24.0@sha256:049e19fb357455b7e8fce4a561b63ea1eaabf1245972cc2c4969100c07ebbd9c}
HOST_IMAGE=${2:-ghcr.io/omnigent-ai/omnigent-host:v0.24.0@sha256:f068dc74b993cbe0e952e241908df075f51c74f2d4c91d4ae8fe12cc88f8ec0a}
ISSUER=https://sso.ctx.stephenwebsite.net/realms/digital-workforce

sed -e "s#__SERVER_IMAGE__#$SERVER_IMAGE#" -e "s#__HOST_IMAGE__#$HOST_IMAGE#" -e "s#__ISSUER__#$ISSUER#" \
  "$HERE/manifests.yaml" > "$HERE/tmp.rendered.yaml"
# 先建全部对象（Pod 等待 Secret / ConfigMap），再建 Secret / ConfigMap（不落盘、不回显）
$K apply -f "$HERE/tmp.rendered.yaml"
if ! $K -n agent-spike get secret spike-db >/dev/null 2>&1; then
  pw=$(head -c 24 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 24)
  $K -n agent-spike create secret generic spike-db --from-literal=password="$pw" \
    --from-literal=url="postgresql+psycopg://omnigent:$pw@spike-postgres:5432/omnigent" \
    --from-literal=runner-secret="$(head -c 48 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 48)" >/dev/null
fi
# runner 凭证（envFrom）：实验阶段无模型 key（负责人 2026-12-03 决定先不用模型），只放占位
# Agent 定义中的 ${VAR} 在 server（创建会话时校验）与 runner（运行时解析，取自本 Secret）两处解析（E5 实测）
$K -n agent-spike-sandboxes create secret generic omnigent-creds \
  --from-literal=CTX_MODEL_NAME=no-model --from-literal=CTX_GATEWAY_LLM_KEY=${CTX_SPIKE_LLM_KEY:-no-model-key} --from-literal=HARNESS_OPENAI_AGENTS_USE_RESPONSES=false \
  --from-literal=CTX_GATEWAY_LLM_URL=${CTX_SPIKE_LLM_URL:-http://ai-gateway.contexture.svc.cluster.local:8080/v1} \
  --from-literal=CTX_GATEWAY_MCP_URL=http://ai-gateway.contexture.svc.cluster.local:8080/mcp \
  --from-literal=OMNIGENT_RUNNER_ENV_PASSTHROUGH=HARNESS_OPENAI_AGENTS_USE_RESPONSES,CTX_MODEL_NAME,CTX_GATEWAY_LLM_KEY,CTX_GATEWAY_LLM_URL,CTX_GATEWAY_MCP_URL,CTX_SUBJECT_TOKEN_URL,CTX_TOKEN_URL,CTX_AGENT_CLIENT_ID,CTX_AGENT_CLIENT_SECRET \
  --from-literal=CTX_SUBJECT_TOKEN_URL=http://spike-bff-stub.agent-spike.svc.cluster.local:8000/bff/internal/v1/agent-subject-token \
  --from-literal=CTX_TOKEN_URL=http://keycloak-keycloak.contexture.svc.cluster.local:8080/realms/digital-workforce/protocol/openid-connect/token \
  --from-literal=CTX_AGENT_CLIENT_ID=spike-007-agent \
  --from-literal=CTX_AGENT_CLIENT_SECRET="$($K -n agent-spike get secret spike-test -o jsonpath='{.data.AGENT_SECRET}' 2>/dev/null | base64 -d)" \
  --dry-run=client -o yaml | $K apply -f - >/dev/null
# 镜像拉取凭证复用 contexture 命名空间的 docr-pull（只在集群内复制，不经开发机输出）
$K -n contexture get secret docr-pull -o json |
  jq 'del(.metadata.namespace,.metadata.resourceVersion,.metadata.uid,.metadata.creationTimestamp,.metadata.managedFields,.metadata.ownerReferences,.metadata.annotations,.metadata.labels)' |
  $K -n agent-spike apply -f - >/dev/null
$K -n contexture get secret docr-pull -o json |
  jq 'del(.metadata.namespace,.metadata.resourceVersion,.metadata.uid,.metadata.creationTimestamp,.metadata.managedFields,.metadata.ownerReferences,.metadata.annotations,.metadata.labels)' |
  $K -n agent-spike-sandboxes apply -f - >/dev/null
$K -n agent-spike create configmap spike-proto --from-file="$HERE/proto/ctx_spike_launcher.py" --from-file="$HERE/proto/bff_stub.py" --dry-run=client -o yaml | $K apply -f -
$K -n agent-spike create configmap spike-agents --from-file="$HERE/agents/genius.yaml" --dry-run=client -o yaml | $K apply -f -
rm -f "$HERE/tmp.rendered.yaml"
$K -n agent-spike rollout restart deploy/omnigent >/dev/null 2>&1 || true
$K -n agent-spike rollout status deploy/spike-postgres --timeout=300s
$K -n agent-spike rollout status deploy/omnigent --timeout=600s

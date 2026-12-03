#!/usr/bin/env bash
# 实验用 Keycloak 客户端（T009 / T011）：在 Keycloak Pod 内用 kcadm 创建，管理员凭证不出 Pod。T017 删除。
#   spike-007-tester         机密、允许密码模式：为 engineer1 / admin1 取令牌（含 contexture-omnigent、contexture-agent-default 受众）
#   spike-007-agent          机密、service account、标准令牌交换：模拟 contexture-agent-default，换出受众 contexture-ai-gateway 的委托令牌
# 客户端密钥在开发机随机生成，经 exec 环境变量传入，并写入 agent-spike/spike-test Secret 供实验脚本使用；不回显。
set -euo pipefail
K="kubectl --kubeconfig ${CTX_CLOUD_KUBECONFIG:-$HOME/.kube/doks.yaml}"
action=${1:-create}
gen() { head -c 32 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 32; }
if [[ $action == create ]]; then
  t=$(gen); a=$(gen)
  $K -n contexture exec -i deploy/keycloak-keycloak -- env T="$t" A="$a" sh -s <<'IN'
set -e
kc=/opt/keycloak/bin/kcadm.sh
$kc config credentials --server http://localhost:8080 --realm master --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD" --config /tmp/kcadm.config >/dev/null
r=digital-workforce
c() { $kc "$@" --config /tmp/kcadm.config; }
for id in $(c get clients -r $r -q clientId=spike-007-tester --fields id --format csv --noquotes) $(c get clients -r $r -q clientId=spike-007-agent --fields id --format csv --noquotes); do c delete clients/$id -r $r; done
c create clients -r $r -s clientId=spike-007-tester -s publicClient=false -s secret="$T" -s directAccessGrantsEnabled=true -s standardFlowEnabled=false -s serviceAccountsEnabled=false \
  -s 'protocolMappers=[{"name":"aud-omnigent","protocol":"openid-connect","protocolMapper":"oidc-audience-mapper","config":{"included.custom.audience":"contexture-omnigent","access.token.claim":"true","id.token.claim":"false"}},{"name":"aud-agent","protocol":"openid-connect","protocolMapper":"oidc-audience-mapper","config":{"included.custom.audience":"spike-007-agent","access.token.claim":"true","id.token.claim":"false"}}]' >/dev/null
c create clients -r $r -s clientId=spike-007-agent -s publicClient=false -s secret="$A" -s directAccessGrantsEnabled=false -s standardFlowEnabled=false -s serviceAccountsEnabled=true \
  -s 'attributes={"standard.token.exchange.enabled":"true"}' \
  -s 'protocolMappers=[{"name":"aud-gateway","protocol":"openid-connect","protocolMapper":"oidc-audience-mapper","config":{"included.custom.audience":"contexture-ai-gateway","access.token.claim":"true","id.token.claim":"false"}}]' >/dev/null
rm -f /tmp/kcadm.config
echo "spike clients created"
IN
  $K -n agent-spike create secret generic spike-test --from-literal=TESTER_SECRET="$t" --from-literal=AGENT_SECRET="$a" \
    --dry-run=client -o yaml | $K apply -f - >/dev/null
else
  $K -n contexture exec -i deploy/keycloak-keycloak -- sh -s <<'IN'
set -e
kc=/opt/keycloak/bin/kcadm.sh
$kc config credentials --server http://localhost:8080 --realm master --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD" --config /tmp/kcadm.config >/dev/null
r=digital-workforce
c() { $kc "$@" --config /tmp/kcadm.config; }
for n in spike-007-tester spike-007-agent; do for id in $(c get clients -r $r -q clientId=$n --fields id --format csv --noquotes); do c delete clients/$id -r $r; echo "deleted $n"; done; done
rm -f /tmp/kcadm.config
IN
fi

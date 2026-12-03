#!/usr/bin/env bash
# 007：本地 kind 脚本（tools/up.sh、tools/keycloak_import.sh）中新增的 Agent 密钥与测试环境叠加。
# 以 PATH 上的桩命令运行真实脚本，记录调用；仓库根目录已有 .env.local 时不运行（不碰真实凭证）。
# shellcheck disable=SC2016

local_env_guard() {
  if [[ -e $REPO_ROOT/.env.local ]]; then
    echo "跳过：仓库根目录已有 .env.local（不覆盖真实凭证）"; return 1
  fi
  cat > "$REPO_ROOT/.env.local" <<'ENV'
KEYCLOAK_URL=https://sso.example.test
KEYCLOAK_REALM=digital-workforce
KEYCLOAK_PROVISIONER_CLIENT_ID=provisioner
KEYCLOAK_PROVISIONER_CLIENT_SECRET=provisioner-secret
CONTEXTURE_BFF_CLIENT_SECRET=bff-secret
CONTEXTURE_OM_CLIENT_SECRET=om-secret
CONTEXTURE_AGENT_CLIENT_SECRET=agent-secret
ENV
  trap 'rm -f "$REPO_ROOT/.env.local"' EXIT
}

make_stubs() {  # make_stubs <目录>：kind / kubectl / docker / helmfile / uv / curl 桩
  local bin=$1
  mkdir -p "$bin"
  cat > "$bin/stub" <<'STUB'
#!/usr/bin/env bash
name=$(basename "$0")
printf '%s %s%s\n' "$name" "$*" "${CTX_AGENT_TESTENV:+ [testenv]}" >> "$STUB_LOG"
case "$name $*" in
  "kind get clusters"*) echo contexture ;;
  "docker run"*getent*) echo "172.17.0.1 STREAM host.docker.internal" ;;
  "docker exec"*) echo "-----BEGIN CERTIFICATE-----" ;;
  kubectl*"get secret "*" -o jsonpath"*) printf '%s' "$(printf pw | base64)" ;;
  kubectl*"get secret "*) exit 1 ;;   # 让 ensure 走创建分支
  kubectl*"create secret"*"--dry-run"*) echo "kind: Secret" ;;
  kubectl*"apply -f -"*) cat >/dev/null ;;
  kubectl*"jsonpath={.status.phase}"*) echo Succeeded ;;
  *) ;;
esac
exit 0
STUB
  chmod +x "$bin/stub"
  local c
  for c in kind kubectl docker helmfile uv curl; do ln -sf stub "$bin/$c"; done
}

test_up_creates_agent_secrets_and_layers_testenv() {
  local_env_guard || return 0
  stub_log_init
  local bin; bin=$(tmpdir)/bin; make_stubs "$bin"
  PATH="$bin:$PATH" CTX_OFFLINE_DIST= bash "$REPO_ROOT/tools/up.sh" up local >/dev/null 2>&1 || true
  local c; c=$(stub_calls)
  assert_contains "$c" "kubectl -n contexture create secret generic pg-omnigent"
  assert_contains "$c" "create secret generic agent-oidc --from-literal=client-id=contexture-agent-default"
  assert_contains "$c" "create secret generic agent-llm-key"
  assert_contains "$c" "kubectl -n mock-sources get statefulset mock-mes"
  grep -q "^helmfile .*sync.*\[testenv\]$" <<< "$c" || fail "模拟源系统存在时 helmfile 应带 CTX_AGENT_TESTENV=1"
}

test_keycloak_import_passes_agent_client_secret() {
  local_env_guard || return 0
  stub_log_init
  local bin; bin=$(tmpdir)/bin; make_stubs "$bin"
  PATH="$bin:$PATH" bash "$REPO_ROOT/tools/keycloak_import.sh" >/dev/null 2>&1 || true
  local cli; cli=$(grep "keycloak-config-cli" "$STUB_LOG" || true)
  assert_contains "$cli" "-e CONTEXTURE_AGENT_CLIENT_SECRET"
  assert_contains "$cli" "-e CONTEXTURE_OM_CLIENT_SECRET"
}

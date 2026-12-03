#!/usr/bin/env bash
# 云端命令公共库（030）：读取并校验 .env.cloud，所有集群操作固定到配置中的 kubeconfig / 上下文 / namespace，
# 不读写 kubeconfig 的当前上下文（FR-001a、FR-002、FR-004、FR-005）。约定见 specs/030-doks-deploy/contracts/。
# 用法：source tools/cloud/common.sh; ctx_load_config

CTX_REPO_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
CTX_LOG_DIR="$HOME/.cache/contexture/logs"   # 持久卷，开发机重建后仍在（R18）
# 优先使用 cloud-tools 按 tools.lock 安装的工具（持久卷 ~/.local/bin），不依赖用户 shell 的 PATH 顺序（T083 实测：曾用到系统 jq 1.6）
case ":$PATH:" in ":$HOME/.local/bin:"*) ;; *) PATH="$HOME/.local/bin:$PATH" ;; esac
export PATH

# 退出码（contracts/cloud-commands.md）
# 可重复加载（脚本之间互相 source）：对只读变量再次 readonly 在非交互 bash 中是致命错误
if [[ -z ${CTX_EXIT_FAILED:-} ]]; then readonly CTX_EXIT_FAILED=1 CTX_EXIT_CONFIG=2 CTX_EXIT_UNCONFIRMED=3 CTX_EXIT_TIMEOUT=4; fi

CTX_CONFIG_KEYS=(CTX_CLOUD_KUBECONFIG CTX_CLOUD_CONTEXT CTX_CLOUD_NAMESPACE CTX_CLOUD_NODE_LABEL CTX_CLOUD_NODE_POOL
  CTX_CLOUD_STORAGE_CLASS CTX_CLOUD_DOMAIN CTX_CLOUD_ACME_EMAIL CTX_CLOUD_ACME_SERVER CTX_CLOUD_REGISTRY
  CTX_CLOUD_REGISTRY_READ_TOKEN CTX_CLOUD_REGISTRY_WRITE_TOKEN CTX_CLOUD_POOL_DRIVER CTX_CLOUD_POOL_CLUSTER CTX_CLOUD_POOL_MAX)
CTX_REQUIRED_KEYS=(CTX_CLOUD_KUBECONFIG CTX_CLOUD_CONTEXT CTX_CLOUD_NODE_LABEL CTX_CLOUD_NODE_POOL
  CTX_CLOUD_STORAGE_CLASS CTX_CLOUD_DOMAIN CTX_CLOUD_ACME_EMAIL CTX_CLOUD_REGISTRY CTX_CLOUD_REGISTRY_READ_TOKEN)

ctx_log() { printf '\n==> %s\n' "$*"; }
ctx_die() {  # ctx_die <退出码> <消息>
  local code=$1; shift
  printf '错误：%s\n' "$*" >&2
  exit "$code"
}

# 读取并校验配置；出错时以退出码 2 退出，且不回显任何令牌值
ctx_load_config() {
  local file=${1:-${CTX_CLOUD_ENV_FILE:-$CTX_REPO_ROOT/.env.cloud}}
  [[ -f $file ]] || ctx_die "$CTX_EXIT_CONFIG" "找不到 $file；请从 .env.cloud.example 复制并填写"
  local key
  for key in "${CTX_CONFIG_KEYS[@]}" MODEL_HOST MODEL_NAME MODEL_API_KEY; do unset "$key"; done
  set -a
  # shellcheck disable=SC1090
  source "$file"
  set +a
  CTX_CLOUD_NAMESPACE=${CTX_CLOUD_NAMESPACE:-contexture}
  CTX_CLOUD_ACME_SERVER=${CTX_CLOUD_ACME_SERVER:-production}
  export CTX_CLOUD_NAMESPACE CTX_CLOUD_ACME_SERVER

  for key in "${CTX_REQUIRED_KEYS[@]}"; do
    [[ -n ${!key:-} ]] || ctx_die "$CTX_EXIT_CONFIG" "$file 缺少必填项 $key"
  done
  [[ -f $CTX_CLOUD_KUBECONFIG ]] || ctx_die "$CTX_EXIT_CONFIG" "CTX_CLOUD_KUBECONFIG 指向的文件不存在：$CTX_CLOUD_KUBECONFIG"
  [[ $(stat -c %a "$CTX_CLOUD_KUBECONFIG") == 600 ]] ||
    ctx_die "$CTX_EXIT_CONFIG" "kubeconfig 权限必须为 600：chmod 600 $CTX_CLOUD_KUBECONFIG"
  ctx_valid_domain "$CTX_CLOUD_DOMAIN" ||
    ctx_die "$CTX_EXIT_CONFIG" "CTX_CLOUD_DOMAIN 不是可用的公网域名：$CTX_CLOUD_DOMAIN"
  [[ $CTX_CLOUD_ACME_SERVER == staging || $CTX_CLOUD_ACME_SERVER == production ]] ||
    ctx_die "$CTX_EXIT_CONFIG" "CTX_CLOUD_ACME_SERVER 只能是 staging 或 production"
  [[ $CTX_CLOUD_ACME_EMAIL == *@*.* ]] || ctx_die "$CTX_EXIT_CONFIG" "CTX_CLOUD_ACME_EMAIL 格式不对"
  [[ $CTX_CLOUD_NAMESPACE =~ ^[a-z0-9]([-a-z0-9]*[a-z0-9])?$ ]] ||
    ctx_die "$CTX_EXIT_CONFIG" "CTX_CLOUD_NAMESPACE 不符合 DNS-1123：$CTX_CLOUD_NAMESPACE"
  ctx_pool_load_config
  kubectl --kubeconfig "$CTX_CLOUD_KUBECONFIG" config get-contexts -o name 2>/dev/null | grep -qx "$CTX_CLOUD_CONTEXT" ||
    ctx_die "$CTX_EXIT_CONFIG" "kubeconfig 中没有上下文 $CTX_CLOUD_CONTEXT"
  kubectl --kubeconfig "$CTX_CLOUD_KUBECONFIG" --context "$CTX_CLOUD_CONTEXT" get --raw /version >/dev/null 2>&1 ||
    ctx_die "$CTX_EXIT_CONFIG" "无法访问集群（上下文 $CTX_CLOUD_CONTEXT）；kubeconfig 令牌可能已过期"
  mkdir -p "$CTX_LOG_DIR"
}

# ---------- 节点池驱动（030 修订 R1，FR-039～FR-042、research R20） ----------
# 云厂商专用的节点池调用只放在 tools/cloud/pool/<驱动>.sh；未配置驱动时以下为空实现，启停行为与修订前一致。
ctx_pool_open() { :; }          # 开放弹性池：自动扩缩 0～CTX_CLOUD_POOL_MAX
ctx_pool_close() { :; }         # 关闭弹性池：自动扩缩上限 0，并删除（先排空）弹性池中剩余的节点
ctx_pool_max() { echo ""; }     # 当前自动扩缩上限
ctx_pool_enabled() { [[ -n ${CTX_CLOUD_POOL_DRIVER:-} ]]; }

ctx_pool_load_config() {
  CTX_CLOUD_POOL_MAX=${CTX_CLOUD_POOL_MAX:-6}
  export CTX_CLOUD_POOL_MAX
  [[ $CTX_CLOUD_POOL_MAX =~ ^[1-9][0-9]*$ ]] || ctx_die "$CTX_EXIT_CONFIG" "CTX_CLOUD_POOL_MAX 必须是正整数：$CTX_CLOUD_POOL_MAX"
  ctx_pool_enabled || return 0
  local driver=$CTX_CLOUD_POOL_REPO_DIR/$CTX_CLOUD_POOL_DRIVER.sh
  [[ $CTX_CLOUD_POOL_DRIVER =~ ^[a-z0-9-]+$ && -f $driver ]] ||
    ctx_die "$CTX_EXIT_CONFIG" "CTX_CLOUD_POOL_DRIVER 不支持：$CTX_CLOUD_POOL_DRIVER（可选：$(cd "$CTX_CLOUD_POOL_REPO_DIR" && ls ./*.sh | sed 's#^./##; s#\.sh$##' | paste -sd' ')）"
  [[ -n ${CTX_CLOUD_POOL_CLUSTER:-} ]] || ctx_die "$CTX_EXIT_CONFIG" "配置了 CTX_CLOUD_POOL_DRIVER 时必须填写 CTX_CLOUD_POOL_CLUSTER"
  # shellcheck disable=SC1090
  source "$driver"
}
CTX_CLOUD_POOL_REPO_DIR=$CTX_REPO_ROOT/tools/cloud/pool

# 弹性池已关闭（环境已停止）时，需要在弹性池上运行 Pod 的命令立即拒绝，不留下等待调度的 Pod（FR-042）
ctx_require_pool_open() {
  ctx_pool_enabled || return 0
  local max
  max=$(ctx_pool_max) || ctx_die "$CTX_EXIT_CONFIG" "无法读取弹性池 ${CTX_CLOUD_NODE_POOL:-} 的自动扩缩上限（检查节点池驱动的云账号登录与 CTX_CLOUD_POOL_CLUSTER）"
  [[ $max != 0 ]] || ctx_die "$CTX_EXIT_CONFIG" "弹性池已关闭（云端环境已停止）：先执行 make cloud-start"
}

ctx_valid_domain() {
  local domain=$1
  [[ $domain =~ ^([a-z0-9]([-a-z0-9]*[a-z0-9])?\.)+[a-z]{2,}$ ]] || return 1
  case $domain in
    localhost | *.localhost | *.nip.io | *.sslip.io | *.local | *.internal) return 1 ;;
  esac
}

# 固定上下文的命令封装：调用方传入的 -n 写在后面，会覆盖默认 namespace
ctx_kubectl() {
  kubectl --kubeconfig "$CTX_CLOUD_KUBECONFIG" --context "$CTX_CLOUD_CONTEXT" --namespace "$CTX_CLOUD_NAMESPACE" "$@"
}
ctx_helm() {
  helm --kubeconfig "$CTX_CLOUD_KUBECONFIG" --kube-context "$CTX_CLOUD_CONTEXT" --namespace "$CTX_CLOUD_NAMESPACE" "$@"
}
# helmfile 不传 --namespace：各 release 在 helmfile 中自带 namespace
ctx_helmfile() {
  # 007（宪法 VIII）：模拟源系统已部署时叠加测试环境的 Agent 取数配置（Toolbox 数据源与网关规则）
  local testenv=0
  ctx_kubectl -n mock-sources get statefulset mock-mes >/dev/null 2>&1 && testenv=1
  CTX_AGENT_TESTENV=${CTX_AGENT_TESTENV:-$testenv} KUBECONFIG=$CTX_CLOUD_KUBECONFIG helmfile \
    --kube-context "$CTX_CLOUD_CONTEXT" -f "$CTX_REPO_ROOT/deploy/helmfile.yaml.gotmpl" -e cloud "$@"
}

# 确认：交互式终端输入 yes；非交互时需 CONFIRM=yes；否则退出码 3
ctx_confirm() {
  local message=$1 answer=
  [[ ${CONFIRM:-} == yes ]] && return 0
  if [[ -t 0 ]]; then
    printf '%s\n输入 yes 继续：' "$message"
    read -r answer
    [[ $answer == yes ]] && return 0
  else
    printf '%s\n非交互环境请设置 CONFIRM=yes\n' "$message" >&2
  fi
  ctx_die "$CTX_EXIT_UNCONFIRMED" "未确认，未做任何改动"
}

#!/usr/bin/env bash
# 织境 Omnigent 镜像（007 T002）：在集群内 BuildKit 构建 server（含 kubernetes 沙箱提供方）与 host 两个镜像并推送到云端仓库。
# 基础镜像为同一上游版本的官方镜像（按摘要锁定），叠加发布分支 ctx/<版本> 的源码与 extensions/omnigent-plugins。
# 用法：third_party/omnigent/build/build-images.sh [server|host|all]   （需要 .env.cloud 与已启动的集群）
#       OMNIGENT_IMAGE_TAG=<标签> 覆盖镜像标签（实验构建用）；OMNIGENT_LOCAL_BUILD=1 用本机 docker 构建（CI，不推送）
# 输出：<CTX_CLOUD_REGISTRY>/omnigent-server:<image_version> 与 omnigent-host:<image_version>
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
# shellcheck source=../../../tools/cloud/common.sh
source "$ROOT/tools/cloud/common.sh"
# shellcheck source=../../../tools/cloud/lib/buildkit.sh
source "$ROOT/tools/cloud/lib/buildkit.sh"

# 官方镜像（v0.24.0，ghcr.io/omnigent-ai，2026-12-03 查得的多架构清单摘要）
SERVER_BASE=ghcr.io/omnigent-ai/omnigent-server-kubernetes:v0.24.0@sha256:049e19fb357455b7e8fce4a561b63ea1eaabf1245972cc2c4969100c07ebbd9c
HOST_BASE=ghcr.io/omnigent-ai/omnigent-host:v0.24.0@sha256:f068dc74b993cbe0e952e241908df075f51c74f2d4c91d4ae8fe12cc88f8ec0a

omnigent_image_version() {
  sed -n 's/^image_version:[[:space:]]*//p' "$HERE/../UPSTREAM.yaml"
}

# 准备构建上下文：ctx 源码（子仓库当前检出，须与 UPSTREAM.yaml 的发布分支一致）、py-core、扩展包
omnigent_stage_context() {
  local dir=$1 src=$HERE/../src
  [[ -f $src/pyproject.toml ]] || ctx_die "$CTX_EXIT_CONFIG" "子仓库未拉取：git submodule update --init --depth 1 third_party/omnigent/src"
  mkdir -p "$dir/omnigent"
  git -C "$src" archive --format=tar HEAD | tar -x -C "$dir/omnigent"
  cp -r "$ROOT/packages/py-core" "$dir/py-core"
  cp -r "$ROOT/extensions/omnigent-plugins" "$dir/omnigent-plugins"
  find "$dir" \( -name __pycache__ -o -name .pytest_cache -o -name tests -o -name node_modules \) -prune -exec rm -rf {} +
  cp "$HERE/Dockerfile.ctx" "$dir/Dockerfile"
}

omnigent_build() {  # omnigent_build <目标阶段> <上下文目录> <镜像引用> [基础镜像，默认按阶段取官方镜像]
  local target=$1 dir=$2 image=$3 base=${4:-} pod cfg status=0
  [[ -n $base ]] || { [[ $target == server ]] && base=$SERVER_BASE || base=$HOST_BASE; }
  # CI（cloud-images 流水线）：本机 docker 构建，推送由流水线在扫描通过后统一进行
  if [[ -n ${OMNIGENT_LOCAL_BUILD:-} ]]; then
    docker build --target "$target" --build-arg "BASE=$base" -t "$image" "$dir"
    return
  fi
  [[ -n ${CTX_CLOUD_REGISTRY_WRITE_TOKEN:-} ]] ||
    ctx_die "$CTX_EXIT_CONFIG" "集群内构建需要 .env.cloud 中的 CTX_CLOUD_REGISTRY_WRITE_TOKEN"
  cfg=$(mktemp -d); chmod 700 "$cfg"
  jq -n --arg host "${CTX_CLOUD_REGISTRY%%/*}" \
    --arg auth "$(printf 'contexture:%s' "$CTX_CLOUD_REGISTRY_WRITE_TOKEN" | base64 -w0)" \
    '{auths: {($host): {auth: $auth}}}' > "$cfg/config.json"
  chmod 600 "$cfg/config.json"
  pod=$(ctx_buildkit_up)
  DOCKER_CONFIG=$cfg KUBECONFIG=$CTX_CLOUD_KUBECONFIG \
    buildctl --addr "kube-pod://$pod?namespace=$CTX_BUILD_NS&context=$CTX_CLOUD_CONTEXT" build \
      --frontend dockerfile.v0 --local "context=$dir" --local "dockerfile=$dir" \
      --opt target="$target" --opt build-arg:BASE="$base" \
      --output "type=image,name=$image,push=true" || status=$?
  rm -rf "$cfg"
  return $status
}

omnigent_main() {
  local which=${1:-all} version dir status=0
  case $which in server | host | all) ;; *) ctx_die "$CTX_EXIT_CONFIG" "只能构建 server、host 或 all" ;; esac
  if [[ -z ${OMNIGENT_LOCAL_BUILD:-} ]]; then
    ctx_load_config
    ctx_require_pool_open
  fi
  version=${OMNIGENT_IMAGE_TAG:-$(omnigent_image_version)}   # 实验构建可覆盖标签，避免占用发布版本号
  dir=$(mktemp -d)
  omnigent_stage_context "$dir"
  for t in server host; do
    [[ $which == all || $which == "$t" ]] || continue
    ctx_log "构建 omnigent-$t:$version"
    omnigent_build "$t" "$dir" "$CTX_CLOUD_REGISTRY/omnigent-$t:$version" || { status=$?; break; }
  done
  [[ -n ${OMNIGENT_LOCAL_BUILD:-} ]] || ctx_buildkit_down
  rm -rf "$dir"
  return $status
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
  set -euo pipefail
  omnigent_main "$@"
fi

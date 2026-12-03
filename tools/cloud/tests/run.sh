#!/usr/bin/env bash
# 云端脚本单元测试运行器（030 T001）：纯 bash，无额外依赖。
# 用法：tools/cloud/tests/run.sh [测试文件...]（默认全部 test_*.sh）
#   CTX_KCOV=1：在 kcov 下运行，合并结果输出到 coverage/bash/cobertura.xml（宪法 I 覆盖率门禁，R17a）
set -uo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)

run_file() {  # 运行单个测试文件中的全部 test_ 函数
  local file=$1 failed=0 name output
  # shellcheck disable=SC1090
  mapfile -t names < <(bash -c "source '$HERE/lib.sh'; source '$file'; declare -F" | awk '$3 ~ /^test_/ {print $3}')
  for name in "${names[@]}"; do
    if output=$( (set -euo pipefail; source "$HERE/lib.sh"; source "$file"; "$name") 2>&1 ); then
      printf '  ✔ %s %s\n' "$(basename "$file")" "$name"
    else
      printf '  ✘ %s %s\n%s\n' "$(basename "$file")" "$name" "$(sed 's/^/      /' <<< "$output")"
      failed=1
    fi
  done
  return $failed
}

if [[ ${1:-} == --single ]]; then run_file "$2"; exit $?; fi

files=("$@")
[[ ${#files[@]} -gt 0 ]] || mapfile -t files < <(find "$HERE" -maxdepth 1 -name 'test_*.sh' | sort)

status=0
if [[ -n ${CTX_KCOV:-} ]]; then
  command -v kcov >/dev/null || { echo "CTX_KCOV 需要 kcov（在工具箱镜像或 CI 中运行）"; exit 2; }
  # 容器中文件描述符上限可能极大（工具箱为 1073741816），kcov 43 的 bash 引擎会因此启动失败（T068 实测）
  fd_limit=$(ulimit -n); [[ $fd_limit == unlimited || $fd_limit -gt 1024 ]] && ulimit -n 1024
  out="$ROOT/coverage/bash"; rm -rf "$out"; mkdir -p "$out"
  for file in "${files[@]}"; do
    # 007：本地 kind 脚本 up.sh / keycloak_import.sh 也由本目录的桩测试覆盖
    kcov --include-path="$ROOT/tools/cloud,$ROOT/tools/up.sh,$ROOT/tools/keycloak_import.sh" \
      --exclude-path="$ROOT/tools/cloud/tests" \
      "$out/$(basename "$file" .sh)" "$HERE/run.sh" --single "$file" || status=1   # 直接执行脚本：kcov 据 shebang 启用 bash 覆盖率
  done
  kcov --merge "$out/merged" "$out"/test_* >/dev/null
  # 源路径改为仓库相对路径：CI 中不同任务的检出目录不同也能对上
  sed "s|<source>$ROOT/|<source>|" "$out/merged/kcov-merged/cobertura.xml" > "$out/cobertura.xml"
  echo "bash 覆盖率报告：coverage/bash/cobertura.xml"
else
  for file in "${files[@]}"; do run_file "$file" || status=1; done
fi
[[ $status == 0 ]] && echo "全部通过" || echo "有测试失败"
exit $status

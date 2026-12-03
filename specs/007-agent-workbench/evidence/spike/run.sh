#!/usr/bin/env bash
# 在 spike-tester 中运行实验脚本：run.sh tests/e1_auth.py
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
K="kubectl --kubeconfig ${CTX_CLOUD_KUBECONFIG:-$HOME/.kube/doks.yaml}"
$K -n agent-spike exec spike-tester -- mkdir -p /tmp/t
for f in "$HERE"/tests/*.py; do $K -n agent-spike cp "$f" "spike-tester:/tmp/t/$(basename "$f")" >/dev/null; done
$K -n agent-spike exec spike-tester -- sh -c "cd /tmp/t && python $(basename "$1") ${*:2}"

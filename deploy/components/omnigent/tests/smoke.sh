#!/usr/bin/env bash
# 冒烟测试（007 T032）：server 就绪；品牌为「织境 Agent」且不是单用户模式；未带令牌 401；未开放能力 403；
# 沙箱命名空间为受限 Pod 安全级别。server 的 NetworkPolicy 只放行 BFF 与 runner，故在 server Pod 内访问本机端口。
set -euo pipefail
source "$(dirname "$0")/../../smoke-lib.sh"
kubectl -n "$NS" rollout status deployment/omnigent --timeout=300s
kubectl -n "$NS" exec deploy/omnigent -- python - <<'PY'
import json, urllib.error, urllib.request

def call(path, token=None):
    req = urllib.request.Request(f"http://127.0.0.1:8000{path}")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()

status, _ = call("/health")
assert status == 200, f"/health {status}"
status, body = call("/v1/info")
info = json.loads(body)
assert status == 200, f"/v1/info {status}"
assert info["branding"]["app_name"] == "织境 Agent", info["branding"]
assert not info.get("single_user"), "不得为单用户模式"
status, _ = call("/v1/sessions")
assert status == 401, f"未带令牌访问会话应为 401，实际 {status}"
status, body = call("/v1/scheduled-tasks", token="not-a-real-token")
assert status == 403 and json.loads(body)["code"] == "agent.capability_not_enabled", (status, body[:200])
print("omnigent server OK")
PY
label=$(kubectl get namespace omnigent-sandboxes -o jsonpath='{.metadata.labels.pod-security\.kubernetes\.io/enforce}')
[[ $label == restricted ]] || { echo "omnigent-sandboxes 不是受限 Pod 安全级别：$label" >&2; exit 1; }
kubectl -n omnigent-sandboxes get serviceaccount omnigent-runner >/dev/null
echo "omnigent OK"

#!/usr/bin/env bash
# E7 实验网关：平台默认配置 + 测试环境规则（部署时合并：规则列表追加），agentgateway v1.6.0
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
K="kubectl --kubeconfig ${CTX_CLOUD_KUBECONFIG:-$HOME/.kube/doks.yaml}"
merged=$(python3 - "$HERE/default.yaml" "$HERE/testenv-rules.yaml" <<'PY'
import sys, json
# 不依赖 PyYAML：两份文件结构固定，按文本把测试规则追加到 rules: 列表末尾
base = open(sys.argv[1]).read(); extra = open(sys.argv[2]).read()
anchor = "            backends:\n"
items = "".join("                  " + l + "\n" if l.strip() and not l.lstrip().startswith("#") else "" for l in extra.splitlines())
print(base.replace(anchor, items + anchor, 1), end="")
PY
)
printf '%s' "$merged" | $K -n agent-spike create configmap spike-gateway --from-file=config.yaml=/dev/stdin --dry-run=client -o yaml | $K apply -f - >/dev/null
cat <<YAML | $K apply -f -
apiVersion: apps/v1
kind: Deployment
metadata: { name: spike-gateway, namespace: agent-spike }
spec:
  replicas: 1
  selector: { matchLabels: { app: spike-gateway } }
  template:
    metadata: { labels: { app: spike-gateway }, annotations: { rev: "$(date +%s)" } }
    spec:
      containers:
        - name: gw
          image: ghcr.io/agentgateway/agentgateway:v1.6.0
          args: ["-f", "/config/config.yaml"]
          ports: [{ containerPort: 8080 }]
          volumeMounts: [{ name: config, mountPath: /config, readOnly: true }]
      volumes: [{ name: config, configMap: { name: spike-gateway } }]
---
apiVersion: v1
kind: Service
metadata: { name: spike-gateway, namespace: agent-spike }
spec:
  selector: { app: spike-gateway }
  ports: [{ port: 8080 }]
YAML
$K -n agent-spike rollout status deploy/spike-gateway --timeout=180s

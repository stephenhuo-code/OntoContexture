#!/usr/bin/env bash
# E7 实验用 Toolbox（agent-spike）：--configs 加载平台默认 + 测试环境两个文件；凭证在集群内复制到 spike-toolbox Secret，不回显
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
K="kubectl --kubeconfig ${CTX_CLOUD_KUBECONFIG:-$HOME/.kube/doks.yaml}"
g() { $K -n "$1" get secret "$2" -o jsonpath="{.data.$3}" | base64 -d; }
$K -n agent-spike create secret generic spike-toolbox \
  --from-literal=DORIS_USER="$(g contexture doris-reader username)" --from-literal=DORIS_PASSWORD="$(g contexture doris-reader password)" \
  --from-literal=DW_PASSWORD="$(g mock-sources mock-dw-reader password)" \
  --from-literal=MES_PASSWORD="$(g mock-sources mock-readonly mes-meta-ro)" --from-literal=QMS_PASSWORD="$(g mock-sources mock-readonly qms-meta-ro)" \
  --dry-run=client -o yaml | $K apply -f - >/dev/null
$K -n agent-spike create configmap spike-toolbox --from-file="$HERE/default.yaml" --from-file="$HERE/testenv.yaml" --dry-run=client -o yaml | $K apply -f - >/dev/null
cat <<YAML | $K apply -f -
apiVersion: apps/v1
kind: Deployment
metadata: { name: spike-toolbox, namespace: agent-spike }
spec:
  replicas: 1
  selector: { matchLabels: { app: spike-toolbox } }
  template:
    metadata: { labels: { app: spike-toolbox }, annotations: { rev: "$(date +%s)" } }
    spec:
      containers:
        - name: toolbox
          image: us-central1-docker.pkg.dev/database-toolbox/toolbox/toolbox:1.14.0
          args: ["--configs=/config/default.yaml,/config/testenv.yaml", "--address=0.0.0.0", "--port=5000", "--disable-version-check",
                 "--allowed-hosts=spike-toolbox,spike-toolbox.agent-spike,spike-toolbox.agent-spike.svc.cluster.local"]
          envFrom: [{ secretRef: { name: spike-toolbox } }]
          ports: [{ containerPort: 5000 }]
          volumeMounts: [{ name: config, mountPath: /config, readOnly: true }]
      volumes: [{ name: config, configMap: { name: spike-toolbox } }]
---
apiVersion: v1
kind: Service
metadata: { name: spike-toolbox, namespace: agent-spike }
spec:
  selector: { app: spike-toolbox }
  ports: [{ port: 5000 }]
YAML
$K -n agent-spike rollout status deploy/spike-toolbox --timeout=180s

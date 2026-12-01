#!/usr/bin/env bash
# DOKS 节点池驱动（030 修订 R1，FR-039～FR-041、research R20）。由 common.sh 在 CTX_CLOUD_POOL_DRIVER=doks 时加载。
# 织境中唯一调用 doctl 的位置；只操作弹性池（CTX_CLOUD_NODE_POOL），不修改其他节点池。
# DO 账号凭证由开发机上的 doctl auth init 保存，不入库、不输出。
# 官方文档：所有节点池上下限都为 0 即可让整个集群缩到 0 节点；删除节点须用 node-pool delete-node（默认先排空）。

ctx_pool_open() {
  doctl kubernetes cluster node-pool update "$CTX_CLOUD_POOL_CLUSTER" "$CTX_CLOUD_NODE_POOL" \
    --auto-scale --min-nodes 0 --max-nodes "$CTX_CLOUD_POOL_MAX" >/dev/null
}

ctx_pool_close() {
  doctl kubernetes cluster node-pool update "$CTX_CLOUD_POOL_CLUSTER" "$CTX_CLOUD_NODE_POOL" \
    --auto-scale --min-nodes 0 --max-nodes 0 >/dev/null
}

ctx_pool_max() {  # 值为 0 时 doctl 的 JSON 省略 max_nodes（doctl v2.1.0 实测）
  local json
  json=$(doctl kubernetes cluster node-pool get "$CTX_CLOUD_POOL_CLUSTER" "$CTX_CLOUD_NODE_POOL" -o json) || return 1
  jq -r '.[0].max_nodes // 0' <<< "$json"
}

ctx_pool_delete_node() {  # ctx_pool_delete_node <Kubernetes 节点名>：DOKS 节点 ID 取自标签 doks.digitalocean.com/node-id
  local id
  id=$(ctx_kubectl get node "$1" -o jsonpath='{.metadata.labels.doks\.digitalocean\.com/node-id}' 2>/dev/null)
  [[ -n $id ]] || return 1
  doctl kubernetes cluster node-pool delete-node "$CTX_CLOUD_POOL_CLUSTER" "$CTX_CLOUD_NODE_POOL" "$id" --force
}

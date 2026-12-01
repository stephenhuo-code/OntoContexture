#!/usr/bin/env bash
# DOKS 节点池驱动（030 修订 R1，FR-039～FR-041、research R20）。由 common.sh 在 CTX_CLOUD_POOL_DRIVER=doks 时加载。
# 织境中唯一调用 doctl 的位置；只操作弹性池（CTX_CLOUD_NODE_POOL），不修改其他节点池。
# DO 账号凭证由开发机上的 doctl auth init 保存，不入库、不输出。
# 官方文档：所有节点池上下限都为 0 即可让整个集群缩到 0 节点；删除节点须用 node-pool delete-node（默认先排空）。
# R20 实测（2026-12-01）：上限不能低于当前期望节点数（422 number of nodes out of min/max range）；delete-node 立即把期望节点数减 1、
# 节点随后异步排空并删除；只剩 kube-system 托管组件时集群自动扩缩不回收节点。

ctx_pool_open() {
  doctl kubernetes cluster node-pool update "$CTX_CLOUD_POOL_CLUSTER" "$CTX_CLOUD_NODE_POOL" \
    --auto-scale --min-nodes 0 --max-nodes "$CTX_CLOUD_POOL_MAX" >/dev/null
}

ctx_pool_close() {  # 上限压到当前期望数 → 删除运行中的节点（先排空）→ 上限 0；被拒（期间自动扩缩又加了节点）时重试
  local attempt json count id
  for ((attempt = 1; attempt <= ${CTX_POOL_CLOSE_ATTEMPTS:-5}; attempt++)); do
    json=$(doctl kubernetes cluster node-pool get "$CTX_CLOUD_POOL_CLUSTER" "$CTX_CLOUD_NODE_POOL" -o json) || return 1
    count=$(jq -r '.[0].count // 0' <<< "$json")
    if [[ $count != 0 ]]; then
      doctl kubernetes cluster node-pool update "$CTX_CLOUD_POOL_CLUSTER" "$CTX_CLOUD_NODE_POOL" \
        --auto-scale --min-nodes 0 --max-nodes "$count" >/dev/null || return 1
      for id in $(jq -r '.[0].nodes // [] | .[] | select(.status.state == "running") | .id' <<< "$json"); do
        doctl kubernetes cluster node-pool delete-node "$CTX_CLOUD_POOL_CLUSTER" "$CTX_CLOUD_NODE_POOL" "$id" --force || return 1
      done
    fi
    doctl kubernetes cluster node-pool update "$CTX_CLOUD_POOL_CLUSTER" "$CTX_CLOUD_NODE_POOL" \
      --auto-scale --min-nodes 0 --max-nodes 0 >/dev/null && return 0
    sleep "${CTX_POOL_RETRY_SLEEP:-10}"
  done
  return 1
}

ctx_pool_max() {  # 值为 0 时 doctl 的 JSON 省略 max_nodes（doctl v2.1.0 实测）
  local json
  json=$(doctl kubernetes cluster node-pool get "$CTX_CLOUD_POOL_CLUSTER" "$CTX_CLOUD_NODE_POOL" -o json) || return 1
  jq -r '.[0].max_nodes // 0' <<< "$json"
}

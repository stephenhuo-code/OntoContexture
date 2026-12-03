"""E8 审计同步（T015）：网关审计行（OpenSearch ctx-logs）→ OM mcpExecution；Toolbox 登记为 mcpServer。
实验用 admin1 令牌调用 OM（生产用专用服务账号，T075），对象名带 spike-007- 前缀，T017 删除。"""
import json, time
from common import *  # noqa: F403

OM = "http://openmetadata.contexture.svc.cluster.local:8585/api/v1"
OS = "http://opensearch-cluster-master.contexture.svc.cluster.local:9200"
TB = "http://spike-toolbox.agent-spike.svc.cluster.local:5000/mcp"
H = {**h(user_token("admin1")), "Content-Type": "application/json"}

r = httpx.put(f"{OM}/services/mcpServices", headers=H, json={"name": "spike-007-ai-gateway", "serviceType": "Mcp",
    "connection": {"config": {"type": "Mcp", "discoveryMethod": "DirectConnection", "servers": []}}})
check("登记 mcpService", r.status_code in (200, 201), f"{r.status_code} {r.text[:200]}")
th = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
tools = httpx.post(TB, headers=th, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).json()["result"]["tools"]
r = httpx.put(f"{OM}/mcpServers", headers=H, json={"name": "spike-007-mcp-toolbox", "service": "spike-007-ai-gateway",
    "serverType": "Database", "transportType": "StreamableHTTP", "developmentStage": "Production",
    "tools": [{"name": t["name"], "description": t.get("description", ""), "riskLevel": "High" if "sql" in t["name"] else "Medium"} for t in tools]})
check("登记 mcpServer（工具清单来自 Toolbox tools/list）", r.status_code in (200, 201), f"{r.status_code} {r.text[:240]}")
server = r.json() if r.status_code in (200, 201) else {}
sid = server.get("id")

q = {"size": 300, "sort": [{"@timestamp": "desc"}], "query": {"query_string": {"query": "\"spike-007-agent\" AND \"tools/call\" AND toolbox"}}}
hits = httpx.post(f"{OS}/ctx-logs*/_search", json=q).json()["hits"]["hits"]
rows = []
for hit in hits:
    try:
        b = json.loads(hit["_source"]["body"])
    except Exception:
        continue
    if b.get("mcp.method.name") == "tools/call" and b.get("mcp.target") == "toolbox" and b.get("http.status") == 200:
        rows.append(b)
check("从日志后端取得网关的 toolbox 调用审计行", bool(rows), f"{len(rows)} 行")
row = rows[0]
print("INFO 审计行字段", sorted(k for k in row if k.startswith(("audit.", "jwt.", "mcp.", "trace", "http.status", "gen_ai"))))
ts = int(time.mktime(time.strptime(row["time"][:19], "%Y-%m-%dT%H:%M:%S")) * 1000)
trace = row.get("trace.id") or row.get("mcp.session.id", "")[:32]
key = f"{trace}:{row['time']}"
ok = 200 <= int(row.get("http.status", 500)) < 300 and not row.get("error")
def execution():
    return {"server": {"id": sid, "type": "mcpServer"}, "serverId": sid, "timestamp": ts,
            "status": "Success" if ok else "Failed", "errorMessage": row.get("error"),
            "executedBy": f"{row.get('audit.user')}（{row.get('audit.sub')}）/ {row.get('audit.azp')}",
            "environment": "Testing", "sessionId": trace,
            # OM 2.0.3：toolCalls[].tool 是实体引用（工具不是实体，故不填），parameters 为对象
            "toolCalls": [{"parameters": {"toolName": row.get("gen_ai.tool.name") or row.get("audit.mcp.tool"),
                                          "arguments": str(row.get("audit.mcp.arguments", ""))[:2000]},
                           "success": ok, "timestamp": ts}],
            "metadata": {"audit_key": key, "trace_id": trace}}
def existing():
    r = httpx.get(f"{OM}/mcpExecutions", headers=H, params={"serverId": sid, "startTs": ts - 60000, "endTs": ts + 60000, "limit": 100})
    data = r.json().get("data", []) if r.status_code == 200 else []
    return r.status_code, [e for e in data if (e.get("metadata") or {}).get("audit_key") == key]
s, ex = existing()
print("INFO 查询 mcpExecutions", s, len(ex))
if not ex:
    r = httpx.post(f"{OM}/mcpExecutions", headers=H, json=execution())
    check("POST mcpExecution", r.status_code in (200, 201), f"{r.status_code} {r.text[:300]}")
s, ex = existing()
check("按 serverId 与时间窗查到该记录（audit_key 一致）", len(ex) == 1, f"{s} 命中 {len(ex)}")
if ex: print("INFO 记录", json.dumps({k: ex[0].get(k) for k in ("status", "executedBy", "toolCalls", "metadata")}, ensure_ascii=False)[:400])
s, ex2 = existing()
if not ex2: httpx.post(f"{OM}/mcpExecutions", headers=H, json=execution())
s, ex3 = existing()
check("重复运行同步不产生重复记录（先查重再写）", len(ex3) == 1, f"命中 {len(ex3)}")
summary()

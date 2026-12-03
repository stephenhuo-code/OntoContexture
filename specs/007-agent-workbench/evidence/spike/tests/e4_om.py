"""E4：OM 内置 MCP 是否接受受众为 contexture-ai-gateway 的委托令牌（经网关透传的前提）。"""
from common import *  # noqa: F403

OM = "http://openmetadata.contexture.svc.cluster.local:8585/mcp"
eng = user_token("engineer1")
x = exchange(eng, "contexture-ai-gateway"); gw = x.json()["access_token"]
c = claims(gw); print("delegated", {k: c.get(k) for k in ("aud", "azp", "preferred_username")})
H = {**h(gw), "Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
r = httpx.post(OM, headers=H, timeout=30, json={"jsonrpc": "2.0", "id": 1, "method": "initialize",
    "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "e4", "version": "0"}}})
sess = r.headers.get("mcp-session-id")
check("OM MCP initialize（受众 contexture-ai-gateway 的委托令牌）", r.status_code == 200, f"{r.status_code} {r.text[:160]}")
if sess: H["mcp-session-id"] = sess
r = httpx.post(OM, headers=H, timeout=30, json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
names = []
try:
    body = r.text
    import json as _j, re as _re
    m = _re.search(r"\{.*\}", body, _re.S); names = [t["name"] for t in _j.loads(m.group(0))["result"]["tools"]]
except Exception as e:  # noqa: BLE001
    print("parse", type(e).__name__, body[:200])
check("OM MCP tools/list", r.status_code == 200 and bool(names), f"{r.status_code} {names}")
r = httpx.post(OM, headers={**H}, timeout=30, json={"jsonrpc": "2.0", "id": 3, "method": "tools/call",
    "params": {"name": "search_metadata", "arguments": {"query": "work_order", "size": 2}}})
check("OM MCP search_metadata 以 engineer1 身份执行", r.status_code == 200 and "error" not in r.text[:200].lower(), f"{r.status_code} {r.text[:200]}")
r = httpx.post(OM, headers={**h(eng), "Accept": "application/json, text/event-stream"}, timeout=30, json={"jsonrpc": "2.0", "id": 1, "method": "initialize",
    "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "e4", "version": "0"}}})
print("对照：直接用户令牌", r.status_code)
summary()

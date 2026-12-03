"""E4 工具调用（在 Omnigent server Pod 内运行：以 server 的 runner 令牌密钥为会话所有者签发 runner 令牌，
走与 runner 相同的会话 MCP 代理路径）。用法：python e4_call.py <session_id> <user_sub>"""
import json, os, sys, time
import httpx, jwt

sid, sub = sys.argv[1], sys.argv[2]
now = int(time.time())
tok = jwt.encode({"sub": sub, "iss": "contexture-omnigent-runner", "aud": "contexture-omnigent-runner", "iat": now, "exp": now + 300},
                 os.environ["CTX_RUNNER_TOKEN_SECRET"], algorithm="HS256")
H = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
U = f"http://127.0.0.1:8000/v1/sessions/{sid}/mcp"
def rpc(i, m, p=None):
    r = httpx.post(U, headers=H, json={"jsonrpc": "2.0", "id": i, "method": m, "params": p or {}}, timeout=60)
    return r.status_code, r.json()
print("initialize", rpc(1, "initialize", {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "e4", "version": "0"}})[0])
s, b = rpc(2, "tools/list"); print("tools/list", s, [t["name"] for t in b.get("result", {}).get("tools", [])])
s, b = rpc(3, "tools/call", {"name": "gateway__list_objects", "arguments": {"type_key": "equipment", "limit": 3}})
print("tools/call", s, json.dumps(b, ensure_ascii=False)[:600])

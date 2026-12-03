"""E7 公共：调用实验 Toolbox。"""
import json, time
from common import *  # noqa: F403

TB = "http://spike-toolbox.agent-spike.svc.cluster.local:5000/mcp"
H = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
httpx.post(TB, headers=H, json={"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "e7", "version": "0"}}})

def call(tool, sql, timeout=90):
    t0 = time.time()
    r = httpx.post(TB, headers=H, timeout=timeout, json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": {"sql": sql}}})
    b = r.json(); res = b.get("result", {})
    content = res.get("content", [])
    err = res.get("isError") or "error" in b
    text = json.dumps(b.get("error") or (content[0]["text"] if content else ""), ensure_ascii=False)[:160]
    return err, len(content), round(time.time() - t0, 1), text


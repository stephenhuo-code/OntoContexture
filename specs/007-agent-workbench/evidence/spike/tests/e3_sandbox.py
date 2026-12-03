"""E3 云端托管沙箱（T008）：托管会话在 agent-spike-sandboxes 启动 runner 并回连。打印会话 ID 供开发机检查 Pod。"""
import time
from common import *  # noqa: F403

eng = user_token("engineer1")
agents = httpx.get(f"{OMNI}/v1/agents", headers=h(eng)).json()
items = agents.get("data", agents.get("agents", agents)) if isinstance(agents, dict) else agents
gid = [a for a in items if a.get("name") == "genius"][0]["id"]
info = httpx.get(f"{OMNI}/v1/info", headers=h(eng)).json()
check("/v1/info 报告托管沙箱可用", "kubernetes" in str(info.get("sandbox_providers", info)), str(info.get("sandbox_providers"))[:120])

t0 = time.time()
r = httpx.post(f"{OMNI}/v1/sessions", headers=h(eng), timeout=60,
               json={"agent_id": gid, "title": "e3-managed", "host_type": "managed", "sandbox_provider": "kubernetes"})
check("创建托管会话", r.status_code in (200, 201), f"{r.status_code} {r.text[:200]}")
sid = r.json()["id"]
print("SESSION_ID", sid, flush=True)
r = httpx.post(f"{OMNI}/v1/sessions/{sid}/events", headers=h(eng), timeout=300,
               json={"type": "message", "data": {"role": "user", "content": [{"type": "input_text", "text": "你好"}]}})
check("发送消息（触发 runner 启动）", r.status_code in (200, 202), f"{r.status_code} {r.text[:200]}")
status = None
for _ in range(150):
    s = httpx.get(f"{OMNI}/v1/sessions/{sid}", headers=h(user_token("engineer1"))).json()
    status = (s.get("status"), s.get("runner_id") or s.get("host_id"), s.get("sandbox_status"))
    if s.get("runner_id"):
        break
    time.sleep(2)
check("runner 回连并绑定会话", bool(status and status[1]), f"{status} 用时 {time.time() - t0:.0f}s")
time.sleep(20)
its = httpx.get(f"{OMNI}/v1/sessions/{sid}/items", headers=h(user_token("engineer1"))).json()["data"]
print("ITEMS", [(i.get("type"), i.get("role"), i.get("code")) for i in its][:8])
check("用户消息已交付并持久化（runner 已接收）", any(i.get("type") == "message" and i.get("role") == "user" for i in its))
check("没有启动失败条目", not any(i.get("code") in ("startup_input_failed", "runner_unavailable") for i in its), str([i.get("code") for i in its if i.get("type") == "error"]))
summary()

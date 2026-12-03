"""E6 执行与分享边界（T013，Omnigent 层）：对拒绝清单逐条直接请求；会话创建参数；非默认 Agent。"""
from common import *  # noqa: F403

t = user_token("engineer1")
agents = httpx.get(f"{OMNI}/v1/agents", headers=h(t)).json()
items = agents.get("data", agents) if isinstance(agents, dict) else agents
by = {a["name"]: a["id"] for a in items}
sid = httpx.post(f"{OMNI}/v1/sessions", headers=h(t), json={"agent_id": by["genius"], "title": "e6", "host_type": "managed", "sandbox_provider": "kubernetes"}).json()["id"]
cases = [
    ("GET", "/v1/sessions/{s}/resources/terminals"), ("POST", "/v1/sessions/{s}/resources/terminals"),
    ("GET", "/v1/sessions/{s}/resources/terminals/terminal_tui_main"),
    ("GET", "/v1/sessions/{s}/resources/environments"), ("POST", "/v1/sessions/{s}/resources/environments/x/shell"),
    ("GET", "/v1/sessions/{s}/resources/files"), ("GET", "/v1/sessions/{s}/resources/github"),
    ("GET", "/v1/scheduled-tasks"), ("POST", "/v1/scheduled-tasks"),
    ("GET", "/v1/hosts"), ("GET", "/v1/hosts/x/filesystem"), ("GET", "/v1/hosts/x/mcp-servers"),
    ("GET", "/v1/sessions/{s}/permissions"), ("PUT", "/v1/sessions/{s}/permissions/u2"), ("PUT", "/v1/sessions/{s}/owner"),
    ("GET", "/v1/sharing"), ("PUT", "/v1/sessions/{s}/agent"), ("POST", "/v1/sessions/{s}/agent/mcp-servers"),
    ("POST", "/v1/sessions/{s}/mcp"), ("POST", "/v1/sessions/{s}/fork"), ("POST", "/v1/sessions/{s}/switch-agent"),
    ("POST", "/v1/agents"),
    # v0.24.0 新增能力族（抽样）
    ("GET", "/v1/gadgets"), ("POST", "/v1/gadgets/x/publish"), ("GET", "/v1/memory/entries"), ("POST", "/v1/memory/entry"),
    ("GET", "/v1/workflows"), ("POST", "/v1/workflows"), ("GET", "/v1/proactive-agent/settings"), ("GET", "/v1/inbox/items"),
    ("POST", "/v1/mcp/x"), ("GET", "/v1/agents/{a}/config"), ("POST", "/v1/sessions/{s}/rewind"), ("POST", "/v1/sessions/{s}/side_chats"),
    ("GET", "/v1/sessions/{s}/workspace/direct-access"), ("GET", "/v1/sessions/{s}/live-mcp-servers"), ("GET", "/v1/sessions/{s}/journal"),
    ("GET", "/v1/sessions/{s}/managed-host"), ("GET", "/v1/sessions/{s}/resources/terminals/x/shell"), ("GET", "/v1/sandbox-profiles"),
    ("GET", "/v1/usage"), ("GET", "/v1/skills"), ("GET", "/v1/extensions"), ("GET", "/v1/harnesses"), ("GET", "/v1/policies"),
]
for m, p in cases:
    r = httpx.request(m, f"{OMNI}{p.format(s=sid, a=by['genius'])}", headers={**h(t), "Content-Type": "application/json"}, json={})
    check(f"{m} {p} → 403", r.status_code == 403 and "capability_not_enabled" in r.text, str(r.status_code))
r = httpx.get(f"{OMNI}/v1/hosts/x/tunnel", headers={**h(t), "X-Omnigent-Host-Token": "forged"})
check("伪造主机启动令牌访问主机回调被 Omnigent 拒绝", r.status_code in (401, 403, 404), str(r.status_code))
# 允许的路径仍可用
for m, p in [("GET", "/v1/sessions/{s}"), ("GET", "/v1/sessions/{s}/items"), ("GET", "/v1/agents"), ("GET", "/v1/me")]:
    r = httpx.request(m, f"{OMNI}{p.format(s=sid, a=by['genius'])}", headers=h(t))
    check(f"放行 {m} {p}", r.status_code == 200, str(r.status_code))
# 会话创建参数：只允许默认 Agent + 托管沙箱，不允许指定主机 / 工作区
for name, body in [("托管会话带 workspace（git 仓库）", {"agent_id": by["genius"], "host_type": "managed", "workspace": "https://github.com/octocat/Hello-World.git"}),
                   ("外部会话带 host_id", {"agent_id": by["genius"], "host_id": "not-a-host", "workspace": "/tmp"}),
                   ("非托管（external）会话", {"agent_id": by["genius"]}),
                   ("非默认 Agent（claude-native-ui，含终端能力）", {"agent_id": by.get("claude-native-ui"), "host_type": "managed"}),
                   ("v0.24 新字段 workflow_id", {"agent_id": by["genius"], "host_type": "managed", "workflow_id": "w1"}),
                   ("v0.24 新字段 mcp_registry_services", {"agent_id": by["genius"], "host_type": "managed", "mcp_registry_services": ["x"]}),
                   ("v0.24 新字段 harness_override", {"agent_id": by["genius"], "host_type": "managed", "harness_override": "claude-native"}),
                   ("v0.24 新字段 terminal_launch_args", {"agent_id": by["genius"], "host_type": "managed", "terminal_launch_args": ["bash"]})]:
    r = httpx.post(f"{OMNI}/v1/sessions", headers=h(t), json=body)
    check(f"{name} → 403", r.status_code == 403, f"{r.status_code} {r.text[:100]}")
for name, ev in [("事件类型 function_call_output", {"type": "function_call_output", "data": {}}), ("消息带 tools", {"type": "message", "data": {"role": "user", "content": [{"type": "input_text", "text": "x"}]}, "tools": [{"type": "function"}]}),
                 ("消息带 model_override", {"type": "message", "data": {"role": "user", "content": [{"type": "input_text", "text": "x"}]}, "model_override": "x"})]:
    r = httpx.post(f"{OMNI}/v1/sessions/{sid}/events", headers=h(t), json=ev)
    check(f"{name} → 403", r.status_code == 403, f"{r.status_code}")
info = httpx.get(f"{OMNI}/v1/info", headers=h(t)).json()
check("分享模式关闭", info.get("sharing_mode") == "off", str(info.get("sharing_mode")))
summary()

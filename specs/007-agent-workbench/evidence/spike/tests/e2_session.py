"""E2 同会话与恢复（T010，REST / SSE 层）：两个客户端（助手 / 工作台）操作同一服务端会话；
先订阅流、再读快照、按条目 ID 去重；interrupt。"""
import json, threading, time
from common import *  # noqa: F403

def tok(): return user_token("engineer1")
agents = httpx.get(f"{OMNI}/v1/agents", headers=h(tok())).json()
items = agents.get("data", agents) if isinstance(agents, dict) else agents
gid = [a for a in items if a.get("name") == "genius"][0]["id"]
sid = httpx.post(f"{OMNI}/v1/sessions", headers=h(tok()), timeout=60, json={"agent_id": gid, "title": "e2", "host_type": "managed", "sandbox_provider": "kubernetes"}).json()["id"]
print("SESSION_ID", sid)

def stream(name, sink, stop):
    try:
        with httpx.stream("GET", f"{OMNI}/v1/sessions/{sid}/stream", headers={**h(tok()), "Accept": "text/event-stream"}, timeout=None) as r:
            sink.append(("__status__", r.status_code))
            for line in r.iter_lines():
                if stop.is_set(): break
                if line.startswith("data:"):
                    try: sink.append(json.loads(line[5:].strip()))
                    except Exception: sink.append(("raw", line[:80]))
    except Exception as e:  # noqa: BLE001
        sink.append(("__error__", repr(e)[:120]))

def msg(text): return {"type": "message", "data": {"role": "user", "content": [{"type": "input_text", "text": text}]}}
def ids_in(events):
    out = []
    for e in events:
        if isinstance(e, dict):
            it = e.get("item") or {}
            if isinstance(it, dict) and it.get("id"): out.append(it["id"])
            d = e.get("data") or {}
            if isinstance(d, dict) and d.get("item_id"): out.append(d["item_id"])
    return out
def items(): return httpx.get(f"{OMNI}/v1/sessions/{sid}/items", headers=h(tok()), params={"limit": 100, "order": "asc"}).json()["data"]
def snapshot(): return [i["id"] for i in items()]
def item_id_of(text, timeout=120):
    # v0.24：POST /events 返回 pending_id，runner 接收后才生成条目；按内容找到条目 ID
    for _ in range(timeout // 3):
        for i in items():
            if i.get("type") == "message" and i.get("role") == "user" and any(c.get("text") == text for c in i.get("content", [])):
                return i["id"]
        time.sleep(3)
    return None

A, stopA = [], threading.Event(); threading.Thread(target=stream, args=("A", A, stopA), daemon=True).start(); time.sleep(2)
r = httpx.post(f"{OMNI}/v1/sessions/{sid}/events", headers=h(tok()), json=msg("助手发出的第一条"), timeout=300)
check("助手发送消息", r.status_code == 202, str(r.status_code)); first_id = item_id_of("助手发出的第一条")
r = httpx.post(f"{OMNI}/v1/sessions/{sid}/events", headers=h(tok()), json=msg("工作台追问"), timeout=300)
check("另一客户端（工作台）在同一会话追问", r.status_code == 202, str(r.status_code)); second_id = item_id_of("工作台追问"); time.sleep(3)
types = sorted({e.get("type") for e in A if isinstance(e, dict)})
print("A 收到的事件类型", types)
for e in A:
    if isinstance(e, dict) and e.get("type") in ("session.input.consumed", "response.in_progress", "response.failed", "session.resource.created"):
        print("  SAMPLE", json.dumps(e, ensure_ascii=False)[:300])
check("流 A 收到两个客户端的消息", first_id in ids_in(A) and second_id in ids_in(A), f"A 中条目 {len(set(ids_in(A)))}")
snap = snapshot()
check("快照包含两条用户消息", first_id in snap and second_id in snap, f"快照条目 {len(snap)}")
# 恢复：新订阅只收实时事件（不回放），再读快照补齐，按 ID 去重
C, stopC = [], threading.Event(); threading.Thread(target=stream, args=("C", C, stopC), daemon=True).start(); time.sleep(2)
check("新订阅不回放历史（实时尾流）", first_id not in ids_in(C), f"C 初始条目 {len(ids_in(C))}")
snap2 = snapshot()
r = httpx.post(f"{OMNI}/v1/sessions/{sid}/events", headers=h(tok()), json=msg("恢复后的新消息"), timeout=300); third_id = item_id_of("恢复后的新消息"); time.sleep(3)
merged = list(dict.fromkeys(snap2 + ids_in(C)))
check("快照 + 实时按条目 ID 去重后无重复且含新消息", third_id in merged and len(merged) == len(set(merged)), f"合并 {len(merged)} 条")
final = snapshot()
check("合并结果中的条目都在最终快照中（无虚构条目）", set(merged) <= set(final), f"最终快照 {len(final)} 条")
# interrupt：发送后立即中断
r = httpx.post(f"{OMNI}/v1/sessions/{sid}/events", headers=h(tok()), json=msg("请长篇回答"), timeout=300)
ri = httpx.post(f"{OMNI}/v1/sessions/{sid}/events", headers=h(tok()), json={"type": "interrupt", "data": {}}, timeout=60)
check("interrupt 被接受", ri.status_code in (200, 202), f"{ri.status_code} {ri.text[:120]}")
time.sleep(8)
st = httpx.get(f"{OMNI}/v1/sessions/{sid}", headers=h(tok())).json().get("status")
ev = [e.get("type") for e in C if isinstance(e, dict)]
check("会话停止该轮（状态非 running，或收到 session.interrupted）", st != "running" or "session.interrupted" in ev, f"status={st} interrupted_event={'session.interrupted' in ev}")
stopA.set(); stopC.set()
summary()

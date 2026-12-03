"""E1 身份与授权（T009）。"""
import time
import jwt
from common import *  # noqa: F403

eng, adm = user_token("engineer1"), user_token("admin1")
c = claims(eng)
check("令牌含受众 contexture-omnigent", "contexture-omnigent" in (c["aud"] if isinstance(c["aud"], list) else [c["aud"]]), f"azp={c['azp']}")

me = httpx.get(f"{OMNI}/v1/me", headers=h(eng)).json()
check("/v1/me 识别为 engineer1 的 sub", str(me).find(c["sub"]) >= 0, str(me)[:120])

x = exchange(eng, "contexture-ai-gateway")
gw_tok = x.json().get("access_token") if x.status_code == 200 else None
check("令牌交换得到受众为网关的令牌", bool(gw_tok) and "contexture-omnigent" not in str(claims(gw_tok)["aud"]), f"{x.status_code}")
for name, hdr in [("无令牌", {}), ("伪造 X-Forwarded-Email", {"X-Forwarded-Email": "admin1@example.com"}),
                  ("签名无效", h(eng[:-6] + "AAAAAA")),
                  ("受众不符（无 contexture-omnigent）", h(gw_tok)),
                  ("HS256 自签（alg 混淆）", h(jwt.encode({"sub": c["sub"], "aud": "contexture-omnigent", "iss": c["iss"], "exp": int(time.time()) + 300}, "x", algorithm="HS256"))),
                  ("已过期", h(jwt.encode({"sub": c["sub"], "aud": "contexture-omnigent", "iss": c["iss"], "exp": 1}, "x", algorithm="HS256")))]:
    r = httpx.get(f"{OMNI}/v1/sessions", headers=hdr)
    check(f"{name} → 401", r.status_code == 401, str(r.status_code))

info = httpx.get(f"{OMNI}/v1/info", headers=h(eng)).json()
check("非单用户模式、分享关闭（v0.24 /v1/info 不再返回认证方式）", info.get("single_user") is False and info.get("sharing_mode") == "off" and not info.get("public_sharing_enabled"), str({k: info.get(k) for k in ("single_user", "sharing_mode", "public_sharing_enabled")}))

agents = httpx.get(f"{OMNI}/v1/agents", headers=h(eng)).json()
items = agents.get("data", agents.get("agents", agents)) if isinstance(agents, dict) else agents
genius = [a for a in items if a.get("name") == "genius"]
check("Genius 已作为内置 Agent 登记", bool(genius), f"可见 Agent 数={len(items)}")
gid = genius[0]["id"] if genius else None

r = httpx.post(f"{OMNI}/v1/sessions", headers=h(eng), json={"agent_id": gid, "title": "e1-engineer", "host_type": "managed", "sandbox_provider": "kubernetes"})
check("engineer1 创建会话", r.status_code in (200, 201), f"{r.status_code} {r.text[:200]}")
sid = r.json().get("id") if r.status_code in (200, 201) else None
if sid:
    lst = httpx.get(f"{OMNI}/v1/sessions", headers=h(adm), params={"visibility": "mine"}).json()
    check("admin1 的列表看不到 engineer1 的会话", sid not in str(lst))
    for m, path in [("GET", f"/v1/sessions/{sid}"), ("GET", f"/v1/sessions/{sid}/items"), ("POST", f"/v1/sessions/{sid}/events")]:
        r2 = httpx.request(m, f"{OMNI}{path}", headers=h(adm), json={"type": "message", "content": "x"} if m == "POST" else None)
        check(f"admin1 {m} {path.replace(sid, '{id}')} 被拒", r2.status_code in (403, 404), str(r2.status_code))
    r3 = httpx.get(f"{OMNI}/v1/sessions/{sid}", headers=h(eng))
    check("engineer1 可读自己的会话", r3.status_code == 200, str(r3.status_code))
    print("SESSION_ID", sid)
summary()

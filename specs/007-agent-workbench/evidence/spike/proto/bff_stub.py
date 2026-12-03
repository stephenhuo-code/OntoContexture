"""007 实验桩（E4）：模拟 BFF 的 POST /bff/internal/v1/agent-subject-token。非生产代码。

- 调用方须携带 runner 的服务端令牌；桩以该令牌调用 Omnigent GET /v1/me 核验，得到会话所有者 sub；
- 按 sub 找到该用户的“登录会话”（实验中以密码模式为测试用户取令牌模拟），返回主体令牌；
- POST /_logout/{username} 模拟用户退出：之后该用户的请求返回 401。
"""
import os

import httpx
from fastapi import FastAPI, HTTPException, Request

OMNI = os.environ["OMNI"]
TOKEN_URL = os.environ["TOKEN_URL"]
USERS = ["engineer1", "admin1"]
app = FastAPI()
logged_out: set[str] = set()


def _password_token(user: str) -> str:
    r = httpx.post(TOKEN_URL, data={"grant_type": "password", "client_id": "spike-007-tester",
                   "client_secret": os.environ["TESTER_SECRET"], "username": user, "password": user})
    r.raise_for_status()
    return r.json()["access_token"]


def _sub_of(tok: str) -> str:
    import base64, json
    p = tok.split(".")[1]; p += "=" * (-len(p) % 4)
    return json.loads(base64.urlsafe_b64decode(p))["sub"]


@app.post("/bff/internal/v1/agent-subject-token")
async def subject_token(request: Request) -> dict[str, str]:
    auth = request.headers.get("authorization", "")
    async with httpx.AsyncClient() as c:
        me = await c.get(f"{OMNI}/v1/me", headers={"Authorization": auth})
    if me.status_code != 200:
        raise HTTPException(401, "auth.session_expired")
    sub = me.json().get("user_id")
    for user in USERS:
        tok = _password_token(user)
        if _sub_of(tok) == sub:
            if user in logged_out:
                raise HTTPException(401, "auth.session_expired")
            print(f"subject token issued for {user}", flush=True)
            return {"subject_token": tok}
    raise HTTPException(401, "auth.session_expired")


@app.post("/_logout/{user}")
async def logout(user: str) -> dict[str, str]:
    logged_out.add(user)
    return {"logged_out": user}


@app.post("/_login/{user}")
async def login(user: str) -> dict[str, str]:
    logged_out.discard(user)
    return {"logged_in": user}

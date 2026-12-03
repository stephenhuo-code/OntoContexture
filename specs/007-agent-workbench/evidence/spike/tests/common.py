"""实验脚本公共部分：取令牌、调用 Omnigent。只打印结论与非敏感字段，不打印令牌。"""
import base64, json, os, sys, time
import httpx

TOKEN_URL = os.environ["TOKEN_URL"]
OMNI = os.environ["OMNI"]
GATEWAY = os.environ.get("GATEWAY", "")
RESULTS: list[tuple[str, bool, str]] = []


def claims(tok: str) -> dict:
    p = tok.split(".")[1]; p += "=" * (-len(p) % 4)
    return json.loads(base64.urlsafe_b64decode(p))


def user_token(user: str) -> str:
    r = httpx.post(TOKEN_URL, data={"grant_type": "password", "client_id": "spike-007-tester",
        "client_secret": os.environ["TESTER_SECRET"], "username": user, "password": user, "scope": "openid"})
    r.raise_for_status(); return r.json()["access_token"]


def exchange(subject: str, audience: str) -> httpx.Response:
    return httpx.post(TOKEN_URL, data={"grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
        "client_id": "spike-007-agent", "client_secret": os.environ["AGENT_SECRET"],
        "subject_token": subject, "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
        "audience": audience, "requested_token_type": "urn:ietf:params:oauth:token-type:access_token"})


def h(tok: str | None) -> dict:
    return {"Authorization": f"Bearer {tok}"} if tok else {}


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail)); print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)


def summary() -> None:
    bad = [n for n, ok, _ in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(bad)}/{len(RESULTS)} passed", flush=True)
    sys.exit(1 if bad else 0)

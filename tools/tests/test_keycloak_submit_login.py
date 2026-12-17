"""044 T033：测试登录辅助函数兼容单页与“先用户名、后密码”两页登录（本地模拟，不需要 Docker）。"""

import httpx
from support.keycloak import submit_login

AUTH = "http://kc/realms/r/protocol/openid-connect/auth?client_id=c"
FORM = '<form action="http://kc/{path}?x=1&amp;y=2">{fields}</form>'
USER = '<input id="username" name="username">'
PASS = '<input id="password" name="password">'


def browser(two_page: bool, posts: list[dict[str, str]]) -> httpx.Client:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.method == "GET":
            fields = USER if two_page else USER + PASS
            return httpx.Response(200, text=FORM.format(path="step1", fields=fields))
        posts.append({"path": req.url.path, **dict(httpx.QueryParams(req.content.decode()))})
        if two_page and req.url.path == "/step1":
            return httpx.Response(200, text=FORM.format(path="step2", fields=PASS))
        return httpx.Response(302, headers={"Location": "http://app/callback?code=c1"})

    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)


def test_single_page_login() -> None:
    posts: list[dict[str, str]] = []
    assert submit_login(AUTH, "u", "p", browser=browser(False, posts)).endswith("code=c1")
    assert posts == [{"path": "/step1", "username": "u", "password": "p"}]


def test_two_page_login_posts_password_to_second_form() -> None:
    posts: list[dict[str, str]] = []
    assert submit_login(AUTH, "u", "p", browser=browser(True, posts)).endswith("code=c1")
    assert posts == [
        {"path": "/step1", "username": "u", "password": "p"},
        {"path": "/step2", "password": "p"},
    ]

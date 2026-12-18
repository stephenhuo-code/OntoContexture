from my_data_samples import BASE, TABLE, client


def test_get_requires_session_and_trusted_scope() -> None:
    path = f"{BASE}/tables/{TABLE}/follow"
    assert client(cookie=False).get(path).status_code == 401
    assert client().get(path).status_code == 503
    assert client().get(path + "?userId=other").status_code == 422
    assert client().request("GET", path, json={"userId": "other"}).status_code == 422
    assert client().get(BASE + "/tables/not-a-uuid/follow").status_code == 422

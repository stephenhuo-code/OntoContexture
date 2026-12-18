from my_data_samples import BASE, TABLE, client


def test_put_requires_session_and_trusted_scope() -> None:
    path = f"{BASE}/tables/{TABLE}/follow"
    assert client(cookie=False).put(path).status_code == 401
    assert client().put(path).status_code == 503
    assert client().put(path + "?userId=other").status_code == 422
    assert client().request("PUT", path, json={"userId": "other"}).status_code == 422
    assert client().put(BASE + "/tables/not-a-uuid/follow").status_code == 422

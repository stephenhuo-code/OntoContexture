from my_data_samples import BASE, TABLE, client


def test_delete_requires_session_and_trusted_scope() -> None:
    path = f"{BASE}/tables/{TABLE}/follow"
    assert client(cookie=False).delete(path).status_code == 401
    assert client().delete(path).status_code == 503
    assert client().delete(path + "?userId=other").status_code == 422
    assert client().request("DELETE", path, json={"userId": "other"}).status_code == 422
    assert client().delete(BASE + "/tables/not-a-uuid/follow").status_code == 422

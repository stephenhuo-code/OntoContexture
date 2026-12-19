from my_data_samples import BASE, TABLE, client


def test_put_requires_session_and_trusted_scope() -> None:
    path = f"{BASE}/tables/{TABLE}/follow"
    assert client(cookie=False).put(path).status_code == 401
    assert client().put(path).status_code == 503
    assert client().put(path + "?userId=other").status_code == 422
    assert client().request("PUT", path, json={"userId": "other"}).status_code == 422
    assert client().put(BASE + "/tables/not-a-uuid/follow").status_code == 422


def test_ownership_and_verified_absence_cannot_enable_g4() -> None:
    from typing import cast

    from fastapi import FastAPI
    from my_data_samples import TrustedRead

    gate = TrustedRead()
    gate.row["_source"]["followers"] = []
    c = client()
    cast(FastAPI, c.app).state.services.my_data = gate
    path = f"{BASE}/tables/{TABLE}/follow"
    assert c.get(path).json() == {"following": False, "indexStatus": "synced"}
    gate.params.clear()
    denied = c.put(path)
    assert denied.status_code == 503 and denied.json()["code"] == "mydata.unconfigured"
    assert "relation" not in denied.json() and not gate.params

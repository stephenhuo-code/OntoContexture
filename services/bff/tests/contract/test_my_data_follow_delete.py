from my_data_samples import BASE, TABLE, client


def test_delete_requires_session_and_trusted_scope() -> None:
    path = f"{BASE}/tables/{TABLE}/follow"
    assert client(cookie=False).delete(path).status_code == 401
    assert client().delete(path).status_code == 503
    assert client().delete(path + "?userId=other").status_code == 422
    assert client().request("DELETE", path, json={"userId": "other"}).status_code == 422
    assert client().delete(BASE + "/tables/not-a-uuid/follow").status_code == 422


def test_non_owner_may_read_current_relation_but_never_remove_without_g4() -> None:
    from typing import cast

    from fastapi import FastAPI
    from my_data_samples import ME, TrustedRead

    from contexture_bff.adapters.om_my_data import Scope

    gate = TrustedRead()
    gate.entity.update(owners=[], followers=[{"id": ME}])
    gate.scope = Scope(ME, (), frozenset({TABLE}), None)
    c = client()
    cast(FastAPI, c.app).state.services.my_data = gate
    path = f"{BASE}/tables/{TABLE}/follow"
    assert c.get(path).json()["following"] is True
    gate.params.clear()
    denied = c.delete(path)
    assert denied.status_code == 503 and denied.json()["code"] == "mydata.unconfigured"
    assert "relation" not in denied.json() and not gate.params

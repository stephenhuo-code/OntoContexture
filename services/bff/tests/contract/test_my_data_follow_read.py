from my_data_samples import BASE, TABLE, client


def test_get_requires_session_and_trusted_scope() -> None:
    path = f"{BASE}/tables/{TABLE}/follow"
    assert client(cookie=False).get(path).status_code == 401
    assert client().get(path).status_code == 503
    assert client().get(path + "?userId=other").status_code == 422
    assert client().request("GET", path, json={"userId": "other"}).status_code == 422
    assert client().get(BASE + "/tables/not-a-uuid/follow").status_code == 422


def test_relation_and_receipt_match_openapi() -> None:
    import pytest
    from contract_helpers import check
    from pydantic import ValidationError

    from contexture_bff.api.my_data import Receipt, Relation

    for actual, index in [(True, "synced"), (False, "lagging"), (None, "unknown")]:
        raw = {"following": actual, "indexStatus": index}
        relation = Relation.model_validate(raw)
        check(relation.model_dump(by_alias=True), "MyDataRelation")
        for status in ("completed", "pending_approval", "in_progress"):
            receipt = Receipt.model_validate({"outcome": {"status": status}, "relation": raw})
            check(receipt.model_dump(by_alias=True, exclude_unset=True), "MyDataReceipt")
    for invalid in [
        {"following": 1, "indexStatus": "synced"},
        {"following": None, "indexStatus": "synced"},
        {"following": True, "indexStatus": "sent"},
    ]:
        with pytest.raises(ValidationError):
            Relation.model_validate(invalid)
    with pytest.raises(ValidationError):
        Receipt.model_validate({"outcome": {"status": "completed"}})


def test_current_scope_only_and_no_proof_transport_on_writes() -> None:
    from typing import cast

    from fastapi import FastAPI
    from my_data_samples import ME, OTHER, TrustedRead

    from contexture_bff.adapters.om_my_data import Scope

    gate = TrustedRead()
    c = client()
    app = cast(FastAPI, c.app)
    app.state.services.my_data = gate
    path = f"{BASE}/tables/{TABLE}/follow"
    gate.entity["owners"] = []
    assert c.get(path).status_code == 404
    assert c.get(f"{BASE}/tables/{OTHER}/follow").status_code == 404
    for raw in ["forged", "expired", "wrong-session", "wrong-table"]:
        headers = {"X-My-Data-Recheck": raw}
        denied = c.get(path, headers=headers)
        assert denied.status_code == 404 and "following" not in denied.text
        for method in ["PUT", "DELETE"]:
            assert c.request(method, path, headers=headers).status_code == 422
    gate.entity["followers"] = [{"id": ME}]
    gate.scope = Scope(ME, (), frozenset({TABLE}), "other")
    assert c.get(path).status_code == 503
    gate.scope = Scope(ME, (), frozenset({TABLE}), None)
    assert c.get(path).json() == {"following": True, "indexStatus": "unknown"}
    gate.denied = True
    assert c.get(path).status_code == 403
    ops = app.openapi()["paths"][BASE + "/tables/{tableId}/follow"]
    for method in ("get", "put", "delete"):
        headers = [p["name"] for p in ops[method]["parameters"] if p["in"] == "header"]
        assert ("X-My-Data-Recheck" in headers) == (method == "get")


def test_authoritative_relationship_and_independent_index_after_reentry() -> None:
    from typing import cast

    from fastapi import FastAPI
    from my_data_samples import ME, TrustedRead

    from contexture_bff.adapters.om_my_data import Scope

    gate = TrustedRead()
    path = f"{BASE}/tables/{TABLE}/follow"
    c = client()
    cast(FastAPI, c.app).state.services.my_data = gate
    for following in (True, False):
        gate.scope = Scope(ME, (), frozenset({TABLE} if following else ()), None)
        gate.entity["followers"] = [{"id": ME}] if following else []
        for status, followers in (
            ("lagging", [] if following else [ME]),
            ("unknown", None),
            ("synced", [ME] if following else []),
        ):
            gate.row["_source"]["followers"] = followers
            gate.params.clear()
            result = c.get(path)
            assert result.json() == {"following": following, "indexStatus": status}
            assert result.headers["cache-control"] == "private, no-store"
            direct, index = gate.params
            assert direct["fields"] == "followers,owners,domains"
            assert TABLE in index["query_filter"] and "followers" not in index["query_filter"]
    gate.scope = Scope(ME, (), None, None)
    assert c.get(path).json() == {"following": None, "indexStatus": "unknown"}
    gate.params.clear()
    gate.entity["owners"] = []
    other = client()
    cast(FastAPI, other.app).state.services.my_data = gate
    hidden = other.get(path, headers={"X-My-Data-Recheck": "old-session"})
    assert hidden.status_code == 404 and "following" not in hidden.text
    assert len(gate.params) == 1


def test_each_operation_rechecks_personal_authority_without_retry_or_disclosure() -> None:
    from typing import cast

    from fastapi import FastAPI
    from my_data_samples import TrustedRead

    from contexture_bff.adapters.om_my_data import Scope
    from contexture_core.auth import RequestContext

    class SlowAuthority(TrustedRead):
        calls = 0

        async def authorize(self, ctx: RequestContext) -> Scope:
            self.calls += 1
            raise TimeoutError

    path = f"{BASE}/tables/{TABLE}/follow"
    for method in ("GET", "PUT", "DELETE"):
        c = client()
        app = cast(FastAPI, c.app)
        gate = TrustedRead()
        app.state.services.my_data = gate
        assert c.get(path).status_code == 200
        gate.params.clear()
        gate.denied = True
        denied = c.request(method, path)
        assert denied.status_code == 403 and not gate.params
        timeout = SlowAuthority()
        app.state.services.my_data = timeout
        failed = c.request(method, path)
        assert timeout.calls == 1 and not timeout.params
        assert failed.status_code == 504
        for response in (denied, failed):
            assert response.headers["cache-control"] == "private, no-store"
            assert response.json()["trace_id"]
            assert not {"relation", "following", "outcome", "indexStatus"} & response.json().keys()

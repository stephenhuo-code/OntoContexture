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

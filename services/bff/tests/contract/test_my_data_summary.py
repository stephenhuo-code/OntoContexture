from my_data_samples import BASE, TABLE, client


def test_invalid_refs() -> None:
    c = client()
    for ref in (
        {"entityType": "table", "id": "bad", "fqn": "x"},
        {"entityType": "tableColumn", "id": "x", "fqn": "x"},
        {"entityType": "tableColumn", "id": "y", "fqn": "x", "parentTableId": TABLE},
        {"entityType": "table", "id": TABLE, "fqn": "x", "parentTableId": TABLE},
    ):
        r = c.post(BASE + "/summary", json={"search": {"tab": "owned", "page": 1}, "asset": ref})
        assert r.status_code == 422

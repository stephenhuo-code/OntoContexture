from contract_helpers import check
from my_data_samples import BASE, client


def test_stats_never_accept_selection() -> None:
    c = client()
    assert c.get(BASE + "/stats?keyword=x").status_code == 422
    assert c.request("GET", BASE + "/stats", json={}).status_code == 422
    check({"total": None, "table": 10001, "database": 0}, "MyDataStats")


def test_required_counts_reject_bool_negative_and_omission() -> None:
    import pytest
    from pydantic import ValidationError

    from contexture_bff.app.my_data import Stats

    valid = {"total": None, "table": 0, "database": 10001}
    assert Stats.model_validate(valid).model_dump() == valid
    for bad in (valid | {"total": -1}, valid | {"database": True}, {"table": 3}):
        with pytest.raises(ValidationError):
            Stats.model_validate(bad)

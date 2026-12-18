from contract_helpers import check
from my_data_samples import BASE, client


def test_stats_never_accept_selection() -> None:
    c = client()
    assert c.get(BASE + "/stats?keyword=x").status_code == 422
    assert c.request("GET", BASE + "/stats", json={}).status_code == 422
    check({"total": None, "table": 10001, "database": 0}, "MyDataStats")

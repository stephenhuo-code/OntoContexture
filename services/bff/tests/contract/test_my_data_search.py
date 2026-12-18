from typing import Any

import pytest
from my_data_samples import BASE, client


@pytest.mark.parametrize(
    "fields",
    [
        {"page": 0},
        {"page": 401},
        {"page": 2},
        {"page": True},
        {"priorPrefix": "a" * 64},
        {"keyword": "界" * 201},
        {"type": "user"},
        {"type": None},
        {"tab": "all"},
        {"userId": "other"},
        {"domain": "b"},
    ],
)
def test_criteria(fields: dict[str, Any]) -> None:
    r = client().post(BASE + "/search", json={"tab": "owned", "page": 1, **fields})
    assert r.status_code == 422
    assert "界" not in r.text


def test_valid_but_unconfigured() -> None:
    for tab in ("owned", "following"):
        r = client().post(
            BASE + "/search",
            json={
                "tab": tab,
                "page": 400,
                "priorPrefix": "a" * 64,
                "keyword": " " + "界" * 200 + " ",
            },
        )
        assert r.status_code == 503

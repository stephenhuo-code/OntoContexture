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


def test_page_contract_requires_credible_end_and_valid_prefix() -> None:
    import jsonschema
    from contract_helpers import check

    end = {"items": [], "issues": [], "more": False, "pageState": "end", "overflow": False}
    check(end, "MyDataPage")
    check(end | {"overflow": True}, "MyDataPage")
    check(
        end | {"pageState": "interrupted", "overflow": None, "stopReason": "incomplete"},
        "MyDataPage",
    )
    for bad in (
        end | {"more": True},
        end | {"overflow": None},
        end | {"pageState": "interrupted"},
        end | {"prefix": "0" * 64},
        end | {"items": [{}] * 26},
    ):
        with pytest.raises(jsonschema.ValidationError):
            check(bad, "MyDataPage")


async def test_unauthorized_and_upstream_failures_do_not_publish_a_page() -> None:
    from bff_fakes import user_context
    from my_data_samples import ME, TYPES

    from contexture_bff.adapters.om_my_data import Evidence, Scope
    from contexture_bff.app.my_data import MyData, Search
    from contexture_core.errors import ContextureError

    class Failing:
        verified = frozenset(TYPES)
        evidence = Evidence(ownership=verified, mixed=True, stable=verified)
        status = 502

        async def authorize(self, ctx: Any) -> Scope:
            return Scope(ME, (), frozenset(), None)

        async def read(self, ctx: Any, path: str, params: dict[str, Any]) -> dict[str, Any]:
            raise ContextureError("upstream.unavailable", "private body", status_code=self.status)

    access = Failing()
    ctx = user_context()
    reader = MyData(access, ctx, await access.authorize(ctx))
    for status in (403, 502, 503, 504):
        access.status = status
        with pytest.raises(ContextureError) as e:
            await reader.search(Search(tab="owned", page=1))
        assert e.value.status_code == status
        assert "private body" not in str(e.value)

"""047/048 同组同主体对照。仅验证公共规则在内存内的实际输出。"""

import json
from typing import Any
from uuid import UUID

import pytest

from contexture_bff.adapters.om_client import apply_domain_rule
from contexture_bff.adapters.om_my_data import Scope, owned_by_scope
from contexture_bff.adapters.om_search import ENTITY_TYPES
from contexture_bff.app.member_assets import KINDS, Incomplete, in_scope, owned

G, H, U = (str(UUID(int=i)) for i in range(10, 13))


@pytest.mark.parametrize(
    ("owner_type", "owner_id", "expected"),
    [("team", G, True), ("team", H, False), ("user", G, False)],
)
def test_same_group_ownership(owner_type: str, owner_id: str, expected: bool) -> None:
    scope = Scope(user=U, teams=(G,), followed_tables=frozenset(), domain="D")
    owners = [
        {"type": owner_type, "id": owner_id, "name": "同名"},
        {"type": "team", "id": H, "name": "同名"},
    ]
    assert owned(owners, G) is expected
    assert owned_by_scope({"owners": owners}, scope) is expected
    personal = [{"type": "user", "id": U}]
    assert owned_by_scope({"owners": personal}, scope) and not owned(personal, G)
    assert not owned([], G)
    assert set(ENTITY_TYPES) - {"tableColumn"} == KINDS


def test_group_domain_not_pure_tag() -> None:
    original = {
        "query": {
            "bool": {
                "must_not": [{"term": {"deleted": True}}],
                "must": [{"term": {"owners.id": G}}],
            }
        }
    }

    def apply(index: str) -> dict[str, Any]:
        params, _ = apply_domain_rule(
            "GET",
            "/search/query",
            {"index": index, "query_filter": json.dumps(original)},
            None,
            "D",
            "auto",
        )
        assert params
        return json.loads(params["query_filter"])["query"]["bool"]

    assert apply("tag_search_index") == original["query"]["bool"]
    for index in ("dataAsset", "knowledge_page_search_index,tag_search_index"):
        filtered = apply(index)
        assert filtered["must_not"] == original["query"]["bool"]["must_not"]
        assert len(filtered["must"]) == 2
        assert filtered["must"][0] == original["query"]["bool"]["must"][0]
        should = filtered["must"][1]["bool"]["should"]
        assert {"term": {"domains.fullyQualifiedName": "D"}} in should
        assert {"prefix": {"domains.fullyQualifiedName": "D."}} in should
        if index != "dataAsset":
            assert any("page" in str(option) for option in should)
    assert not in_scope({"entityType": "tag", "domains": []}, "D")
    assert in_scope({"entityType": "page", "domains": []}, "D")
    with pytest.raises(Incomplete):
        in_scope({"entityType": "page"}, "D")


@pytest.mark.parametrize(
    "bad", [{"type": "team", "id": "bad"}, {"type": "user", "id": G, "deleted": "true"}]
)
def test_invalid_owner_evidence_not_proof_of_absence(bad: dict[str, str]) -> None:
    with pytest.raises(Incomplete):
        owned([bad], G)


@pytest.mark.parametrize(
    ("kind", "domain", "expected"),
    [
        ("table", "D", True),
        ("table", "D.sub", True),
        ("table", "D2", False),
        ("table", None, False),
        ("page", None, True),
        ("page", "other", False),
    ],
)
def test_same_scope_as_my_data(kind: str, domain: str | None, expected: bool) -> None:
    from contexture_bff.adapters.om_my_data import in_domain

    scope = Scope(user=U, teams=(G,), followed_tables=frozenset({H}), domain="D")
    item = {
        "entityType": kind,
        "domains": [{"fullyQualifiedName": domain}] if domain else [],
        "owners": [{"type": "team", "id": G}],
    }
    assert in_scope(item, "D") is expected
    assert in_domain(item, scope, kind) is expected
    assert owned(item["owners"], G) and owned_by_scope(item, scope)
    assert not owned([{"type": "team", "id": H}], G)


@pytest.mark.parametrize("fqn", ["", "  ", "D."])
def test_invalid_domain_cannot_confirm_empty_or_match(fqn: str) -> None:
    with pytest.raises(Incomplete):
        in_scope({"entityType": "page", "domains": [{"fullyQualifiedName": fqn}]}, "D")


def test_personal_follow_is_not_group_ownership() -> None:
    scope = Scope(user=U, teams=(G,), followed_tables=frozenset({H}), domain="D")
    item = {"id": H, "entityType": "table", "followers": [{"id": U, "type": "user"}], "owners": []}
    assert scope.followed_tables is not None
    assert H in scope.followed_tables
    assert not owned(item["owners"], G) and not owned_by_scope(item, scope)

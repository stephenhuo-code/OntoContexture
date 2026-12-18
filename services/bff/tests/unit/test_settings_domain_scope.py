import json

import pytest

from contexture_bff.adapters.om_client import apply_domain_rule
from contexture_core.errors import ContextureError


@pytest.mark.parametrize(
    "path",
    [
        "/permissions",
        "/permissions/user",
        "/permissions/team",
        "/permissions/type",
        "/permissions/debug/me",
        "/users",
        "/teams",
        "/metadata/types",
    ],
)
def test_directory(path: str) -> None:
    q = {"category": "field", "after": "x"} if path == "/metadata/types" else {"limit": 2}
    params, _ = apply_domain_rule("GET", path, q, None, "d", "auto")
    assert params == q
    params, _ = apply_domain_rule(
        "GET", "/metadata/types", {"category": "entity"}, None, "d", "auto"
    )
    assert params and params["domain"] == "d"


@pytest.mark.parametrize(
    ("method", "path", "key"),
    [
        ("GET", "/search/query", "query_filter"),
        ("POST", "/search/query", "queryFilter"),
        ("GET", "/search/aggregate", "q"),
        ("GET", "/search/entityTypeCounts", "query_filter"),
    ],
)
def test_mixed(method: str, path: str, key: str) -> None:
    q = {
        "index": "knowledge_page_search_index,table_search_index",
        key: '{"query":{"bool":{"should":[{"term":{"x":1}}]}}}',
    }
    p, b = apply_domain_rule(method, path, q, q, "d", "auto")
    result = p if method == "GET" else b
    assert result
    data = json.loads(result[key])["query"]["bool"]
    assert data["minimum_should_match"] == 1
    assert data["must"][-1]["bool"]["should"][-1]["bool"]["must"] == [
        {"term": {"entityType": "page"}}
    ]
    q[key] = "invalid"
    with pytest.raises(ContextureError):
        apply_domain_rule(method, path, q, q, "d", "auto")

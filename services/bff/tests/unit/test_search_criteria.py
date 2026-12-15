"""006 条件翻译：SearchCriteria → OM /v1/search/query 参数（research R2、R5；FR-019）。"""

import json
from typing import Any

import pytest

from contexture_bff.adapters.om_search import (
    BROWSE_ROOTS,
    ENTITY_TYPES,
    FACETS,
    NONE_DIMENSIONS,
    SORT_FIELDS,
    build_query_filter,
    escape_keyword,
    index_for,
    parse_criteria,
    query_params,
)
from contexture_core.errors import ContextureError


def _err(raw: dict[str, Any]) -> ContextureError:
    with pytest.raises(ContextureError) as ei:
        parse_criteria(raw)
    return ei.value


def test_defaults() -> None:
    c = parse_criteria({})
    assert (c.keyword, c.scope, c.entity_type, c.page, c.page_size) == ("", None, None, 1, 15)
    assert (c.sort_field, c.sort_order) == ("popularity", "desc")


def test_keyword_trim_length_and_match_all() -> None:
    assert parse_criteria({"keyword": "  工单  "}).keyword == "工单"
    assert escape_keyword("") == "*"
    assert _err({"keyword": "x" * 201}).code == "search.invalid_criteria"


@pytest.mark.parametrize("ch", list('+-=&|><!(){}[]^"~*?:\\/'))
def test_reserved_characters_are_escaped(ch: str) -> None:
    assert escape_keyword(f"a{ch}b") == f"a\\{ch}b"


def test_uppercase_operators_become_plain_words() -> None:
    assert escape_keyword("work AND order OR NOT x") == "work and order or not x"
    assert escape_keyword("ANDROID") == "ANDROID"


def test_index_priority_and_whitelist() -> None:
    assert index_for(parse_criteria({})) == "dataAsset"
    assert index_for(parse_criteria({"scope": "glossaryTerm"})) == "glossaryTerm"
    assert index_for(parse_criteria({"scope": "table", "entityType": "table"})) == "table"
    assert len(ENTITY_TYPES) == 24 and "tableColumn" in ENTITY_TYPES
    assert _err({"scope": "databaseService"}).code == "search.invalid_criteria"
    assert (_err({"scope": "table", "entityType": "tag"}).details or {})["field"] == "entityType"


def test_query_filter_always_excludes_deleted() -> None:
    must = build_query_filter(parse_criteria({}))["query"]["bool"]["must"]
    assert {"term": {"deleted": False}} in must


def test_sort_mapping_and_params() -> None:
    assert SORT_FIELDS == {
        "popularity": "totalVotes",
        "name": "displayName.keyword",
        "relevance": "_score",
        "updatedAt": "updatedAt",
    }
    c = parse_criteria(
        {"keyword": "工单", "sort": {"field": "name", "order": "asc"}, "page": 3, "pageSize": 25}
    )
    p = query_params(c)
    assert p["q"] == "工单"
    assert p["index"] == "dataAsset"
    assert (p["from"], p["size"]) == (50, 25)
    assert (p["sort_field"], p["sort_order"]) == ("displayName.keyword", "asc")
    assert p["deleted"] == "false" and p["track_total_hits"] == "true"
    assert json.loads(p["query_filter"])["query"]["bool"]["must"][0] == {"term": {"deleted": False}}


@pytest.mark.parametrize("size", [0, 20, 100])
def test_page_size_whitelist(size: int) -> None:
    assert (_err({"pageSize": size}).details or {})["field"] == "pageSize"


def test_result_window() -> None:
    assert parse_criteria({"page": 200, "pageSize": 50}).page == 200
    e = _err({"page": 668, "pageSize": 15})
    assert (e.code, e.status_code) == ("search.window_exceeded", 422)
    assert _err({"page": 0}).code == "search.invalid_criteria"


# 031 C4：OM 2.1.1 对 query_filter 做形状校验，不合法时返回 400（不再静默忽略）。
# 以下为 QueryFilterShape.requireQueryDsl（2.1.1-release）的等价实现，用于检查 BFF 生成的全部 DSL。
_BOOL_CLAUSES = ("must", "should", "filter", "must_not")


def _clause_value(v: Any) -> bool:
    return isinstance(v, dict) or (isinstance(v, list) and all(isinstance(e, dict) for e in v))


def _children_ok(v: Any) -> bool:
    if isinstance(v, dict):
        return _clauses_ok(v)
    if isinstance(v, list):
        return all(_clauses_ok(e) for e in v if isinstance(e, dict))
    return True


def _clauses_ok(node: dict[str, Any]) -> bool:
    for key, value in node.items():
        if key == "bool" and not (
            isinstance(value, dict)
            and all(_clause_value(c) for k, c in value.items() if k in _BOOL_CLAUSES)
        ):
            return False
        if not _children_ok(value):
            return False
    return True


def require_query_dsl(text: str) -> None:
    root = json.loads(text)
    query = root.get("query", root) if isinstance(root, dict) else root
    assert isinstance(query, dict) and _clauses_ok(query), text


def test_om_shape_checker_rejects_malformed_bool() -> None:
    with pytest.raises(AssertionError):
        require_query_dsl('{"query": {"bool": {"must": "x"}}}')
    with pytest.raises(AssertionError):
        require_query_dsl('{"query": {"bool": {"must": [1]}}}')
    require_query_dsl('{"query": {"bool": {"must_not": {"exists": {"field": "a"}}}}}')


ALL_FILTERS = {
    dim: {"values": ["v1", "v2"], "includeNone": dim in NONE_DIMENSIONS} for dim in FACETS
}


@pytest.mark.parametrize("exclude", [None, *FACETS])
def test_every_generated_query_filter_passes_om_shape_check(exclude: str | None) -> None:
    c = parse_criteria({"entityType": "table", "keyword": "工单", "filters": ALL_FILTERS})
    require_query_dsl(json.dumps(build_query_filter(c, exclude=exclude), ensure_ascii=False))
    require_query_dsl(query_params(c)["query_filter"])


@pytest.mark.parametrize("root", list(BROWSE_ROOTS))
def test_browse_query_filters_pass_om_shape_check(root: str) -> None:
    levels = BROWSE_ROOTS[root][2]
    path = [{"level": "root", "value": root}] + [
        {"level": lvl, "value": f"x-{i}"} for i, lvl in enumerate(levels)
    ]
    c = parse_criteria({"browsePath": path})
    for depth in range(len(path) + 1):
        browse = tuple((p["level"], p["value"]) for p in path[:depth])
        require_query_dsl(json.dumps(build_query_filter(c, browse=browse), ensure_ascii=False))

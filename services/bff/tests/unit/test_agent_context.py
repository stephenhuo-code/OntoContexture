"""T043：页面上下文前缀的拼装与解析（data-model「页面上下文前缀」，FR-006 / FR-007）。"""

import pytest

from contexture_bff.agent_context import (
    PageContext,
    compose_message,
    parse_message,
)
from contexture_core.errors import ContextureError

CTX = PageContext(
    entity_type="table", fqn="mock-mes.default.mes.work_order", display_name="生产工单"
)


def test_compose_with_context() -> None:
    text = compose_message("这张表有哪些字段？", CTX)
    assert (
        text
        == "[页面上下文] 数据表 生产工单 · mock-mes.default.mes.work_order\n\n这张表有哪些字段？"
    )


def test_compose_without_context() -> None:
    assert compose_message("你好", None) == "你好"


def test_roundtrip() -> None:
    ctx, user_text = parse_message(compose_message("问题\n第二行", CTX))
    assert ctx == CTX
    assert user_text == "问题\n第二行"


def test_parse_plain_message() -> None:
    assert parse_message("普通问题") == (None, "普通问题")


def test_user_typed_prefix_not_misread() -> None:
    fake = "[页面上下文] 数据表 伪造 · a.b.c"
    # 附带上下文时，用户文字从第三行开始
    ctx, user_text = parse_message(compose_message(fake, CTX))
    assert ctx == CTX and user_text == fake
    # 不附带上下文时，用户文字被下移一行，不会被识别为上下文
    composed = compose_message(fake, None)
    assert parse_message(composed) == (None, fake)
    # 第二行之后出现同样文字不识别
    assert parse_message("你好\n" + fake) == (None, "你好\n" + fake)


@pytest.mark.parametrize(
    "first_line",
    [
        "[页面上下文] 未知类型 名称 · a.b",
        "[页面上下文] 数据表 名称 a.b",
        "[页面上下文]数据表 名称 · a.b",
        " [页面上下文] 数据表 名称 · a.b",
    ],
)
def test_partial_matches_ignored(first_line: str) -> None:
    text = first_line + "\n\n问题"
    assert parse_message(text) == (None, text)


def test_display_name_with_separator() -> None:
    ctx = PageContext(entity_type="glossaryTerm", fqn="Glossary.工单", display_name="工单 · 别名")
    parsed, _ = parse_message(compose_message("q", ctx))
    assert parsed == ctx


@pytest.mark.parametrize(
    "bad",
    [
        PageContext(entity_type="table", fqn="a" * 1025, display_name="x"),
        PageContext(entity_type="table", fqn="a.b\nc", display_name="x"),
        PageContext(entity_type="table", fqn="a.b", display_name="x\ny"),
        PageContext(entity_type="table", fqn="", display_name="x"),
        PageContext(entity_type="notAType", fqn="a.b", display_name="x"),
    ],
)
def test_invalid_context(bad: PageContext) -> None:
    with pytest.raises(ContextureError) as info:
        compose_message("q", bad)
    assert info.value.code == "agent.invalid_context"
    assert info.value.status_code == 422


def test_all_entity_types_have_labels() -> None:
    from contexture_bff.agent_context import TYPE_LABEL
    from contexture_bff.api.assets import EntityType

    assert set(TYPE_LABEL) == set(EntityType.__args__)
    assert len(set(TYPE_LABEL.values())) == len(TYPE_LABEL)
    assert all(" " not in label for label in TYPE_LABEL.values())

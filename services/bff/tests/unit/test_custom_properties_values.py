import pytest

from contexture_core.errors import ContextureError


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (" -0 ", 0),
        ("-9007199254740991", -9007199254740991),
        ("9007199254740991", 9007199254740991),
        ("0", 0),
        ("0" * 5000 + "42", 42),
        ("", None),
        ("  ", None),
        (None, None),
    ],
)
def test_integer(raw: str | None, expected: int | None) -> None:
    from contexture_bff.app.custom_properties import parse_value

    assert parse_value(raw, "integer") == expected


@pytest.mark.parametrize(
    "raw",
    [
        "-9007199254740992",
        "9007199254740992",
        "9007199254740993",
        "1.00000000000000001",
        "1e3",
        "+1",
        "١",
        "1 2",
        "9" * 5000,
    ],
)
def test_invalid(raw: str) -> None:
    from contexture_bff.app.custom_properties import parse_value

    with pytest.raises(ContextureError, match="9007199254740991"):
        parse_value(raw, "integer")


def test_trim() -> None:
    from contexture_bff.app.custom_properties import parse_value

    assert parse_value("\ufeff a  b\u00a0", "string") == "a  b"
    assert parse_value("\t\n ", "string") is None
    assert parse_value("\x85", "string") == "\x85"

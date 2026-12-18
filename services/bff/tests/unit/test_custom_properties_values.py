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


@pytest.mark.parametrize(
    "value,after,valid",
    [
        (0, {"A.b~/0": 0}, True),
        (0, {"A.b~/0": False}, False),
        (0, {"A.b~/0": "0"}, False),
        (None, {}, True),
        (None, {"A.b~/0": None}, False),
        (None, {"A.b~/0": 0}, False),
        ("a  b", {"A.b~/0": "a b"}, False),
        ("a  b", {"A.b~/0": "a  b"}, True),
    ],
)
def test_exact_readback(value: int | str | None, after: dict[str, object], valid: bool) -> None:
    from contexture_bff.app.custom_properties import matches_extension

    neighbor = {"a.b~/0": 9007199254740993, "constructor": {"x": [1]}}
    assert matches_extension(neighbor, neighbor | after, "A.b~/0", value) is valid
    assert not matches_extension(
        neighbor, neighbor | after | {"a.b~/0": 9007199254740992}, "A.b~/0", value
    )
    assert not matches_extension(
        neighbor, neighbor | after | {"constructor": {"x": [True]}}, "A.b~/0", value
    )
    assert matches_extension({"A.b~/0": 1}, after, "A.b~/0", value) is valid
    assert not matches_extension({"A.b~/0": 1}, None, "A.b~/0", value)

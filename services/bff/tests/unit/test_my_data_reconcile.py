"""SC-001/002 的离线对账器只检查独立输入，不证明数据取得过程。"""

from typing import Any

import pytest
from my_data_samples import TYPES


def sample(n: int) -> dict[str, Any]:
    refs = [["table", str(i)] for i in range(n)]
    pages = [
        {"refs": refs[i : i + 25], "overflow": n > 10000, "more": i + 25 < min(n, 10000)}
        for i in range(0, min(n, 10000), 25)
    ]
    return {"expected": refs, "pages": pages}


def evidence() -> dict[str, Any]:
    rows = []
    for subject in ["a", "b"]:
        for scope, n in zip(["all", "parent", "child"], [10001, 10000, 9999], strict=True):
            counts = {"total": n, "table": n, "database": 0}
            rows.append(
                {
                    "subject": subject,
                    "scope": scope,
                    "owned": sample(n),
                    "following": sample(n),
                    "counts": [counts.copy(), counts.copy()],
                }
            )
    return {
        "rows": rows,
        "types": {
            t: {
                "search": "verified",
                "summary": "verified",
                "ownership": "verified",
                "following": "unsupported"
                if t in ("tableColumn", "tag", "glossaryTerm", "apiCollection")
                else "verified",
            }
            for t in TYPES
        },
    }


def test_full_matrix_and_boundary() -> None:
    from my_data_reconcile import verify

    data = evidence()
    verify(data)
    owned = data["rows"][0]["owned"]
    owned["expected"].insert(0, ["tableColumn", "table.column"])
    owned["pages"] = sample(10002)["pages"]
    prefix = owned["expected"][:10000]
    for i, page in enumerate(owned["pages"]):
        page["refs"] = prefix[25 * i : 25 * i + 25]
    verify(data)


@pytest.mark.parametrize(
    "failure",
    [
        "short",
        "duplicate",
        "order",
        "overflow",
        "truncated",
        "null",
        "partial",
        "missing",
        "inherited",
        "empty",
    ],
)
def test_never_certify_unproven_evidence(failure: str) -> None:
    from my_data_reconcile import verify

    data = evidence()
    first = data["rows"][0]
    pages = first["following"]["pages"]
    if failure == "short":
        pages.pop()
    if failure == "duplicate":
        pages[1]["refs"][0] = pages[0]["refs"][0]
    if failure == "order":
        pages[1]["refs"].reverse()
    if failure == "overflow":
        pages[0]["overflow"] = False
    if failure == "truncated":
        first["counts"][1]["total"] = 10000
    if failure == "null":
        first["counts"][0]["table"] = None
    if failure == "partial":
        data["types"]["table"]["ownership"] = "unknown"
    if failure == "missing":
        data["rows"].pop()
    if failure == "inherited":
        first["following"]["expected"][0][0] = "tableColumn"
    if failure == "empty":
        pages.clear()
    with pytest.raises(ValueError):
        verify(data)


@pytest.mark.parametrize(
    "cause",
    ["ownership", "following", "search", "unsupported", "column", "omitted", "partial", "key"],
)
def test_matrix_must_agree_with_observed_pages(cause: str) -> None:
    from my_data_reconcile import verify

    data = evidence()
    first = data["rows"][0]
    window = first["following"]
    if cause in ("ownership", "following", "search"):
        data["types"]["table"][cause] = "unsupported"
    elif cause == "unsupported":
        window["expected"][0][0] = "tag"
    elif cause == "column":
        data["types"]["tableColumn"]["following"] = "verified"
    elif cause == "omitted":
        data["types"].pop("apiEndpoint")
    elif cause == "partial":
        window["pages"][0]["pageState"] = "interrupted"
    elif cause == "key":
        window["expected"][0][1] = " "
    with pytest.raises(ValueError):
        verify(data)

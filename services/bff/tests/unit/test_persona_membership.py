"""046 checks only. Exercise the real 047 directory against a scoped reader."""

import asyncio
from typing import Any
from uuid import UUID

import pytest
from bff_fakes import user_context

from contexture_bff.app import personas
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

A, B, C = (UUID(int=i) for i in (1, 2, 3))


def evaluate(
    before: list[UUID] | None, add: list[UUID], remove: list[UUID], calls: list[str], case: str = ""
) -> list[UUID]:
    ctx = user_context()

    async def get(actor: RequestContext, path: str, params: dict[str, Any]) -> object:
        assert actor is ctx
        calls.append(path)
        if path.startswith("/permissions/user/"):
            return {
                "resource": "user",
                "permissions": [
                    {"operation": "ViewBasic", "access": "deny" if case == "revoked" else "allow"}
                ],
            }
        assert path.startswith("/users/")
        return {
            "id": str(C) if case == "mismatch" else path.split("/")[-1],
            "name": "same",
            "isBot": case == "bot",
            "deleted": case == "deleted",
        }

    return asyncio.run(
        personas.member_target(
            ctx,
            get,
            before,
            add,
            remove,
            member_users="unknown" if case == "unknown" else "visible",
        )
    )


def test_only_changed_users_reauthorized_without_removing_untouched() -> None:
    calls: list[str] = []
    assert evaluate([A, C], [B], [A], calls) == [C, B]
    assert sorted(calls) == sorted(
        [path + str(key) for key in (A, B) for path in ("/permissions/user/", "/users/")]
    )
    assert evaluate([], [B], [], []) == [B]
    assert evaluate([A], [], [A], []) == []


@pytest.mark.parametrize(
    ("before", "add", "remove", "status"),
    [
        (None, [A], [], 503),
        ([A, A], [B], [], 503),
        ([A], [A], [], 409),
        ([A], [], [B], 409),
        ([A], [B, B], [], 422),
        ([A], [], [A, A], 422),
        ([A], [B], [B], 422),
        ([], [], [], 422),
    ],
)
def test_invalid_scope_never_queries_users(
    before: list[UUID] | None, add: list[UUID], remove: list[UUID], status: int
) -> None:
    calls: list[str] = []
    with pytest.raises(ContextureError) as exc:
        evaluate(before, add, remove, calls)
    assert exc.value.status_code == status
    assert not calls


@pytest.mark.parametrize(
    ("case", "status"),
    [("unknown", 503), ("revoked", 403), ("bot", 404), ("deleted", 404), ("mismatch", 502)],
)
def test_047_rechecks_on_add_and_remove(case: str, status: int) -> None:
    for add, remove in [([B], []), ([], [A])]:
        calls: list[str] = []
        with pytest.raises(ContextureError) as exc:
            evaluate([A], add, remove, calls, case)
        assert exc.value.status_code == status
        if case == "unknown":
            assert not calls

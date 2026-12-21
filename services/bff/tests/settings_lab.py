"""隔离窗口协议。仅由获批的 settings045 外部夹具注入真实连接与同步屏障。"""

import math
from collections.abc import Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Any, Protocol, cast
from uuid import UUID

import httpx

from contexture_bff.adapters.om_client import EntityTag, OmClient
from contexture_bff.adapters.om_settings import verify_subject
from contexture_bff.app.settings_access import SettingsAccessService
from contexture_core.auth import RequestContext

ROOT = "/bff/v1/settings"
BIO = ROOT + "/profile/bio"
VALUES = "/bff/v1/custom-properties/me/values"
FIELDS = (
    "teams,roles,inheritedRoles,personas,inheritedPersonas,defaultPersona,defaultDomain,extension"
)
Row = dict[str, Any]


@dataclass(frozen=True, repr=False)
class Snapshot:
    version: float
    bio: str | None
    extension: Row
    stable: Row
    other: Row
    history: list[Any]
    effects: tuple[str, ...]


@dataclass(frozen=True, repr=False)
class Mutation:
    # 隔离设施按本次 trace 实时采集的条件版本、实际匹配行数及事务阶段。
    trace: str
    version: float
    matched: int
    stage: str


class Lab(Protocol):
    build: str
    om: OmClient
    ctx: RequestContext
    user: str
    other: str
    first: httpx.AsyncClient
    second: httpx.AsyncClient
    observer: httpx.AsyncClient
    property_name: str

    async def stage(self, name: str) -> None: ...
    async def effects(self) -> tuple[str, ...]: ...
    async def mutations(self) -> list[Mutation]: ...


class Window(Protocol):
    def open(self, case: str) -> AbstractAsyncContextManager[Lab]: ...


async def read(client: httpx.AsyncClient, path: str, **params: str) -> Row:
    response = await client.get(path, params=params, follow_redirects=False)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, dict)
    return cast(Row, data)


async def authorize(lab: Lab, *, same_user: bool = True) -> None:
    assert lab.build == "69b4f421"
    assert lab.first is not lab.second and lab.user != lab.other
    for key in (lab.user, lab.other):
        assert str(UUID(key)) == key
    await lab.stage("confirm-isolated-authorized-window")
    a, b = [await read(c, "/bff/v1/shell/session") for c in (lab.first, lab.second)]
    assert a["user"]["tenant_id"] == b["user"]["tenant_id"] == lab.ctx.tenant_id
    assert a["user"]["user_id"] == lab.ctx.user_id
    assert (a["user"]["user_id"] == b["user"]["user_id"]) is same_user
    assert a["loginInstance"] and b["loginInstance"] and a["loginInstance"] != b["loginInstance"]
    me = await SettingsAccessService(lab.om).require_personal(lab.ctx)
    assert me["id"] == lab.user and me["name"].startswith("t045-")


async def baseline(lab: Lab) -> EntityTag:
    row, tag = await lab.om.request_versioned(
        lab.ctx, f"/users/{lab.user}", persona=False, domain_rule="none"
    )
    verify_subject(lab.ctx, row)
    assert row["id"] == lab.user and tag is not None
    assert tag.if_match == f'W/"{float(row["version"])}"'
    return tag


async def snapshot(lab: Lab) -> Snapshot:
    """通过独立 OM 只读客户端核对用户、另一用户和历史。只在内存比较。"""
    row, other = [
        await read(lab.observer, f"users/{key}", fields=FIELDS) for key in (lab.user, lab.other)
    ]
    assert row["id"] == lab.user and other["id"] == lab.other
    assert not row.get("deleted") and not other.get("deleted")
    assert row["name"].startswith("t045-") and other["name"].startswith("t045-")
    for value in (row, other):
        for key in ("teams", "roles", "personas", "inheritedPersonas", "inheritedRoles"):
            assert isinstance(value[key], list)
        assert isinstance(value["extension"], dict)
    history = (await read(lab.observer, f"users/{lab.user}/versions"))["versions"]
    assert isinstance(history, list) and history
    version = row["version"]
    assert type(version) in (float, int) and math.isfinite(version)
    stable = {
        k: v
        for k, v in row.items()
        if k
        not in {
            "version",
            "description",
            "extension",
            "updatedAt",
            "updatedBy",
            "changeDescription",
            "incrementalChangeDescription",
        }
    }
    return Snapshot(
        version,
        row.get("description"),
        row["extension"],
        stable,
        other,
        cast(list[Any], history),
        await lab.effects(),
    )


def assert_change(before: Snapshot, after: Snapshot, expected: str) -> None:
    assert after.version > before.version and after.history != before.history
    assert (after.bio or "") == expected and after.bio != before.bio
    assert before.stable == after.stable and after.other == before.other
    assert after.extension == before.extension


def assert_race(rows: Sequence[Mutation], version: float) -> None:
    assert len(rows) == 2 and len({r.trace for r in rows}) == 2
    assert all(r.trace and r.version == version and type(r.matched) is int for r in rows)
    winner, loser = sorted(rows, key=lambda item: -item.matched)
    assert winner.matched == 1 and winner.stage == "committed"
    assert loser.matched == 0 and loser.stage in ("zero_rows", "locked_reject")


async def edit(client: httpx.AsyncClient, original: str | None, new: str) -> httpx.Response:
    return await client.patch(
        BIO, json={"originalDescription": original, "description": new}, follow_redirects=False
    )


def completed(response: httpx.Response) -> None:
    assert response.status_code == 200
    assert response.json()["outcome"]["status"] == "completed"


def conflict(response: httpx.Response) -> None:
    assert response.status_code == 409 and response.json()["code"] == "settings.bio_conflict"

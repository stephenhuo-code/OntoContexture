"""046 isolated operator-supplied lab only. No discovery, credentials or OM writes."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from decimal import Decimal
from threading import Barrier
from typing import Any
from uuid import UUID

import httpx

ROOT = "/bff/v1/personas"
DEFAULT = ROOT + "/system-default"
Body = dict[str, Any]
Send = Callable[[], httpx.Response]


@dataclass(frozen=True)
class State:
    name: str
    display: str | None
    description: str | None
    members: frozenset[str]
    default: bool
    version: Decimal


Snapshot = dict[str, State]


def read(client: httpx.Client, path: str, **params: str) -> Body:
    response = client.get(path, params=params, follow_redirects=False)
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, dict)
    return body


def snapshot(observer: httpx.Client) -> Snapshot:
    """Independent OM /v1 read through a preauthorized observer with complete visibility."""
    rows: Snapshot = {}
    seen: set[str] = set()
    query = {"limit": "100", "fields": "users"}
    total = None
    while True:
        page = read(observer, "personas", **query)
        paging = page["paging"]
        assert type(paging["total"]) is int
        if total is None:
            total = paging["total"]
        assert paging["total"] == total
        for row in page["data"]:
            key = str(UUID(row["id"]))
            assert key not in rows and not row.get("deleted")
            assert isinstance(row["default"], bool)
            assert isinstance(row["users"], list)
            members = frozenset(str(UUID(u["id"])) for u in row["users"] if u["type"] == "user")
            assert len(members) == len(row["users"])
            rows[key] = State(
                row["name"],
                row.get("displayName"),
                row.get("description"),
                members,
                row["default"],
                Decimal(str(row["version"])),
            )
        cursor = paging.get("after")
        if cursor is None:
            assert len(rows) == total
            assert len({x.name for x in rows.values()}) == total
            assert sum(x.default for x in rows.values()) <= 1
            return rows
        assert isinstance(cursor, str) and cursor and cursor not in seen and page["data"]
        seen.add(cursor)
        query["after"] = cursor


@dataclass(frozen=True, repr=False)
class Lab:
    # Supplied per case by the authorized isolation fixture. Never infer from local services.
    first: httpx.Client
    second: httpx.Client
    observer: httpx.Client
    targets: tuple[str, str, str]
    add: str
    remove: str
    stage: Callable[[str], None]

    def before(self) -> Snapshot:
        assert self.first is not self.second
        assert len(set(self.targets)) == 3 and self.add != self.remove
        for key in (*self.targets, self.add, self.remove):
            assert str(UUID(key)) == key
        self.stage("confirm-isolation-and-authorization")
        identities: list[tuple[str, str, str]] = []
        for client in (self.first, self.second):
            session = read(client, "/bff/v1/shell/session")
            actor = session["user"]
            identity = (actor["tenant_id"], actor["user_id"], session["loginInstance"])
            assert all(identity)
            identities.append(identity)
        one, two = identities
        assert one[0] == two[0] and one[1] != two[1] and one[2] != two[2]
        rows = snapshot(self.observer)
        assert set(self.targets) <= rows.keys()
        return rows

    def verify(self, before: Snapshot, expected: dict[str, State]) -> None:
        after = snapshot(self.observer)
        assert before.keys() == after.keys()
        for key, old in before.items():
            if key in expected:
                assert after[key].version > old.version
                assert replace(after[key], version=old.version) == expected[key]
            else:
                assert after[key] == old


def verified(reply: httpx.Response) -> None:
    assert reply.status_code == 200
    data = reply.json()
    assert data["outcome"]["status"] == "completed" and data["verification"] == "verified"


def race(first: Send, second: Send) -> int:
    barrier = Barrier(2, timeout=15)

    def run(send: Send) -> httpx.Response:
        barrier.wait()
        return send()

    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(run, [first, second]))
    statuses = [r.status_code for r in replies]
    assert sorted(statuses) == [200, 409]
    winner = statuses.index(200)
    verified(replies[winner])
    return winner


def change(client: httpx.Client, key: str, **fields: Any) -> Send:
    path = ROOT + "/" + key
    current = read(client, path)
    assert current["id"] == key and current["baseline"]
    if "add" in fields:
        assert current["canManageMembers"] and current["directMembers"] is not None
        path += "/direct-members"
    else:
        assert current["canEdit"]
    return lambda: client.patch(
        path, json={"baseline": current["baseline"], **fields}, follow_redirects=False
    )


def default_change(client: httpx.Client, old: str | None, new: str | None) -> Send:
    state = read(client, DEFAULT)
    assert state["canChange"] and state["baseline"]
    assert (state["current"]["id"] if state["current"] else None) == old
    return lambda: client.put(
        DEFAULT,
        json={"baseline": state["baseline"], "expectedId": old, "targetId": new},
        follow_redirects=False,
    )


def user(key: str) -> Body:
    return {"type": "user", "id": key}


def delayed(lab: Lab, send: Send, winner: Send) -> None:
    lab.stage("delay-first")
    reply = send()
    assert reply.status_code == 200
    assert reply.json()["outcome"]["status"] == "pending_approval"
    assert reply.json()["verification"] == "deferred"
    verified(winner())
    lab.stage("approve-and-wait-for-stale-rejection")


def rollback(lab: Lab, send: Send) -> None:
    before = lab.before()
    lab.stage("fail-after-first-persistence-step")
    response = send()
    assert response.status_code in (500, 502, 503)
    assert response.json()["code"] != "om.conditional_write_unavailable"
    lab.stage("verify-injection-and-wait-for-rollback")
    lab.verify(before, {})

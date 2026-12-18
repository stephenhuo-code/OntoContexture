"""048 离线预期清单，按构造顺序生成，不使用生产查询或统计函数。"""

from typing import Any
from uuid import UUID

from contract_helpers import SPEC
from fastapi.testclient import TestClient
from om_fake import FakeOM
from shell_helpers import make_shell

BASE = "/bff/v1/my-data"
ME, GROUP, OTHER = (str(UUID(int=i)) for i in (90001, 90002, 90003))
TABLE = str(UUID(int=1))
TYPES = SPEC["components"]["schemas"]["EntityType"]["enum"]


def client(*, cookie: bool = True, roles: tuple[str, ...] = ("ai-engineer",)) -> TestClient:
    c, _ = make_shell(FakeOM(), cookie=cookie, roles=roles)
    c.headers["Origin"] = "http://testserver"
    return c


def hit(i: int, kind: str = "table", **fields: Any) -> dict[str, Any]:
    return {
        "_source": {
            "entityType": kind,
            "id": str(UUID(int=i)),
            "fullyQualifiedName": f"svc.db.schema.item{i}",
            "name": f"item{i}",
            "deleted": False,
            "owners": [{"type": "user", "id": ME}, {"type": "team", "id": GROUP}],
            "domains": [{"fullyQualifiedName": "a.child"}],
            **fields,
        }
    }


def response(*rows: dict[str, Any], total: int | None = None) -> dict[str, Any]:
    return {
        "timed_out": False,
        "_shards": {"total": 3, "successful": 3, "failed": 0},
        "hits": {
            "total": {"value": len(rows) if total is None else total, "relation": "eq"},
            "hits": list(rows),
        },
    }


def window(n: int) -> dict[str, Any]:
    return response(*(hit(i) for i in range(1, min(n, 10000) + 1)), total=n)


def cases() -> dict[str, dict[str, Any]]:
    return {
        "both": hit(1),
        "wrong": hit(2, owners=[{"type": "team", "id": ME}, {"type": "user", "id": GROUP}]),
        "deleted": hit(3, deleted=True),
        "outside": hit(4, domains=[{"fullyQualifiedName": "ab"}]),
        "tag": hit(5, "tag", domains=[]),
        "page": hit(6, "page", domains=[]),
        "column": hit(
            7,
            "tableColumn",
            table={"id": TABLE, "fullyQualifiedName": "svc.db.schema.item1"},
            fullyQualifiedName="svc.db.schema.item1.x",
        ),
    }

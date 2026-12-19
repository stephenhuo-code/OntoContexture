"""046 Persona directory. Caller authorizes the requested projection."""

from collections import Counter
from typing import Any
from uuid import UUID

from contexture_bff.adapters.om_client import OmClient
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError


def incomplete() -> ContextureError:
    return ContextureError("persona.incomplete", "Persona 列表未加载完整，请重试", status_code=502)


def checked_entity(value: Any) -> dict[str, Any]:
    if (
        not isinstance(value, dict)
        or not isinstance(value.get("name"), str)
        or not value["name"].strip()
        or value.get("deleted")
    ):
        raise incomplete()
    try:
        key = str(UUID(str(value.get("id"))))
    except ValueError as exc:
        raise incomplete() from exc
    for field in ("displayName", "description", "fullyQualifiedName"):
        if value.get(field) is not None and not isinstance(value[field], str):
            raise incomplete()
    return {**value, "id": key}


def collisions(rows: list[dict[str, Any]]) -> set[str]:
    """Group display labels across an authorized set, once per identity."""
    labels = {row["id"]: row.get("displayName") or row["name"] for row in rows}
    counts = Counter(labels.values())
    return {key for key, label in labels.items() if counts[label] > 1}


async def directory(
    om: OmClient, ctx: RequestContext, *, members: bool = False
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"limit": 100}
    if members:
        params["fields"] = "users"
    rows: dict[str, dict[str, Any]] = {}
    cursors: set[str] = set()
    total = None
    while True:
        page = await om.request(
            ctx, "GET", "/personas", params=dict(params), persona=False, domain_rule="none"
        )
        if (
            not isinstance(page, dict)
            or not isinstance(page.get("data"), list)
            or not isinstance(page.get("paging"), dict)
        ):
            raise incomplete()
        for item in page["data"]:
            row = checked_entity(item)
            if row["id"] in rows:
                raise incomplete()
            rows[row["id"]] = row
        paging = page["paging"]
        if "total" in paging:
            reported = paging["total"]
            if (
                type(reported) is not int
                or reported < 0
                or (total is not None and total != reported)
            ):
                raise incomplete()
            total = reported
        after = paging.get("after")
        if after is None:
            if total is not None and len(rows) != total:
                raise incomplete()
            return list(rows.values())
        if not isinstance(after, str) or not after or after in cursors:
            raise incomplete()
        cursors.add(after)
        params["after"] = after


async def list_navigation_personas(om: OmClient, ctx: RequestContext) -> list[dict[str, Any]]:
    rows = await directory(om, ctx)
    if any(not (r.get("fullyQualifiedName") or "").strip() for r in rows):
        raise incomplete()
    duplicates = collisions(rows)
    return [
        {
            "id": r["id"],
            "name": r.get("displayName") or r["name"],
            "fqn": r["fullyQualifiedName"],
            "fixedName": r["name"],
            "disambiguate": r["id"] in duplicates,
        }
        for r in rows
    ]

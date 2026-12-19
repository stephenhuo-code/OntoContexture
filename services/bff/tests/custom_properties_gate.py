"""049 预约隔离验证。固定对象与操作，不接受 URL、请求头或补丁输入。"""

import asyncio
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from contexture_bff.adapters.om_client import OmClient, WriteOutcome
from contexture_bff.adapters.om_custom_properties import PropertyReader
from contexture_bff.app.custom_properties import (
    Category,
    EditBaseline,
    blocked,
    check_revision,
    definitions,
    edit_baseline,
    editable_definition,
    forbidden,
    grants,
    parse_value,
)
from contexture_bff.app.settings_access import SettingsAccessService
from contexture_bff.audit import audit_operation
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

TEXT = "t049.key"
NUMBER = "t049.a~/0"
NEW = "t049.new"
MANAGEMENT = {"edit", "append"}


@dataclass(frozen=True, repr=False)
class Probe:
    om: OmClient
    ctx: RequestContext
    type_id: UUID
    user_id: UUID
    category: Category = "user"

    def record(self, action: str, operation: str, outcome: str) -> None:
        management = action in MANAGEMENT
        audit_operation(
            self.ctx,
            caller="049.gate",
            token_source="session",
            basis={"edit": "type.EditAll", "append": "type.Create.EditAll"}.get(
                action, "user.self.EditCustomFields"
            ),
            target=f"type/{self.type_id}/customProperties"
            if management
            else f"user/{self.user_id}/extension",
            action=operation,
            outcome=outcome,
        )

    async def prepare(self, action: str) -> EditBaseline:
        outcome = "failed"
        try:
            base, _ = await self._plan(action)
            outcome = "completed"
            return base
        except ContextureError as e:
            outcome = (
                "denied"
                if e.status_code == 403
                else "conflict"
                if e.status_code == 409
                else "failed"
            )
            raise
        finally:
            self.record(action, "read", outcome)

    async def _plan(self, action: str) -> tuple[EditBaseline, list[dict[str, Any]]]:
        if action not in MANAGEMENT | {"clear", "zero", "text"} or self.category not in (
            "user",
            "table",
            "glossaryTerm",
        ):
            blocked()
        reader = PropertyReader(self.om, self.ctx)
        access = SettingsAccessService(self.om)
        user = await access.require_personal(self.ctx)
        if user["id"] != str(self.user_id):
            forbidden()
        management = action in MANAGEMENT
        if management:
            if (await access.resolve_access(self.ctx))["properties"] != "visible":
                forbidden()
            rules = grants(await reader.permissions("type", self.type_id), "type")
            if not rules.get("EditAll") or (action == "append" and not rules.get("Create")):
                forbidden()
        else:
            rules = grants(await reader.permissions("user", self.user_id), "user")
            for op, fallback in (("ViewCustomFields", "ViewAll"), ("EditCustomFields", "EditAll")):
                if not rules.get(op, rules.get(fallback, False)):
                    forbidden()
        base = await edit_baseline(
            reader, self.category, self.type_id, None if management else self.user_id
        )
        refs = await reader.field_types()
        rows = base.properties
        if action == "append":
            if any(r["name"].rstrip(" ").lower() == NEW for r in rows):
                raise ContextureError("properties.name_conflict", "同名", status_code=409)
            return base, [
                {
                    "op": "add",
                    "path": "/customProperties/-",
                    "value": {"name": NEW, "description": "t049", "propertyType": refs["string"]},
                }
            ]
        name = TEXT if action in ("edit", "text") else NUMBER
        kind = "string" if name == TEXT else "integer"
        prop = editable_definition(definitions(rows), name)
        idx = next(i for i, r in enumerate(rows) if r["name"] == name)
        if prop["fieldType"] != kind or rows[idx]["propertyType"].get("id") != refs[kind]["id"]:
            blocked()
        if management:
            if not prop.get("description") or prop["description"] == "t049-edited":
                blocked()
            root = f"/customProperties/{idx}"
            return base, [
                {"op": "test", "path": root + "/name", "value": name},
                {"op": "replace", "path": root + "/description", "value": "t049-edited"},
            ]
        values = base.extension
        if values is None:
            blocked()
        old = values.get(name)
        if name in values and (
            type(old) is not (str if kind == "string" else int)
            or parse_value(str(old), kind) != old
        ):
            blocked()
        path = "/extension/" + name.replace("~", "~0").replace("/", "~1")
        if action == "clear":
            if name not in values:
                blocked()
            return base, [{"op": "remove", "path": path}]
        value = parse_value("  t049  text  " if action == "text" else "0", kind)
        if old == value:
            blocked()
        return base, [{"op": "replace" if name in values else "add", "path": path, "value": value}]

    async def attempt(
        self, action: str, revision: str, barrier: asyncio.Barrier | None = None
    ) -> tuple[Any, WriteOutcome]:
        outcome = "failed"
        try:
            base, patch = await self._plan(action)
            self.record(action, "read", "completed")
            check_revision(revision, base.revision)
            if barrier:
                await asyncio.wait_for(barrier.wait(), timeout=15)
            path = (
                f"/metadata/types/{self.type_id}"
                if action in MANAGEMENT
                else f"/users/{self.user_id}"
            )
            body, result = await self.om.request_write_if_match(
                self.ctx, "PATCH", path, etag=base.tag, patch=patch
            )
            outcome = result.status
            return body, result
        except ContextureError as e:
            outcome = (
                "denied"
                if e.status_code == 403
                else "conflict"
                if e.status_code == 409
                else "failed"
            )
            raise
        finally:
            self.record(action, "write", outcome)

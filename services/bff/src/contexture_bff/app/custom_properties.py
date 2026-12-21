"""自定义属性的请求校验、按身份读取及只读投影。"""

import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from hashlib import sha256
from time import perf_counter
from typing import Annotated, Any, Literal, NoReturn, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

from contexture_bff.adapters.om_client import MASK, EntityTag, OmClient, WriteOutcome
from contexture_bff.adapters.om_custom_properties import Operation, PropertyReader, identify, stats
from contexture_bff.app.settings_access import MemberVisibility, SettingsAccessService
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

Category = Literal["user", "table", "glossaryTerm"]
Target = Literal["glossary", "glossaryTerm"]
Kind = Literal["string", "integer"]
Text = Annotated[str, Field(min_length=1)]
# JavaScript String.trim 使用的 WhiteSpace 与 LineTerminator，不含 U+0085。
SPACE = "\t\n\v\f\r \xa0\u1680\u2028\u2029\u202f\u205f\u3000\ufeff" + "".join(
    map(chr, range(0x2000, 0x200B))
)
LIMIT = "9007199254740991"


def parse_value(raw: str | None, kind: Kind) -> int | str | None:
    value = (raw or "").strip(SPACE)
    if not value:
        return None
    if kind == "string":
        return value
    digits = value.removeprefix("-").lstrip("0") or "0"
    if not re.fullmatch(r"-?[0-9]+", value) or (len(digits), digits) > (len(LIMIT), LIMIT):
        raise ContextureError(
            "properties.invalid_input", f"请输入 -{LIMIT} 至 {LIMIT} 的十进制整数", status_code=422
        )
    return -int(digits) if value.startswith("-") else int(digits)


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, alias_generator=to_camel)
    revision: Text
    name: Text

    @field_validator("revision")
    @classmethod
    def nonblank_revision(cls, revision: str) -> str:
        if not revision.strip(SPACE):
            raise ValueError("缺少编辑基线")
        return revision


class DefinitionDraft(Draft):
    display_name: str | None = None

    @field_validator("description", mode="before", check_fields=False)
    @classmethod
    def required_description(cls, v: object) -> str:
        if not isinstance(v, str) or not v.strip(SPACE):
            raise ValueError("请填写描述")
        return v.strip(SPACE)

    @field_validator("display_name")
    @classmethod
    def display(cls, v: str | None) -> str | None:
        return v.strip(SPACE) or None if v is not None else None


class PropertyEdit(DefinitionDraft):
    description: Text | None = None

    @model_validator(mode="after")
    def changed(self) -> "PropertyEdit":
        if not self.model_fields_set.intersection({"display_name", "description"}):
            raise ValueError("请填写显示名或描述")
        return self


class PropertyCreate(DefinitionDraft):
    field_type: Kind
    description: Text

    @field_validator("display_name", mode="before")
    @classmethod
    def no_null(cls, v: object) -> object:
        if v is None:
            raise ValueError("显示名须为文本")
        return v

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.,;%#@!'(){}\[\]|=+?`-]{0,255}", v):
            raise ValueError("属性名格式不正确")
        return v.rstrip(" ")


class MyPropertyEdit(Draft):
    value: str | None


def malformed() -> NoReturn:
    raise ContextureError(
        "properties.invalid_response", "属性数据不完整，无法准确展示", status_code=502
    )


def forbidden() -> NoReturn:
    raise ContextureError("auth.om_forbidden", "无权访问该属性", status_code=403)


def blocked() -> NoReturn:
    raise ContextureError(
        "om.conditional_write_unavailable", "尚未确认安全写入能力", status_code=503
    )


def edit_revision(
    reader: PropertyReader, tag: EntityTag | None, category: Category, projection: dict[str, Any]
) -> str:
    """对已授权的定义及字段快照计算整份基线，不能据此直接发起写入。"""
    ctx = reader.ctx
    if tag is None or not tag.belongs_to(reader.om, ctx) or not ctx.user_id or not ctx.tenant_id:
        blocked()
    if tag.entity_type == "user" and category != "user":
        blocked()
    if tag.entity_type not in ("user", "type") or not projection:
        blocked()
    payload = [
        ctx.tenant_id,
        ctx.user_id,
        ctx.agent_id,
        ctx.session_id,
        "extension" if tag.entity_type == "user" else "customProperties",
        category,
        tag.entity_type,
        tag.entity_id,
        tag.version,
        projection,
    ]
    try:
        encoded = json.dumps(payload, allow_nan=False, sort_keys=True, separators=(",", ":"))
    except (ValueError, TypeError):
        blocked()
    return sha256(encoded.encode()).hexdigest()


def conflict() -> NoReturn:
    raise ContextureError("properties.conflict", "属性已变化，请重新读取", status_code=409)


def check_revision(submitted: str, current: str) -> None:
    if not current or submitted != current:
        conflict()


def matches_extension(
    before: dict[str, Any], after: object, name: str, value: int | str | None
) -> bool:
    """整份无损比较。Python 的相等判断会把 false 和 0 当作同一个值。"""
    if not isinstance(after, dict) or name == "password" or value == MASK:
        return False
    expected = before.copy()
    if value is None:
        expected.pop(name, None)
    else:
        expected[name] = value
    try:
        return json.dumps(after, sort_keys=True, allow_nan=False) == json.dumps(
            expected, sort_keys=True, allow_nan=False
        )
    except (ValueError, TypeError):
        return False


def unconfirmed() -> NoReturn:
    raise ContextureError("properties.unconfirmed", "保存结果未确认，请重新读取", status_code=502)


async def confirm_result(
    body: object,
    outcome: WriteOutcome,
    readback: Callable[[], Awaitable[bool]],
    *,
    expected_id: UUID,
) -> dict[str, Any]:
    """只判定已收到的结果，不执行写入或重放。回调须重新授权并逐项比对。"""
    count = outcome.pendingChangeCount or 0
    if count < 0:
        unconfirmed()
    status = outcome.status
    if status == "pending_approval" and not (outcome.changeRequestId or "").strip():
        unconfirmed()
    if status == "completed":
        if outcome.jobId is not None or outcome.changeRequestId is not None:
            unconfirmed()
        if count:
            status = "in_progress"
        else:
            if (
                not isinstance(body, dict)
                or body.get("id") != str(expected_id)
                or body.get("deleted")
            ):
                unconfirmed()
            start = perf_counter()
            try:
                if await readback() is not True:
                    unconfirmed()
            except ContextureError as exc:
                if exc.status_code in (401, 403):
                    raise
                unconfirmed()
            finally:
                if current := stats.get():
                    current.readback_ms = (perf_counter() - start) * 1000
    result = {**outcome.model_dump(exclude_none=True, exclude={"message"}), "status": status}
    if current := stats.get():
        current.outcome = status
        current.confirmed = result.copy()
    return result


def definitions(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        malformed()
    result: list[dict[str, Any]] = []
    keys: set[str] = set()
    for prop in raw:
        if not isinstance(prop, dict):
            malformed()
        name = prop.get("name")
        ref = prop.get("propertyType")
        if not isinstance(name, str) or not name or name in keys or not isinstance(ref, dict):
            malformed()
        kind = ref.get("name")
        if not isinstance(kind, str) or not kind or ref.get("type") != "type" or ref.get("deleted"):
            malformed()
        keys.add(name)
        row: dict[str, Any] = {
            "name": name,
            "fieldType": kind,
            "supported": kind in ("string", "integer"),
        }
        for field in ("displayName", "description"):
            value = prop.get(field)
            if value is not None:
                if not isinstance(value, str):
                    malformed()
                row[field] = value
        result.append(row)
    return result


def entity_id(raw: Any) -> UUID:
    if not isinstance(raw, dict) or raw.get("deleted") or not isinstance(raw.get("id"), str):
        malformed()
    try:
        return UUID(raw["id"])
    except ValueError:
        malformed()


def grants(raw: Any, resource: str) -> dict[str, bool]:
    if (
        not isinstance(raw, dict)
        or raw.get("resource") != resource
        or not isinstance(raw.get("permissions"), list)
    ):
        malformed()
    result: dict[str, bool] = {}
    for permission in raw["permissions"]:
        if not isinstance(permission, dict):
            malformed()
        op = permission.get("operation")
        access = permission.get("access")
        if (
            not isinstance(op, str)
            or not op
            or op in result
            or access not in ("allow", "deny", "notAllow", "conditionalAllow", "conditionalDeny")
        ):
            malformed()
        result[op] = access == "allow"
    return result


def value_row(prop: dict[str, Any], extension: dict[str, Any]) -> dict[str, Any]:
    name = prop["name"]
    value = extension.get(name)
    row: dict[str, Any] = {"definition": prop, "editable": False, "state": "unrepresentable"}
    if value is None or value == "":
        row["state"] = "absent"
    elif name != "password" and value != MASK:
        if isinstance(value, str) or type(value) is int:
            row.update(state="present", displayValue=str(value))
        elif isinstance(value, bool) and not prop["supported"]:
            row.update(state="present", displayValue=str(value).lower())
    return row


async def read_type(
    reader: PropertyReader, category: Category
) -> tuple[UUID, list[dict[str, Any]]]:
    raw = await reader.definitions(category)
    uid = entity_id(raw)
    if raw.get("name") != category:
        malformed()
    return uid, definitions(raw.get("customProperties"))


def editable_definition(items: list[dict[str, Any]], name: str) -> dict[str, Any]:
    """精确匹配原键，不能用重复显示名或列表序号定位。"""
    prop = next((item for item in items if item["name"] == name), None)
    if prop is None:
        raise ContextureError("upstream.not_found", "属性已不存在", status_code=404)
    if not prop["supported"]:
        forbidden()
    return prop


@dataclass(frozen=True, repr=False)
class EditBaseline:
    tag: EntityTag
    revision: str
    properties: list[dict[str, Any]]
    extension: dict[str, Any] | None


async def edit_baseline(
    reader: PropertyReader, category: Category, type_id: UUID, user_id: UUID | None = None
) -> EditBaseline:
    """仅供核权后的单体读。本人值同时绑定定义 UUID、版本、原键及完整配置。"""
    raw, tag = await reader.versioned("type", type_id)
    if tag is None or raw.get("name") != category:
        blocked()
    rows = raw["customProperties"]
    definitions(rows)
    projection = {"definitions": rows, "typeId": str(type_id), "typeVersion": tag.version}
    extension = None
    if user_id is not None:
        if category != "user":
            blocked()
        user, tag = await reader.versioned("user", user_id)
        if tag is None:
            blocked()
        extension = user["extension"]
        projection["extension"] = extension
    return EditBaseline(tag, edit_revision(reader, tag, category, projection), rows, extension)


def matches_definitions(before: list[dict[str, Any]], after: object, draft: PropertyEdit) -> bool:
    """按原键比对独立读回，允许排序变化，保留类型、配置与邻项。"""
    try:
        editable_definition(definitions(before), draft.name)
        if not isinstance(after, list):
            return False
        definitions(after)
        expected = {row["name"]: dict(row) for row in before}
        actual = {row["name"]: dict(row) for row in after}
        if draft.name not in actual:
            return False
        expected[draft.name].update(
            draft.model_dump(
                by_alias=True, exclude_unset=True, include={"description", "display_name"}
            )
        )
        for index in (expected, actual):
            if not index[draft.name].get("displayName"):
                index[draft.name].pop("displayName", None)
        return json.dumps(expected, sort_keys=True, allow_nan=False) == json.dumps(
            actual, sort_keys=True, allow_nan=False
        )
    except (ContextureError, ValueError, TypeError):
        return False


def checked_value(
    prop: dict[str, Any], extension: dict[str, Any], draft: MyPropertyEdit
) -> int | str | None:
    current = extension.get(draft.name)
    if (
        draft.name == "password"
        or draft.name.startswith("roles")
        or (prop["fieldType"] == "string" and current is not None and not isinstance(current, str))
        or value_row(prop, extension)["state"] == "unrepresentable"
    ):
        forbidden()
    if (
        prop["fieldType"] == "integer"
        and current is not None
        and (type(current) is not int or abs(current) > int(LIMIT))
    ):
        forbidden()
    return parse_value(draft.value, prop["fieldType"])


def require_value_permissions(rules: dict[str, bool], *, editing: bool) -> None:
    """明确字段拒绝优先，仅缺项才回退。记录实际决定本次结果的权限。"""
    for action in ("View", "Edit") if editing else ("View",):
        field = action + "CustomFields"
        basis = field if field in rules else action + "All"
        if current := stats.get():
            current.basis = "user." + basis
        if not rules.get(basis):
            forbidden()


async def require_management_access(access: SettingsAccessService, ctx: RequestContext) -> None:
    state = (await access.resolve_access(ctx)).get("properties")
    if state == "denied":
        forbidden()
    if state != "visible":
        raise ContextureError("settings.access_unknown", "无法确认访问权限", status_code=503)


async def authorized_baseline(
    reader: PropertyReader, category: Category, type_id: UUID, user_id: UUID, operation: Operation
) -> EditBaseline:
    """按当前委托重新核对主体与操作。不能沿用上次读取时的权限。"""
    access = SettingsAccessService(reader.om)
    user = await access.require_personal(reader.ctx)
    if user["id"] != str(user_id):
        forbidden()
    if operation == "value":
        rules = grants(await reader.permissions("user", user_id), "user")
        require_value_permissions(rules, editing=True)
    else:
        await require_management_access(access, reader.ctx)
        rules = grants(await reader.permissions("type", type_id), "type")
        if not rules.get("EditAll") or (operation == "append" and not rules.get("Create")):
            forbidden()
    # 按类别的 GET 执行 ViewCustomFields 检查，不能拿 UUID 版本读取替代。
    category_view = await reader.definitions(category)
    if entity_id(category_view) != type_id or category_view.get("name") != category:
        conflict()
    rows = category_view.get("customProperties")
    definitions(rows)
    base = await edit_baseline(reader, category, type_id, user_id if operation == "value" else None)
    if json.dumps(rows, sort_keys=True) != json.dumps(base.properties, sort_keys=True):
        conflict()
    return base


async def check_and_submit(
    reader: PropertyReader,
    category: Category,
    type_id: UUID,
    user_id: UUID,
    draft: PropertyEdit | MyPropertyEdit,
    build: Callable[[EditBaseline], list[dict[str, Any]]],
) -> dict[str, Any] | None:
    """已有项的内部提交流程。无变更返回 None。生产尚未接入任何补丁构造器。"""
    operation: Operation = "value" if isinstance(draft, MyPropertyEdit) else "edit"
    reader.require_verified(operation)

    async def refresh() -> EditBaseline:
        return await authorized_baseline(reader, category, type_id, user_id, operation)

    before = await refresh()
    prop = editable_definition(definitions(before.properties), draft.name)
    check_revision(draft.revision, before.revision)
    desired = None
    if isinstance(draft, MyPropertyEdit):
        if before.extension is None:
            blocked()
        desired = checked_value(prop, before.extension, draft)
        if before.extension.get(draft.name) == desired:
            return None
    elif matches_definitions(before.properties, before.properties, draft):
        return None

    uid = user_id if operation == "value" else type_id
    patch = build(before)
    try:
        body, outcome = await reader.conditional(operation, uid, before.tag, patch)
    except ContextureError as exc:
        if exc.code == "om.precondition_failed" and exc.status_code in (409, 412):
            conflict()
        if exc.status_code >= 500 and exc.code != "om.conditional_write_unavailable":
            unconfirmed()
        raise

    async def readback() -> bool:
        after = await refresh()
        if after.tag.version <= before.tag.version:
            return False
        if isinstance(draft, PropertyEdit):
            return matches_definitions(before.properties, after.properties, draft)
        return (
            before.extension is not None
            and json.dumps(before.properties, sort_keys=True)
            == json.dumps(after.properties, sort_keys=True)
            and matches_extension(before.extension, after.extension, draft.name, desired)
        )

    return await confirm_result(body, outcome, readback, expected_id=uid)


class PersonalAccess(Protocol):
    """045 管理入口仅核权。本人资料另需返回已核实的 OM 用户 UUID。"""

    async def __call__(self, ctx: RequestContext, *, management: bool) -> str | None: ...


class CustomProperties:
    def __init__(self, om: OmClient, access: PersonalAccess) -> None:
        self.om = om
        self.access = access

    @classmethod
    def from_access(cls, om: OmClient, access: SettingsAccessService) -> "CustomProperties":
        async def personal(ctx: RequestContext, *, management: bool) -> str | None:
            if not management:
                user = await access.require_personal(ctx)
                return user["id"]
            await require_management_access(access, ctx)
            return None

        return cls(om, personal)

    async def creation(self, ctx: RequestContext, target: Target) -> dict[str, Any]:
        raw = await PropertyReader(self.om, ctx).creation(target)
        return {"target": target, "items": definitions(raw)}

    async def catalog(
        self,
        ctx: RequestContext,
        category: Category,
        draft: PropertyEdit | PropertyCreate | None = None,
    ) -> dict[str, Any]:
        await self.access(ctx, management=True)
        reader = PropertyReader(self.om, ctx)
        uid, items = await read_type(reader, category)
        identify(f"type/{uid}/customProperties")
        permissions = grants(await reader.permissions("type", uid), "type")
        if draft is not None:
            create = isinstance(draft, PropertyCreate)
            if not permissions.get("Create" if create else "EditAll"):
                forbidden()
            if not create:
                editable_definition(items, draft.name)
            if create and any(x["name"].rstrip(" ").lower() == draft.name.lower() for x in items):
                raise ContextureError("properties.name_conflict", "属性名已存在", status_code=409)
            blocked()
        return {
            "category": category,
            "typeRef": {"id": str(uid), "type": "type"},
            "items": items,
            "canCreate": False,
            "canEdit": False,
            "createTypes": [],
            "unavailable": ["createProtection", "editProtection"],
        }

    async def values(
        self, ctx: RequestContext, draft: MyPropertyEdit | None = None
    ) -> dict[str, Any]:
        uid = entity_id({"id": await self.access(ctx, management=False)})
        reader = PropertyReader(self.om, ctx)
        identify(f"user/{uid}/extension")
        perms = grants(await reader.permissions("user", uid), "user")
        require_value_permissions(perms, editing=draft is not None)
        _, items = await read_type(reader, "user")
        # 已核权且明确无定义时，没有可投影的行，OM 可以省略空 extension。
        if not items and draft is None:
            return {"items": [], "unavailable": "editProtection"}
        prop = editable_definition(items, draft.name) if draft is not None else None
        user = await reader.user(uid)
        if entity_id(user) != uid or not isinstance(user.get("extension"), dict):
            malformed()
        if draft is not None and prop is not None:
            checked_value(prop, user["extension"], draft)
            blocked()
        return {
            "items": [value_row(item, user["extension"]) for item in items],
            "unavailable": "editProtection",
        }


def build_custom_properties(
    om: OmClient, *, member_visibility: MemberVisibility | None = None
) -> CustomProperties:
    """仅注入会话委托客户端，不提供绕过写入门禁的选项。"""
    return CustomProperties.from_access(
        om, SettingsAccessService(om, member_visibility=member_visibility)
    )

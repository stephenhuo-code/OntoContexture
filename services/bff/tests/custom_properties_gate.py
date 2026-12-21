"""049 预约隔离验证。固定对象与操作，不接受 URL、请求头或补丁输入。"""

import asyncio
import json
from collections.abc import Awaitable, Callable, Iterator
from contextlib import AbstractAsyncContextManager, contextmanager
from dataclasses import dataclass, replace
from typing import Any, Protocol
from uuid import UUID

import httpx

from contexture_bff.adapters.om_client import OmClient, WriteOutcome
from contexture_bff.adapters.om_custom_properties import PropertyReader
from contexture_bff.app.custom_properties import (
    Category,
    EditBaseline,
    MyPropertyEdit,
    PropertyEdit,
    authorized_baseline,
    blocked,
    check_revision,
    checked_value,
    confirm_result,
    conflict,
    definitions,
    edit_revision,
    editable_definition,
    matches_definitions,
    matches_extension,
    parse_value,
    unconfirmed,
)
from contexture_bff.audit import audit_operation
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

TEXT = "t049.key"
NUMBER = "t049.a~/0"
NEW = "t049.new"
MANAGEMENT = {"edit", "append"}
COMMON_CASES = {"race", "rollback", "revoked"}
VALUE_CASES = COMMON_CASES | {"bio", "last"}
CASES = {
    "append": COMMON_CASES | {"case_race"},
    "edit": COMMON_CASES | {"display"},
    "zero": VALUE_CASES,
    "text": VALUE_CASES,
    "clear": VALUE_CASES | {"ordinary", "pending", "unknown"},
}


@dataclass(frozen=True, repr=False)
class Probe:
    om: OmClient
    ctx: RequestContext
    type_id: UUID
    user_id: UUID
    category: Category = "user"

    def record(
        self, action: str, operation: str, outcome: str, *, verification: bool = False
    ) -> None:
        management = action in MANAGEMENT
        audit_operation(
            self.ctx,
            caller="049.gate.verify" if verification else "049.gate",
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
        base, _ = await self._plan(action)
        return base

    async def snapshot(self, action: str) -> tuple[EditBaseline, dict[str, dict[str, str]]]:
        outcome = "failed"
        try:
            result = await self._authorized(action)
            outcome = "completed"
            return result
        except ContextureError as exc:
            if exc.status_code == 403:
                outcome = "denied"
            raise
        finally:
            self.record(action, "read", outcome)

    async def _authorized(self, action: str) -> tuple[EditBaseline, dict[str, dict[str, str]]]:
        if action not in MANAGEMENT | {"clear", "zero", "text"} or self.category not in (
            "user",
            "table",
            "glossaryTerm",
        ):
            blocked()
        reader = PropertyReader(self.om, self.ctx)
        base = await authorized_baseline(
            reader,
            self.category,
            self.type_id,
            self.user_id,
            "edit" if action == "edit" else "append" if action == "append" else "value",
        )
        refs = await reader.field_types()
        # 追加引用来自独立 field 目录，Type 版本无法覆盖目录更换。
        if action == "append":
            bound = edit_revision(
                reader, base.tag, self.category, {"revision": base.revision, "fields": refs}
            )
            base = replace(base, revision=bound)
        return base, refs

    async def _plan(
        self,
        action: str,
        revision: str | None = None,
        *,
        uppercase: bool = False,
        display: bool = False,
    ) -> tuple[EditBaseline, list[dict[str, Any]]]:
        base, refs = await self.snapshot(action)
        if revision is not None:
            check_revision(revision, base.revision)
        management = action in MANAGEMENT
        rows = base.properties
        if action == "append":
            if any(r["name"].rstrip(" ").lower() == NEW for r in rows):
                raise ContextureError("properties.name_conflict", "同名", status_code=409)
            for row in rows:
                field = row["propertyType"]
                ref = refs.get(field["name"])
                if ref and field.get("id") != ref["id"]:
                    conflict()
            return base, [
                {
                    "op": "add",
                    "path": "/customProperties/-",
                    "value": {
                        "name": NEW.upper() if uppercase else NEW,
                        "description": "t049",
                        "propertyType": refs["string"],
                    },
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
            patch: list[dict[str, Any]] = [{"op": "test", "path": root + "/name", "value": name}]
            if display:
                if rows[idx].get("displayName") == "t049 display":
                    blocked()
                patch.append(
                    {
                        "op": "replace" if "displayName" in rows[idx] else "add",
                        "path": root + "/displayName",
                        "value": "t049 display",
                    }
                )
            else:
                patch.append(
                    {"op": "replace", "path": root + "/description", "value": "t049-edited"}
                )
            return base, patch
        values = base.extension
        if values is None:
            blocked()
        desired = checked_value(
            prop,
            values,
            MyPropertyEdit(
                name=name,
                revision=base.revision,
                value={"text": "  t049  text  ", "zero": "0", "clear": None}[action],
            ),
        )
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
        if old == desired:
            blocked()
        return base, [
            {"op": "replace" if name in values else "add", "path": path, "value": desired}
        ]

    async def attempt(
        self,
        action: str,
        revision: str,
        barrier: asyncio.Barrier | None = None,
        *,
        uppercase: bool = False,
        display: bool = False,
        before_send: Callable[[str], Awaitable[None]] | None = None,
    ) -> tuple[Any, WriteOutcome]:
        outcome = "failed"
        try:
            base, patch = await self._plan(action, revision, uppercase=uppercase, display=display)
            if before_send:
                await before_send("ordinary")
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
            if result.status == "completed":
                if (
                    not isinstance(body, dict)
                    or body.get("id") != base.tag.entity_id
                    or body.get("deleted")
                ):
                    unconfirmed()
                outcome = "in_progress" if result.pendingChangeCount else "submitted"
            elif result.status == "pending_approval" and not (result.changeRequestId or "").strip():
                unconfirmed()
            else:
                outcome = result.status
            return body, result
        except ContextureError as e:
            outcome = (
                "denied"
                if e.status_code == 403
                else "conflict"
                if e.status_code == 409
                and e.code
                in ("om.precondition_failed", "properties.conflict", "properties.name_conflict")
                else "failed"
            )
            raise
        finally:
            self.record(action, "write", outcome)


ROOT = "/bff/v1/custom-properties/"


@dataclass(frozen=True)
class Evidence:
    audited: bool
    rights: frozenset[str]
    writes: int
    creation_reads: int = 0
    first_extension_reads: int = 0
    commits: int = 0
    rollback: bool = False
    relations_intact: bool = False
    bio_intact: bool = False


class Panel(Protocol):
    """现场 Playwright 异步 Locator 的最小子集。"""

    def get_by_role(self, role: str, *, name: str) -> "Panel": ...
    def locator(self, selector: str) -> "Panel": ...
    @property
    def first(self) -> "Panel": ...
    async def fill(self, text: str) -> None: ...
    async def wait_for(self, *, state: str) -> None: ...
    async def click(self) -> None: ...
    async def all_inner_texts(self) -> list[str]: ...


class Isolation(Protocol):
    browser: httpx.AsyncClient
    primary: Probe
    replica: Probe
    authorized: frozenset[str]

    async def evidence(self) -> Evidence: ...
    async def transition(self, event: str) -> None: ...

    table_panel: Panel


class ReadTraffic:
    """在专用测试客户端发出请求前观测，不保留请求对象、头或正文。"""

    def __init__(self, om: OmClient) -> None:
        self.prefix = httpx.URL(om.base).path
        self.reads: list[tuple[str, str | None]] = []

    async def observe(self, request: httpx.Request) -> None:
        if request.method != "GET":
            raise AssertionError("只读场景尝试向 OM 写入")
        path = request.url.path.removeprefix(self.prefix)
        self.reads.append((path, request.url.params.get("fields")))

    def assert_creation(self, target: str) -> None:
        assert self.reads == [(f"/metadata/types/name/{target}/customProperties", None)]


@contextmanager
def measure_reads(om: OmClient) -> Iterator[ReadTraffic]:
    traffic = ReadTraffic(om)
    hooks = om.http.event_hooks["request"]
    hooks.append(traffic.observe)
    try:
        yield traffic
    finally:
        hooks.remove(traffic.observe)


async def check_collection(probe: Probe, case: str) -> None:
    """只观测已授权类别读取，确认是预期快照，不能凭 502 认定缺根。"""
    expected_path = httpx.URL(probe.om.base + "/metadata/types/name/" + probe.category).path
    observed = False

    async def inspect(response: httpx.Response) -> None:
        nonlocal observed
        if response.request.url.path != expected_path or response.status_code != 200:
            return
        await response.aread()
        data = response.json()
        assert data.get("id") == str(probe.type_id) and data.get("name") == probe.category
        if case == "missing_root":
            assert "customProperties" not in data
        elif case == "duplicate":
            assert any(row["name"] == NEW.upper() for row in data["customProperties"])
        else:
            assert case == "empty_array" and data["customProperties"] == []
        observed = True

    hooks = probe.om.http.event_hooks["response"]
    with measure_reads(probe.om):
        hooks.append(inspect)
        try:
            base = await probe.prepare("append")
        except ContextureError as exc:
            assert (exc.status_code, exc.code) == {
                "missing_root": (502, "properties.invalid_response"),
                "duplicate": (409, "properties.name_conflict"),
            }[case]
        else:
            assert case == "empty_array" and base.properties == []
        finally:
            hooks.remove(inspect)
    assert observed


async def verify_filtering(env: Isolation, traffic: ReadTraffic, keys: list[str]) -> None:
    """页面预先打开表类别且已加载。操作真实搜索框后读取实际可见原键。"""
    assert keys and ("/metadata/types/name/table", "customProperties") in traffic.reads
    count = len(traffic.reads)
    panel = env.table_panel
    labels = panel.locator("li strong")
    assert sorted(await labels.all_inner_texts()) == sorted(keys)
    await panel.get_by_role("searchbox", name="搜索属性名称").fill("t049-no-match-fixture")
    clear = panel.get_by_role("button", name="清除筛选")
    await clear.wait_for(state="visible")
    assert await labels.all_inner_texts() == []
    assert len(traffic.reads) == count
    await clear.click()
    await labels.first.wait_for(state="visible")
    assert sorted(await labels.all_inner_texts()) == sorted(keys)
    assert len(traffic.reads) == count


class Window(Protocol):
    def open(self, case: str, target: str) -> AbstractAsyncContextManager[Isolation]: ...


async def exercise(env: Isolation, action: str, case: str) -> None:
    """只在专用、按用例授权的夹具中执行。证据计数只统计本用例 049 的 OM 写入。"""
    a, b = env.primary, env.replica
    if (
        case not in CASES.get(action, set())
        or env.authorized != frozenset({action + "_" + case})
        or a.category != ("table" if action in MANAGEMENT else "user")
        or not a.ctx.session_id
        or a.om is b.om
        or a.om.http is b.om.http
        or a.user_id != b.user_id
        or a.type_id != b.type_id
        or a.category != b.category
        or a.ctx.session_id != b.ctx.session_id
        or a.ctx.user_id != b.ctx.user_id
        or a.ctx.tenant_id != b.ctx.tenant_id
    ):
        blocked()
    base = await a.prepare(action)
    prior, refs = await b.snapshot(action)
    check_revision(base.revision, prior.revision)
    if action not in MANAGEMENT:
        assert base.extension is not None
        if case == "last":
            assert len(base.extension) == 1
        else:
            assert base.extension.get("t049.huge") == 9007199254740993
    pre = await env.evidence()
    if not pre.audited or pre.writes or pre.commits:
        blocked()
    if case in ("ordinary", "pending", "unknown"):
        if action != "clear":
            blocked()
        assert base.extension is not None and base.extension[NUMBER] != 73
        try:
            _, pending = await a.attempt(
                action, base.revision, before_send=env.transition if case == "ordinary" else None
            )
        except ContextureError as exc:
            assert (exc.status_code, exc.code) == {
                "ordinary": (409, "om.precondition_failed"),
                "unknown": (502, "properties.unconfirmed"),
            }[case]
        else:
            assert (
                case == "pending"
                and pending.status == "pending_approval"
                and pending.changeRequestId
            )
        for replica in (a, b):
            current, directory = await replica.snapshot(action)
            assert directory == refs and current.properties == base.properties
            if case == "ordinary":
                assert current.tag.version > base.tag.version
                assert matches_extension(base.extension, current.extension, NUMBER, 73)
            else:
                check_revision(current.revision, base.revision)
        evidence = await env.evidence()
        assert evidence.audited and evidence.writes == 1 and evidence.commits == 0
        assert evidence.bio_intact and evidence.relations_intact
        return
    if case in ("revoked", "bio", "rollback"):
        await env.transition(case)
    if case in ("revoked", "bio"):
        try:
            await a.attempt(action, base.revision)
        except ContextureError as exc:
            assert exc.status_code == (403 if case == "revoked" else 409)
        else:
            raise AssertionError("权限或版本变化后仍写入")
        result = await env.evidence()
        assert result.audited and result.writes == 0 and result.commits == 0
        if case == "bio":
            latest, _ = await b.snapshot(action)
            assert (
                latest.tag.version > base.tag.version
                and latest.extension == base.extension
                and result.bio_intact
            )
        return
    if case == "rollback":
        try:
            await a.attempt(action, base.revision)
        except ContextureError as exc:
            assert exc.status_code >= 500
        else:
            raise AssertionError("事务失败未报告")
        for source in (a, b):
            current, directory = await source.snapshot(action)
            check_revision(base.revision, current.revision)
            assert directory == refs
        result = await env.evidence()
        assert (
            result.audited
            and result.rollback
            and result.writes == 1
            and result.commits == 0
            and result.relations_intact
        )
        return
    winner = NEW
    race = case in ("race", "case_race")
    if race:
        if case == "case_race" and action != "append":
            blocked()
        barrier = asyncio.Barrier(2)
        replies = await asyncio.gather(
            a.attempt(action, base.revision, barrier),
            b.attempt(action, base.revision, barrier, uppercase=case == "case_race"),
            return_exceptions=True,
        )
        successes = [x for x in replies if isinstance(x, tuple)]
        assert (
            len(successes) == 1
            and sum(
                isinstance(x, ContextureError) and x.code == "om.precondition_failed"
                for x in replies
            )
            == 1
        )
        body, outcome = successes[0]
        if case == "case_race" and isinstance(replies[1], tuple):
            winner = NEW.upper()
    elif case == "display" and action == "edit":
        body, outcome = await a.attempt(action, base.revision, display=True)
    elif case == "last":
        body, outcome = await a.attempt(action, base.revision)
    else:
        blocked()

    async def verify() -> bool:
        revisions = set()
        for source in (a, b):
            current, fields = await source.snapshot(action)
            assert current.tag.version > base.tag.version and fields == refs
            revisions.add(current.revision)
            rows = current.properties
            if action == "edit":
                draft = PropertyEdit.model_validate(
                    {
                        "name": TEXT,
                        "revision": base.revision,
                        **(
                            {"displayName": "t049 display"}
                            if case == "display"
                            else {"description": "t049-edited"}
                        ),
                    }
                )
                assert matches_definitions(base.properties, rows, draft)
            elif action == "append":
                added = [r for r in rows if r["name"].rstrip(" ").lower() == NEW]
                assert (
                    len(added) == 1
                    and added[0]["name"] == winner
                    and added[0]["description"] == "t049"
                )
                assert added[0]["propertyType"]["id"] == refs["string"]["id"]
                assert added[0]["propertyType"]["name"] == "string"
                assert json.dumps(
                    [r for r in rows if r["name"] != winner], sort_keys=True
                ) == json.dumps(base.properties, sort_keys=True)
            else:
                assert (
                    json.dumps(rows, sort_keys=True) == json.dumps(base.properties, sort_keys=True)
                    and base.extension is not None
                )
                name = TEXT if action == "text" else NUMBER
                assert matches_extension(
                    base.extension,
                    current.extension,
                    name,
                    {"text": "t049  text", "clear": None, "zero": 0}[action],
                )
        return len(revisions) == 1

    verified = "failed"
    try:
        confirmation = await confirm_result(
            body, outcome, verify, expected_id=UUID(base.tag.entity_id)
        )
        assert confirmation["status"] == "completed"
        result = await env.evidence()
        assert result.audited and result.commits == 1 and result.writes == (2 if race else 1)
        assert result.relations_intact and result.bio_intact
        verified = "completed"
    finally:
        a.record(action, "read", verified, verification=True)


ANONYMOUS_READS = (
    "definitions/user",
    "definitions/table",
    "definitions/glossaryTerm",
    "me/values",
    "creation/glossary",
    "creation/glossaryTerm",
)


def anonymous_origin(raw: str) -> str:
    """只接受明确提供的 HTTPS 源，不从共享配置回退到本机。"""
    try:
        url = httpx.URL(raw)
    except httpx.InvalidURL:
        raise ValueError("需要已核准的 HTTPS 源") from None
    if (
        url.scheme != "https"
        or not url.host
        or url.userinfo
        or raw != "https://" + url.netloc.decode("ascii")
        or any(c.isspace() or c in "\\%" for c in raw)
    ):
        raise ValueError("需要已核准的 HTTPS 源")
    return raw


async def verify_anonymous(client: httpx.AsyncClient, path: str) -> None:
    if path not in ANONYMOUS_READS:
        raise ValueError("超出只读范围")
    response = await client.get(ROOT + path, follow_redirects=False)
    if response.status_code != 401:
        raise AssertionError(f"匿名 GET 应返回 401，实际 {response.status_code}")
    if "no-store" not in response.headers.get("cache-control", "").lower().replace(" ", "").split(
        ","
    ):
        raise AssertionError("匿名拒绝缺少 no-store")
    try:
        body = response.json()
    except ValueError:
        raise AssertionError("匿名拒绝缺少 JSON 错误") from None
    if (
        not isinstance(body, dict)
        or set(body) != {"code", "message", "trace_id"}
        or body["code"] != "auth.invalid_token"
        or not all(isinstance(value, str) and value for value in body.values())
    ):
        raise AssertionError("匿名拒绝不符合错误契约")

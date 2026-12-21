"""测试夹具：内存版 OpenMetadata（只实现 005 用到的公开接口子集，行为按 OM 2.0.3 源码核实；
031 起按 2.1.1 补充 ConnectionSecretsGuard 与标签继承）。

仅用于单元与契约测试；生产代码不含任何示例数据（宪法 v2.2.0）。集成测试使用真实 OM。
"""

import json
import re
import uuid
from typing import Any

import httpx

MASK = "*********"
# OM 2.1.1 ConnectionSecretsGuard.SECRETS_REQUIRED 原文
SECRETS_REQUIRED = "The connection now points somewhere else, so enter its secrets again."
TEST_STEPS = {
    "Mysql": [
        ("CheckAccess", True),
        ("GetSchemas", True),
        ("GetTables", True),
        ("GetViews", False),
        ("GetQueries", False),
    ],
    "Postgres": [
        ("CheckAccess", True),
        ("GetDatabases", True),
        ("GetSchemas", True),
        ("GetTables", True),
        ("GetViews", False),
    ],
    "Doris": [
        ("CheckAccess", True),
        ("GetSchemas", True),
        ("GetTables", True),
        ("GetViews", False),
    ],
    "Mssql": [
        ("CheckAccess", True),
        ("GetDatabases", True),
        ("GetSchemas", True),
        ("GetTables", True),
        ("GetViews", False),
        ("GetQueries", False),
    ],
    "Oracle": [
        ("CheckAccess", True),
        ("PackageAccess", False),
        ("GetSchemas", True),
        ("GetTables", True),
        ("GetViews", False),
    ],
}


def _mask(config: dict[str, Any]) -> dict[str, Any]:
    out = json.loads(json.dumps(config))
    if "password" in out:
        out["password"] = MASK
    if isinstance(out.get("authType"), dict) and "password" in out["authType"]:
        out["authType"]["password"] = MASK
    return out


def _exempt(key: str) -> bool:
    lower = key.lower()  # ConnectionSecretsGuard.isExemptField
    return lower.startswith("supports") or lower.endswith(("filterpattern", "description"))


def _target(config: dict[str, Any]) -> Any:
    """连接配置去掉密码与豁免字段后的内容；不同即视为连接目标变化。"""

    def strip(node: Any) -> Any:
        if isinstance(node, dict):
            return {k: strip(v) for k, v in node.items() if k != "password" and not _exempt(k)}
        return node

    return strip(config)


def _masked_password(config: dict[str, Any]) -> bool:
    pw = config.get("password") or (config.get("authType") or {}).get("password")
    return pw == MASK


def _asset(fqn: str) -> dict[str, Any]:
    return {
        "id": str(uuid.uuid5(uuid.NAMESPACE_URL, fqn)),
        "name": fqn.split(".")[-1],
        "fullyQualifiedName": fqn,
        "tags": [],
        "owners": [],
        "domains": [],
        "dataProducts": [],
    }


def _apply(doc: dict[str, Any], ops: list[dict[str, Any]]) -> None:
    """JSON Patch（RFC 6902）的 add / replace / remove 子集。"""
    for op in ops:
        *parents, last = [
            p.replace("~1", "/").replace("~0", "~") for p in op["path"].split("/")[1:]
        ]
        node: Any = doc
        for p in parents:
            node = node[int(p)] if isinstance(node, list) else node[p]
        key: Any = int(last) if isinstance(node, list) else last
        if op["op"] == "remove":
            assert key in node if isinstance(node, dict) else True, (
                f"remove 不存在的路径 {op['path']}"
            )
            del node[key]
        elif op["op"] == "replace":
            assert key in node if isinstance(node, dict) else True, (
                f"replace 不存在的路径 {op['path']}"
            )
            node[key] = op["value"]
        else:
            node[key] = op["value"]


class FakeOM:
    def __init__(self) -> None:
        self.services: dict[str, dict[str, Any]] = {}
        self.secrets: dict[str, str] = {}  # 服务名 -> 明文密码（模拟 SecretsManager）
        self.pipelines: dict[str, dict[str, Any]] = {}  # id -> pipeline
        self.statuses: dict[str, list[dict[str, Any]]] = {}  # pipeline fqn -> runs（新到旧）
        self.workflows: dict[str, dict[str, Any]] = {}
        self.tables: list[dict[str, Any]] = []
        self.assets: dict[str, dict[str, Any]] = {}  # 数据库 / Schema：fqn -> 实体
        self.options: dict[str, list[dict[str, Any]]] = {
            "users": [],
            "teams": [],
            "domains": [],
            "dataProducts": [],
            "classifications": [],
            "tags": [],
            "glossaryTerms": [],
        }
        self.patches: list[tuple[str, list[dict[str, Any]]]] = []
        self.calls: list[tuple[str, str]] = []
        self.fail_deploy = False
        self.test_connection_ok = True
        self.test_steps_override: list[dict[str, Any]] | None = None
        self.down = False
        # 031：OM 2.1.1 的 ConnectionSecretsGuard 只对非管理员、非 bot 调用者生效
        self.caller_admin = False
        self.reject_service_put: str | None = None
        # 006 搜索：索引文档（_source）、术语与标签实体、故障注入、请求记录
        self.search_docs: list[dict[str, Any]] = []
        self.glossary_terms: dict[str, dict[str, Any]] = {}
        self.tag_entities: dict[str, dict[str, Any]] = {}
        self.search_error: httpx.Response | None = None
        self.search_timed_out = False
        self.connect_error = False
        self.search_requests: list[tuple[str, dict[str, str]]] = []
        # 042 外壳：当前用户、Persona、docStore、领域层级、任务数与写信号；每次请求原样记录
        self.requests: list[httpx.Request] = []
        self.me: dict[str, Any] = {
            "id": str(uuid.uuid5(uuid.NAMESPACE_URL, "user1")),
            "name": "user1",
            "displayName": "User One",
            "personas": [],
            "inheritedPersonas": [],
            "defaultPersona": None,
            "defaultDomain": None,
            "teams": [],
        }
        self.personas: dict[str, dict[str, Any]] = {}  # id -> Persona
        self.documents: dict[str, dict[str, Any]] = {}  # fqn -> docStore Document
        self.domain_tree: list[dict[str, Any]] = []
        self.open_tasks = 0
        self.fail_user_patch: int | None = None  # 注入 PATCH /users/{id} 的错误状态码
        self.fail_user_read = False
        self.fail_persona_read: int | None = None  # 注入 GET /personas/{id} 的错误状态码
        self.tasks_without_total = False  # /tasks/visible 响应缺少 paging.total
        self.fail_doc_read: int | None = None
        self.fail_doc_write: int | None = None
        self.pending_change: str | None = None  # 写 docStore 时返回 202 + 该变更请求 ID

    # ---------- 测试辅助 ----------
    def add_tables(
        self,
        service: str,
        database: str,
        schema: str,
        tables: dict[str, list[Any]],
        *,
        table_type: str = "Regular",
        constraints: dict[str, list[dict[str, Any]]] | None = None,
    ) -> None:
        """列可写为名称，或 (名称, dataTypeDisplay, 列约束)。"""
        for fqn in (f"{service}.{database}", f"{service}.{database}.{schema}"):
            self.assets.setdefault(fqn, _asset(fqn))
        for name, cols in tables.items():
            columns = []
            for c in cols:
                cname, ctype, cons = (c, "varchar", None) if isinstance(c, str) else c
                col: dict[str, Any] = {"name": cname, "dataTypeDisplay": ctype, "tags": []}
                if cons:
                    col["constraint"] = cons
                columns.append(col)
            self.tables.append(
                {
                    "id": str(uuid.uuid4()),
                    "name": name,
                    "fullyQualifiedName": f"{service}.{database}.{schema}.{name}",
                    "service": {"name": service},
                    "tableType": table_type,
                    "tableConstraints": (constraints or {}).get(name, []),
                    "columns": columns,
                    "tags": [],
                    "owners": [],
                    "domains": [],
                }
            )

    def add_run(self, pipeline_fqn: str, state: str, start: int, end: int | None = None) -> str:
        run_id = str(uuid.uuid4())
        self.statuses.setdefault(pipeline_fqn, []).insert(
            0,
            {
                "runId": run_id,
                "pipelineState": state,
                "startDate": start,
                "timestamp": start,
                "endDate": end,
                "status": [
                    {
                        "name": "Mysql",
                        "records": 15,
                        "updated_records": 0,
                        "warnings": 0,
                        "errors": 0,
                        "filtered": 0,
                    },
                    {
                        "name": "OpenMetadata",
                        "records": 15,
                        "updated_records": 0,
                        "warnings": 0,
                        "errors": 0,
                        "filtered": 0,
                    },
                ],
            },
        )
        return run_id

    def pipeline_by_name(self, name: str) -> dict[str, Any]:
        return next(p for p in self.pipelines.values() if p["name"] == name)

    # ---------- 传输 ----------
    def add_search_doc(self, entity_type: str, fqn: str, **fields: Any) -> dict[str, Any]:
        """登记一条索引文档（OM 搜索返回的 _source）。"""
        doc: dict[str, Any] = {
            "id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{entity_type}:{fqn}")),
            "entityType": entity_type,
            "name": fqn.split(".")[-1],
            "fullyQualifiedName": fqn,
            "tags": [],
            "owners": [],
            "domains": [],
            **fields,
        }
        self.search_docs.append(doc)
        return doc

    # ---------- 042 外壳辅助 ----------
    def add_persona(
        self, name: str, *, display: str | None = None, default: bool = False
    ) -> dict[str, Any]:
        pid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"persona:{name}"))
        self.personas[pid] = {
            "id": pid,
            "name": name,
            "fullyQualifiedName": name,
            "displayName": display or name,
            "default": default,
        }
        return self.personas[pid]

    @staticmethod
    def ref(entity: dict[str, Any], kind: str) -> dict[str, Any]:
        return {
            "id": entity["id"],
            "type": kind,
            "name": entity["name"],
            "fullyQualifiedName": entity["fullyQualifiedName"],
            "displayName": entity.get("displayName", entity["name"]),
        }

    def assign(self, *personas: dict[str, Any], inherited: tuple[dict[str, Any], ...] = ()) -> None:
        self.me["personas"] = [self.ref(p, "persona") for p in personas]
        self.me["inheritedPersonas"] = [self.ref(p, "persona") for p in inherited]

    def set_default(self, persona: dict[str, Any] | None) -> None:
        self.me["defaultPersona"] = self.ref(persona, "persona") if persona else None

    def add_domain(self, fqn: str, display: str | None = None) -> dict[str, Any]:
        name = fqn.split(".")[-1]
        node = {
            "id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"domain:{fqn}")),
            "name": name,
            "fullyQualifiedName": fqn,
            "displayName": display or name,
            "children": [],
        }
        parent = fqn.rsplit(".", 1)[0] if "." in fqn else None
        siblings = self.domain_tree if parent is None else self._domain(parent)["children"]  # type: ignore[index]
        siblings.append(node)
        return node

    def _domain(self, fqn: str, nodes: list[dict[str, Any]] | None = None) -> dict[str, Any] | None:
        for n in self.domain_tree if nodes is None else nodes:
            if n["fullyQualifiedName"] == fqn:
                return n
            if hit := self._domain(fqn, n["children"]):
                return hit
        return None

    def _system_default(self) -> dict[str, Any] | None:
        return next((p for p in self.personas.values() if p["default"]), None)

    def _logged_in_user(self, fields: str) -> dict[str, Any]:
        wanted = {f.strip() for f in fields.split(",") if f.strip()}
        out = {k: self.me[k] for k in ("id", "name", "displayName")}
        for f in wanted & {"personas", "inheritedPersonas", "teams", "defaultDomain"}:
            out[f] = self.me[f]
        if "defaultPersona" in wanted:
            # OM 读取单个用户时，本人无默认值则回落到系统默认（UserRepository.java:553-554,838-848）
            sysdef = self._system_default()
            own = self.me["defaultPersona"]
            out["defaultPersona"] = own or (self.ref(sysdef, "persona") if sysdef else None)
        return {k: v for k, v in out.items() if v is not None}

    def _patch_user(self, ops: list[dict[str, Any]]) -> httpx.Response:
        if self.fail_user_patch:
            return httpx.Response(self.fail_user_patch, json={"message": "patch rejected"})
        for op in ops:
            field = op["path"].lstrip("/")
            if op["op"] == "remove":
                self.me[field] = None
                continue
            target = op["value"]["id"]
            if field == "defaultPersona":
                persona = self.personas.get(target)
                if persona is None:
                    return httpx.Response(
                        404, json={"message": f"persona instance for {target} not found"}
                    )
                # 原无本人默认值且写入系统默认 → 不保存（UserRepository.java:2238-2264）
                if self.me["defaultPersona"] is None and persona["default"]:
                    continue
                self.me["defaultPersona"] = self.ref(persona, "persona")
            elif field == "defaultDomain":
                dom = next((d for d in self._all_domains() if d["id"] == target), None)
                if dom is None:
                    return httpx.Response(
                        404, json={"message": f"domain instance for {target} not found"}
                    )
                self.me["defaultDomain"] = self.ref(dom, "domain")
        return self._ok(self.me)

    def _all_domains(self, nodes: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for n in self.domain_tree if nodes is None else nodes:
            out.append(n)
            out.extend(self._all_domains(n["children"]))
        return out

    def _write_signal(self, body: Any) -> httpx.Response:
        if self.pending_change:
            return httpx.Response(
                202, json=body, headers={"X-OpenMetadata-Pending-Change": self.pending_change}
            )
        return self._ok(body)

    def _shell(
        self, req: httpx.Request, path: str, q: dict[str, str], body: Any
    ) -> httpx.Response | None:
        m = req.method
        if path == "/users/loggedInUser" and m == "GET":
            if self.fail_user_read:
                return httpx.Response(503, text="down")
            return self._ok(self._logged_in_user(q.get("fields", "")))
        if (mm := re.fullmatch(r"/users/([0-9a-f-]{36})", path)) and m == "PATCH":
            if mm.group(1) != self.me["id"]:
                return httpx.Response(403, json={"message": "not allowed"})
            return self._patch_user(json.loads(req.content))
        if path == "/personas" and m == "GET":
            limit, offset = int(q.get("limit", "10")), int(q.get("offset", "0"))
            offset = int(q.get("after", offset))
            everyone = list(self.personas.values())
            page = everyone[offset : offset + limit]
            paging: dict[str, Any] = {"total": len(everyone)}
            if offset + len(page) < len(everyone):
                paging["after"] = str(offset + len(page))
            return self._ok({"data": page, "paging": paging})
        if (mm := re.fullmatch(r"/personas/([0-9a-f-]{36})", path)) and m == "GET":
            if self.fail_persona_read:
                return httpx.Response(
                    self.fail_persona_read, json={"message": "persona read failed"}
                )
            hit = self.personas.get(mm.group(1))
            return self._ok(hit) if hit else httpx.Response(404, json={"message": "not found"})
        if (mm := re.fullmatch(r"/docStore/name/(.+)", path)) and m == "GET":
            if self.fail_doc_read:
                return httpx.Response(self.fail_doc_read, json={"message": "doc read failed"})
            doc = self.documents.get(mm.group(1))
            return self._ok(doc) if doc else httpx.Response(404, json={"message": "not found"})
        if path == "/docStore" and m == "POST":
            if self.fail_doc_write:
                return httpx.Response(self.fail_doc_write, json={"message": "doc write denied"})
            doc = {**body, "id": str(uuid.uuid4())}
            self.documents[body["fullyQualifiedName"]] = doc
            return self._write_signal(doc)
        if (mm := re.fullmatch(r"/docStore/([0-9a-f-]{36})", path)) and m == "PATCH":
            if self.fail_doc_write:
                return httpx.Response(self.fail_doc_write, json={"message": "doc write denied"})
            doc = next((d for d in self.documents.values() if d["id"] == mm.group(1)), None)
            if doc is None:
                return httpx.Response(404, json={"message": "not found"})
            if self.pending_change:
                return self._write_signal(doc)  # 待审批：未生效
            _apply(doc, json.loads(req.content))
            return self._ok(doc)
        if (mm := re.fullmatch(r"/domains/name/(.+)", path)) and m == "GET":
            dom = self._domain(mm.group(1))
            if dom is None:
                return httpx.Response(404, json={"message": "not found"})
            return self._ok({k: v for k, v in dom.items() if k != "children"})
        if path == "/domains/hierarchy" and m == "GET":
            limit, offset = int(q.get("limit", "10")), int(q.get("offset", "0"))
            page = self.domain_tree[offset : offset + limit]
            return self._ok({"data": page, "paging": {"total": len(self.domain_tree)}})
        if path == "/tasks/visible" and m == "GET":
            if self.tasks_without_total:
                return self._ok({"data": [], "paging": {}})
            return self._ok({"data": [], "paging": {"total": self.open_tasks}})
        return None

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def _handle(self, req: httpx.Request) -> httpx.Response:
        if self.down:
            return httpx.Response(503, text="down")
        if self.connect_error:
            raise httpx.ConnectError("fake OM: connection refused", request=req)
        path = req.url.path.removeprefix("/api/v1")
        self.calls.append((req.method, path))
        body = json.loads(req.content) if req.content else None
        q = dict(req.url.params)
        m = req.method
        self.requests.append(req)
        if (shell := self._shell(req, path, q, body)) is not None:
            return shell

        if path.startswith("/search/"):
            self.search_requests.append((path, q))
            if self.search_error is not None:
                return self.search_error
            return self._search(path, q)
        if mm := re.fullmatch(r"/glossaryTerms/name/(.+)", path):
            hit = self.glossary_terms.get(mm.group(1))
            return self._ok(hit) if hit else httpx.Response(404, json={"message": "not found"})
        if mm := re.fullmatch(r"/tags/name/(.+)", path):
            hit = self.tag_entities.get(mm.group(1))
            return self._ok(hit) if hit else httpx.Response(404, json={"message": "not found"})
        if path == "/services/databaseServices" and m == "GET":
            return self._ok(
                {
                    "data": [self._service_view(s) for s in self.services.values()],
                    "paging": {"total": len(self.services)},
                }
            )
        if path == "/services/databaseServices" and m == "PUT":
            assert body is not None
            name = body["name"]
            cfg = body["connection"]["config"]
            if self.reject_service_put:
                return httpx.Response(400, json={"code": 400, "message": self.reject_service_put})
            if guard := self._secrets_guard(name, cfg):
                return guard
            pw = cfg.get("password") or (cfg.get("authType") or {}).get("password")
            if pw and pw != MASK:
                self.secrets[name] = pw
            existing = self.services.get(name)
            sid = existing["id"] if existing else str(uuid.uuid4())
            self.services[name] = {
                **(existing or {}),
                **body,
                "id": sid,
                "fullyQualifiedName": name,
            }
            return self._ok(self._service_view(self.services[name]), 201 if not existing else 200)
        if mm := re.fullmatch(r"/services/databaseServices/name/(.+)", path):
            svc = self.services.get(mm.group(1))
            return (
                self._ok(self._service_view(svc))
                if svc
                else httpx.Response(404, json={"message": "not found"})
            )

        if path == "/services/ingestionPipelines" and m == "GET":
            data = [
                p
                for p in self.pipelines.values()
                if not q.get("service") or p["service"]["name"] == q["service"]
            ]
            return self._ok(
                {"data": [self._pipeline_view(p) for p in data], "paging": {"total": len(data)}}
            )
        if path == "/services/ingestionPipelines" and m in ("POST", "PUT"):
            assert body is not None
            svc = next(s for s in self.services.values() if s["id"] == body["service"]["id"])
            existing = next((p for p in self.pipelines.values() if p["name"] == body["name"]), None)
            pid = existing["id"] if existing else str(uuid.uuid4())
            fqn = f"{svc['name']}.{body['name']}"
            self.pipelines[pid] = {
                **body,
                "id": pid,
                "fullyQualifiedName": fqn,
                "service": {"id": svc["id"], "name": svc["name"], "type": "databaseService"},
                "deployed": existing["deployed"] if existing else False,
                "updatedAt": int(__import__("time").time() * 1000),
                "enabled": existing["enabled"] if existing else True,
            }
            return self._ok(self._pipeline_view(self.pipelines[pid]), 201)
        if mm := re.fullmatch(r"/services/ingestionPipelines/deploy/(.+)", path):
            if self.fail_deploy:
                return httpx.Response(
                    400,
                    json={
                        "message": "Failed to deploy Ingestion Pipeline due to airflow API "
                        "returned Internal Server Error"
                    },
                )
            self.pipelines[mm.group(1)]["deployed"] = True
            return self._ok({"code": 200, "reason": "deployed"})
        if mm := re.fullmatch(r"/services/ingestionPipelines/trigger/(.+)", path):
            p = self.pipelines[mm.group(1)]
            self.add_run(p["fullyQualifiedName"], "queued", 1_794_000_000_000)
            return self._ok({"code": 200})
        if mm := re.fullmatch(r"/services/ingestionPipelines/toggleIngestion/(.+)", path):
            p = self.pipelines[mm.group(1)]
            p["enabled"] = not p["enabled"]
            return self._ok(self._pipeline_view(p))
        if mm := re.fullmatch(r"/services/ingestionPipelines/logs/(.+)/last", path):
            return self._ok({"ingestion_task": "INFO 采集完成（测试夹具日志）", "total": "1"})
        if mm := re.fullmatch(r"/services/ingestionPipelines/(.+)/pipelineStatus", path):
            return self._ok({"data": list(self.statuses.get(mm.group(1), []))})
        if (mm := re.fullmatch(r"/services/ingestionPipelines/(.+)", path)) and m == "DELETE":
            self.pipelines.pop(mm.group(1), None)
            return self._ok({})
        if mm := re.fullmatch(
            r"/services/testConnectionDefinitions/name/(\w+)\.testConnectionDefinition", path
        ):
            steps = TEST_STEPS[mm.group(1)]
            return self._ok({"steps": [{"name": n, "mandatory": mand} for n, mand in steps]})

        if path == "/automations/workflows" and m == "POST":
            assert body is not None
            request = body.get("request") or {}
            if request.get("serviceName") and (
                guard := self._secrets_guard(
                    request["serviceName"], request["connection"]["config"]
                )
            ):
                return guard
            wid = str(uuid.uuid4())
            self.workflows[wid] = {**body, "id": wid, "status": "Pending"}
            return self._ok(self.workflows[wid], 201)
        if mm := re.fullmatch(r"/automations/workflows/trigger/(.+)", path):
            wf = self.workflows[mm.group(1)]
            ctype = wf["request"]["connectionType"]
            steps = TEST_STEPS[ctype]
            if self.test_steps_override is not None:
                result = self.test_steps_override
                wf["status"] = "Successful"
            elif self.test_connection_ok:
                result = [{"name": n, "mandatory": mand, "passed": True} for n, mand in steps]
                wf["status"] = "Successful"
            else:
                result = [
                    {
                        "name": "CheckAccess",
                        "mandatory": True,
                        "passed": False,
                        "message": "Access denied for user",
                    }
                ]
                wf["status"] = "Failed"
            wf["response"] = {"status": wf["status"], "steps": result}
            return self._ok({"code": 200})
        if mm := re.fullmatch(r"/automations/workflows/(.+)", path):
            wid = mm.group(1)
            if m == "DELETE":
                self.workflows.pop(wid, None)
                return self._ok({})
            wf = self.workflows.get(wid)
            return self._ok(wf) if wf else httpx.Response(404, json={"message": "not found"})

        if mm := re.fullmatch(r"/(databases|databaseSchemas|tables)/name/(.+)", path):
            kind, fqn = mm.groups()
            hit = self._entity(fqn)
            if hit is None or (kind == "tables") != (hit in self.tables):
                return httpx.Response(404, json={"message": "not found"})
            return self._ok(self._inherited(hit))
        if (
            mm := re.fullmatch(
                r"/(databases|databaseSchemas|tables|services/databaseServices)/([0-9a-f-]{36})",
                path,
            )
        ) and m == "PATCH":
            assert req.headers["content-type"] == "application/json-patch+json"
            target = self._by_id(mm.group(2))
            if target is None:
                return httpx.Response(404, json={"message": "not found"})
            ops = json.loads(req.content)
            self.patches.append((target["fullyQualifiedName"], ops))
            _apply(target, ops)
            return self._ok(self._inherited(target))
        if path == "/databaseSchemas" and m == "GET":
            db = q.get("database")
            data = [
                a
                for f, a in sorted(self.assets.items())
                if f.count(".") == 2 and f.startswith(f"{db}.")
            ]
            return self._ok({"data": data, "paging": {"total": len(data)}})
        if (opt := path.strip("/")) in (
            "users",
            "teams",
            "domains",
            "dataProducts",
            "classifications",
            "tags",
            "glossaryTerms",
        ) and m == "GET":
            data = self.options[opt]
            if opt == "tags" and q.get("parent"):
                data = [t for t in data if t["fullyQualifiedName"].startswith(q["parent"] + ".")]
            return self._ok({"data": data, "paging": {"total": len(data)}})
        if mm := re.fullmatch(r"/classifications/name/(.+)", path):
            hit = next(
                (c for c in self.options["classifications"] if c["name"] == mm.group(1)), None
            )
            return self._ok(hit) if hit else httpx.Response(404, json={"message": "not found"})
        if path == "/databases" and m == "GET":
            # OM：DatabaseResource 支持 service 过滤
            fqns = sorted(
                {
                    ".".join(t["fullyQualifiedName"].split(".")[:2])
                    for t in self.tables
                    if t["service"]["name"] == q.get("service")
                }
            )
            data = [{"name": f.split(".")[1], "fullyQualifiedName": f} for f in fqns]
            return self._ok({"data": data, "paging": {"total": len(data)}})
        if path == "/tables" and m == "GET":
            # OM：TableResource 只支持 database / databaseSchema 过滤，不支持 service
            assert "service" not in q, "OM /tables 不支持 service 过滤"
            prefix = q.get("databaseSchema") or q.get("database")
            data = [t for t in self.tables if t["fullyQualifiedName"].startswith(f"{prefix}.")]
            return self._ok({"data": data, "paging": {"total": len(data)}})
        return httpx.Response(404, json={"message": f"fake OM: {m} {path}"})

    # ---------- 006 搜索（只模拟 OM 返回结构，不求值 DSL；过滤正确性由集群集成测试验证） ----------
    def _docs_for(self, index: str) -> list[dict[str, Any]]:
        if index in ("dataAsset", "all"):
            return list(self.search_docs)
        return [d for d in self.search_docs if d["entityType"] == index]

    @staticmethod
    def _values(doc: dict[str, Any], field: str) -> list[str]:
        nodes: list[Any] = [doc]
        for part in field.removesuffix(".keyword").split("."):
            nxt: list[Any] = []
            for n in nodes:
                v = n.get(part) if isinstance(n, dict) else None
                nxt.extend(v if isinstance(v, list) else [v] if v is not None else [])
            nodes = nxt
        return [str(v) for v in nodes if not isinstance(v, dict)]

    def _search(self, path: str, q: dict[str, str]) -> httpx.Response:
        if path == "/search/aggregate":
            docs = self._docs_for(q.get("index", "table"))
            field = q["field"]
            counts: dict[str, int] = {}
            for d in docs:
                for v in set(self._values(d, field)):
                    key = v.lower() if field != "entityType.keyword" else v
                    counts[key] = counts.get(key, 0) + 1
            size = int(q.get("size", 10))
            buckets = []
            for key in sorted(counts)[:size]:
                bucket: dict[str, Any] = {"key": key, "doc_count": counts[key]}
                if q.get("sourceFields"):
                    label_field = q["sourceFields"].split(",")[0]
                    src = next(
                        (d for d in docs if key in [x.lower() for x in self._values(d, field)]),
                        {},
                    )
                    labels = self._values(src, label_field)
                    bucket["top_hits#top"] = {
                        "hits": {"hits": [{"_source": {label_field: labels[0] if labels else key}}]}
                    }
                buckets.append(bucket)
            return self._ok({"aggregations": {f"sterms#{field}": {"buckets": buckets}}})
        index = q.get("index", "dataAsset")
        docs = self._docs_for(index)
        text = q.get("q", "*")
        if text not in ("", "*"):
            needle = text.lower().replace("\\", "")
            docs = [
                d
                for d in docs
                if needle in (d.get("name") or "").lower()
                or needle in (d.get("displayName") or "").lower()
                or needle in (d.get("description") or "").lower()
            ]
        type_counts: dict[str, int] = {}
        for d in docs:
            type_counts[d["entityType"]] = type_counts.get(d["entityType"], 0) + 1
        aggs = {
            "sterms#entityType": {
                "buckets": [{"key": k, "doc_count": v} for k, v in sorted(type_counts.items())]
            }
        }
        if path == "/search/entityTypeCounts":
            # 2.1.1 实测（031）：该接口的聚合名为 entityType（2.0.3 为 sterms#entityType）；
            # /search/query 仍带 sterms# 前缀
            return self._ok(
                {
                    "hits": {"total": {"value": len(docs)}, "hits": []},
                    "aggregations": {"entityType": aggs["sterms#entityType"]},
                }
            )
        start, size = int(q.get("from", 0)), int(q.get("size", 10))
        hits = []
        for d in docs[start : start + size]:
            hit: dict[str, Any] = {"_id": d["id"], "_source": d}
            if text not in ("", "*"):
                hl = {}
                for f in ("name", "displayName", "description"):
                    value = d.get(f) or ""
                    pos = value.lower().find(text.lower())
                    if pos >= 0:
                        hl[f] = [
                            value[:pos]
                            + '<span class="text-highlighter">'
                            + value[pos : pos + len(text)]
                            + "</span>"
                            + value[pos + len(text) :]
                        ]
                if hl:
                    hit["highlight"] = hl
            hits.append(hit)
        return self._ok(
            {
                "took": 1,
                "timed_out": self.search_timed_out,
                "hits": {"total": {"value": len(docs), "relation": "eq"}, "hits": hits},
                "aggregations": aggs,
            }
        )

    def _entity(self, fqn: str) -> dict[str, Any] | None:
        if fqn in self.assets:
            return self.assets[fqn]
        if fqn in self.services:
            return self.services[fqn]
        return next((t for t in self.tables if t["fullyQualifiedName"] == fqn), None)

    def _by_id(self, eid: str) -> dict[str, Any] | None:
        pool = [*self.assets.values(), *self.services.values(), *self.tables]
        return next((e for e in pool if e["id"] == eid), None)

    def read_entity(self, fqn: str) -> dict[str, Any]:
        """按 OM 读取接口的形状返回实体（含继承字段），供测试断言。"""
        return self._inherited(self._entity(fqn) or {"fullyQualifiedName": fqn})

    def _inherited(self, e: dict[str, Any]) -> dict[str, Any]:
        """按 OM setInheritedFields：域 服务→库→Schema→表；负责人 库→Schema→表；
        带 fields 读取时不解析保留周期继承（DatabaseSchemaRepository / TableRepository）；
        2.1 起标签也继承（见下）。"""
        out = json.loads(json.dumps(e))
        fqn = e["fullyQualifiedName"]
        if "." not in fqn:
            return out
        parent = self._inherited(self._entity(fqn.rsplit(".", 1)[0]) or {"fullyQualifiedName": ""})
        for field in ("domains", "owners"):
            if field == "owners" and fqn.count(".") == 1:
                continue  # 数据库不继承服务负责人
            if not out.get(field) and parent.get(field):
                out[field] = [{**r, "inherited": True} for r in parent[field]]
        # 031：OM 2.1 EntityRepository.inheritTags——上级（已含更上级）的标签以 Derived 合并；
        # 本级已有同名标签或与本级标签同属互斥分类时跳过
        own = out.get("tags") or []
        names = {t["tagFQN"] for t in own}
        own_classes = {t["tagFQN"].rsplit(".", 1)[0] for t in own}
        exclusive = {
            c["name"] for c in self.options["classifications"] if c.get("mutuallyExclusive")
        }
        exclusive.add("Tier")
        for t in parent.get("tags") or []:
            cls = t["tagFQN"].rsplit(".", 1)[0]
            if t["tagFQN"] in names or (cls in own_classes and cls in exclusive):
                continue
            names.add(t["tagFQN"])
            own = [*own, {**t, "labelType": "Derived"}]
        if own:
            out["tags"] = own
        return out

    def _secrets_guard(self, name: str, cfg: dict[str, Any]) -> httpx.Response | None:
        stored = self.services.get(name)
        if self.caller_admin or stored is None or not _masked_password(cfg):
            return None
        if _target(cfg) == _target(stored["connection"]["config"]):
            return None
        return httpx.Response(400, json={"code": 400, "message": SECRETS_REQUIRED})

    def _service_view(self, svc: dict[str, Any]) -> dict[str, Any]:
        out = json.loads(json.dumps(svc))
        out["connection"] = {"config": _mask(svc["connection"]["config"])}
        return out

    def _pipeline_view(self, p: dict[str, Any]) -> dict[str, Any]:
        out = json.loads(json.dumps(p))
        runs = self.statuses.get(p["fullyQualifiedName"]) or []
        if runs:
            out["pipelineStatuses"] = runs[:5]  # OM：最近执行记录数组
        return out

    @staticmethod
    def _ok(body: Any, status: int = 200) -> httpx.Response:
        return httpx.Response(status, json=body)

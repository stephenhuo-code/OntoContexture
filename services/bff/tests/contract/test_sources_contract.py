"""005 契约：/bff/v1/sources* 的状态码与响应结构（contracts/openapi/bff.yaml），以内存 OM
夹具运行真实代码。"""

import jsonschema
import pytest
from contract_helpers import ERROR, check, make
from om_fake import FakeOM
from sources_helpers import upsert


def test_create_get_list_match_contract_and_mask_password() -> None:
    om = FakeOM()
    c = make(om)
    resp = c.post("/bff/v1/sources", json=upsert())
    assert resp.status_code == 201, resp.text
    check(resp.json(), "SourceDetail")
    assert "secret-pw" not in resp.text
    got = c.get("/bff/v1/sources/mock-mes")
    assert got.status_code == 200
    check(got.json(), "SourceDetail")
    listed = c.get("/bff/v1/sources")
    assert listed.status_code == 200
    for item in listed.json()["data"]:
        check(item, "SourceSummary")
    assert "secret-pw" not in listed.text + got.text


def test_conflict_not_found_immutable_and_invalid() -> None:
    om = FakeOM()
    c = make(om)
    assert c.post("/bff/v1/sources", json=upsert()).status_code == 201
    dup = c.post("/bff/v1/sources", json=upsert())
    assert dup.status_code == 409 and dup.json()["code"] == "source.name_conflict"
    jsonschema.validate(dup.json(), ERROR)
    assert c.get("/bff/v1/sources/nope").json()["code"] == "source.not_found"
    imm = c.put(
        "/bff/v1/sources/mock-mes",
        json=upsert(serviceType="Postgres", connection={**upsert()["connection"]}),
    )
    assert imm.status_code == 400 and imm.json()["code"] == "source.immutable_field"
    bad = c.post("/bff/v1/sources", json=upsert(name="Bad_Name"))
    assert bad.status_code == 422 and bad.json()["code"] == "request.invalid"


def test_test_connection_flow_matches_contract() -> None:
    c = make(FakeOM())
    started = c.post(
        "/bff/v1/sources/test-connection",
        json={"serviceType": "Mysql", "connection": upsert()["connection"]},
    )
    assert started.status_code == 202
    check(started.json(), "TestConnectionResult")
    result = c.get(f"/bff/v1/sources/test-connection/{started.json()['workflowId']}")
    assert result.status_code == 200
    check(result.json(), "TestConnectionResult")


def test_upstream_unavailable_is_502_without_data() -> None:
    om = FakeOM()
    om.down = True
    resp = make(om).get("/bff/v1/sources")
    assert resp.status_code == 502
    assert resp.json()["code"] == "upstream.unavailable"
    assert "data" not in resp.json()


@pytest.mark.parametrize("method,path", [("GET", "/bff/v1/sources"), ("POST", "/bff/v1/sources")])
def test_business_user_forbidden(method: str, path: str) -> None:
    resp = make(FakeOM(), roles=("business-user",)).request(method, path, json=upsert())
    assert resp.status_code == 403


def test_secret_required_matches_contract() -> None:
    """031 C2（FR-018）：改连接目标但未重填密码 → 400 source.secret_required（bff.yaml 0.3.1）。"""
    om = FakeOM()
    c = make(om)
    assert c.post("/bff/v1/sources", json=upsert()).status_code == 201
    conn = {**upsert()["connection"], "hostPort": "other:3306", "password": "*********"}
    resp = c.put("/bff/v1/sources/mock-mes", json=upsert(connection=conn))
    assert resp.status_code == 400
    jsonschema.validate(resp.json(), ERROR)
    assert resp.json()["code"] == "source.secret_required"
    tc = c.post(
        "/bff/v1/sources/test-connection",
        json={"serviceName": "mock-mes", "serviceType": "Mysql", "connection": conn},
    )
    assert tc.status_code == 400 and tc.json()["code"] == "source.secret_required"


def test_contract_documents_secret_required() -> None:
    from contract_helpers import SPEC

    # 0.3.1 引入；之后的版本只新增（044 升到 0.4.0）
    major, minor, patch = (int(x) for x in SPEC["info"]["version"].split("."))
    assert (major, minor, patch) >= (0, 3, 1)
    assert "source.secret_required" in SPEC["info"]["description"]
    for path, op in (
        ("/bff/v1/sources/{name}", "put"),
        ("/bff/v1/sources/test-connection", "post"),
    ):
        assert "source.secret_required" in SPEC["paths"][path][op]["responses"]["400"].get(
            "description", ""
        )
    pw = SPEC["components"]["schemas"]["ConnectionInput"]["properties"]["password"]
    assert "连接目标不变" in pw["description"]

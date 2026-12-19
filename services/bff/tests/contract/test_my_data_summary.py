from my_data_samples import BASE, TABLE, client


def test_invalid_refs() -> None:
    c = client()
    for ref in (
        {"entityType": "table", "id": "bad", "fqn": "x"},
        {"entityType": "tableColumn", "id": "x", "fqn": "x"},
        {"entityType": "tableColumn", "id": "y", "fqn": "x", "parentTableId": TABLE},
        {"entityType": "table", "id": TABLE, "fqn": "x", "parentTableId": TABLE},
    ):
        r = c.post(BASE + "/summary", json={"search": {"tab": "owned", "page": 1}, "asset": ref})
        assert r.status_code == 422


def test_selection_requires_current_page_identity_and_permission() -> None:
    from dataclasses import replace
    from typing import Any, cast

    from fastapi import FastAPI
    from my_data_samples import ME, OTHER, TrustedRead, hit, response

    from contexture_bff.adapters.om_my_data import Scope
    from contexture_core.auth import RequestContext

    class Changing(TrustedRead):
        timeout = False

        async def read(
            self, ctx: RequestContext, path: str, params: dict[str, Any]
        ) -> dict[str, Any]:
            if self.timeout:
                raise TimeoutError
            if path == "/search/query" and params.get("size") == 50:
                return response(*(hit(i) for i in range(1, 27)))
            return await super().read(ctx, path, params)

    c = client()
    gate = Changing()
    gate.evidence = replace(gate.evidence, follow_filter_limit=1)
    cast(FastAPI, c.app).state.services.my_data = gate
    query = {"tab": "following", "type": "table", "page": 1}
    asset = {"entityType": "table", "id": TABLE, "fqn": "svc.db.schema.item1"}
    url = BASE + "/summary"
    gate.scope = Scope(ME, (), frozenset({TABLE}), None)
    gate.entity["owners"] = []
    gate.entity["domains"] = []
    gate.entity["followers"] = [{"id": ME}]
    gate.entity.pop("description")
    body = {"search": query, "asset": asset}
    for bad in ({}, {"search": query}, {"asset": asset}):
        assert c.post(url, json=bad).status_code == 422
    for mismatch in ({"id": OTHER}, {"fqn": "other"}):
        assert c.post(url, json={**body, "asset": asset | mismatch}).status_code == 409
    data = c.post(url, json=body).json()
    assert data["unavailable"] == ["description"]
    assert not data["canChangeFollow"] and "recheckProof" not in data
    assert gate.params[-1]["fields"] == "owners,domains"
    gate.entity["owners"] = [{"id": OTHER, "type": "user", "deleted": True, "name": "removed"}]
    r = c.post(url, json=body)
    assert "removed" not in r.text and "owners" in r.json()["unavailable"]
    stale = {"page": 2, "tab": "owned", "priorPrefix": "0" * 64}
    last = hit(26)["_source"]
    ref = {"id": last["id"], "entityType": "table", "fqn": last["fullyQualifiedName"]}
    assert c.post(url, json={"asset": ref, "search": stale}).status_code == 409
    gate.timeout = True
    assert c.post(url, json=body).status_code == 504
    gate.denied = True
    assert c.post(url, json=body).status_code == 403

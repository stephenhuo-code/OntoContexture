"""042 写结果识别（contracts/om-client-rules.md 第 4 节，research R9）。"""

import uuid

import httpx
import pytest
from bff_fakes import user_context
from sources_helpers import FakeExchanger

from contexture_bff.adapters.om_client import OmClient, WriteOutcome
from contexture_core.errors import ContextureError, UpstreamUnavailable

CTX = user_context()


def client(response: httpx.Response) -> OmClient:
    return OmClient(
        om_url="http://om:8585",
        exchanger=FakeExchanger(),
        http=httpx.AsyncClient(transport=httpx.MockTransport(lambda _req: response)),
    )


async def test_202_pending_change_is_pending_approval() -> None:
    cr = str(uuid.uuid4())
    resp = httpx.Response(
        202, json={"name": "before"}, headers={"X-OpenMetadata-Pending-Change": cr}
    )
    body, outcome = await client(resp).request_write(CTX, "PATCH", "/tables/x", patch=[])
    assert body == {"name": "before"}
    assert outcome == WriteOutcome(status="pending_approval", changeRequestId=cr)


async def test_job_body_is_in_progress() -> None:
    resp = httpx.Response(200, json={"jobId": "job-1", "message": "Bulk operation started"})
    _, outcome = await client(resp).request_write(CTX, "PUT", "/tables/bulk", json_body={})
    assert outcome == WriteOutcome(
        status="in_progress", jobId="job-1", message="Bulk operation started"
    )


async def test_job_with_pending_count() -> None:
    resp = httpx.Response(
        200, json={"jobId": "job-2"}, headers={"X-OpenMetadata-Pending-Change-Count": "3"}
    )
    _, outcome = await client(resp).request_write(CTX, "PUT", "/tables/bulk", json_body={})
    assert outcome.status == "in_progress"
    assert outcome.pendingChangeCount == 3


@pytest.mark.parametrize("status", [200, 201, 204])
async def test_other_2xx_is_completed(status: int) -> None:
    resp = httpx.Response(status, json={"id": "1"} if status != 204 else None)
    _, outcome = await client(resp).request_write(CTX, "PUT", "/tables", json_body={})
    assert outcome == WriteOutcome(status="completed")


async def test_completed_with_positive_pending_count() -> None:
    resp = httpx.Response(200, json={}, headers={"X-OpenMetadata-Pending-Change-Count": "2"})
    _, outcome = await client(resp).request_write(CTX, "PUT", "/x", json_body={})
    assert outcome == WriteOutcome(status="completed", pendingChangeCount=2)


async def test_completed_ignores_zero_or_bad_pending_count() -> None:
    for raw in ("0", "abc"):
        resp = httpx.Response(200, json={}, headers={"X-OpenMetadata-Pending-Change-Count": raw})
        _, outcome = await client(resp).request_write(CTX, "PUT", "/x", json_body={})
        assert outcome == WriteOutcome(status="completed")


@pytest.mark.parametrize(
    ("status", "code"),
    [(403, "auth.om_forbidden"), (404, "upstream.not_found"), (409, "upstream.rejected")],
)
async def test_errors_keep_existing_mapping(status: int, code: str) -> None:
    resp = httpx.Response(status, json={"message": "nope"})
    with pytest.raises(ContextureError) as exc:
        await client(resp).request_write(CTX, "PATCH", "/x", patch=[])
    assert exc.value.code == code
    assert exc.value.message == "nope"


async def test_5xx_is_unavailable() -> None:
    with pytest.raises(UpstreamUnavailable):
        await client(httpx.Response(503, text="down")).request_write(CTX, "PATCH", "/x", patch=[])


def test_outcome_serialisation_omits_absent_fields() -> None:
    assert WriteOutcome(status="completed").model_dump(exclude_none=True) == {"status": "completed"}

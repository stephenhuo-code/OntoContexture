"""内存传输验证 OM 出站追踪与日志，不向外发送请求。"""

import logging

import httpx
import pytest
from bff_fakes import user_context
from opentelemetry import trace
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from sources_helpers import FakeExchanger

from contexture_bff.adapters.om_client import OmClient
from contexture_core import telemetry
from contexture_core.errors import UpstreamUnavailable


@pytest.mark.parametrize("mode", ["read", "error", "timeout", "write"])
async def test_safe_outbound(
    caplog: pytest.LogCaptureFixture, spans: InMemorySpanExporter, mode: str
) -> None:
    seen: list[httpx.Request] = []

    def send(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if mode == "timeout":
            raise httpx.ReadTimeout("private-query", request=request)
        return httpx.Response(
            503 if mode == "error" else 200, json={"id": path.split("/")[-1], "version": 1.7}
        )

    async with telemetry.traced_client(transport=httpx.MockTransport(send)) as http:
        om = OmClient(om_url="http://om", exchanger=FakeExchanger(), http=http)
        ctx = user_context()
        path = "/users/33333333-3333-4333-8333-333333333333"
        with (
            caplog.at_level(logging.INFO),
            trace.get_tracer(__name__).start_as_current_span("parent") as parent,
        ):
            if mode == "write":
                _, tag = await om.request_versioned(ctx, path)
                await om.request_write_if_match(
                    ctx,
                    "PATCH",
                    path,
                    etag=tag,
                    patch=[{"op": "replace", "path": "/description", "value": "private-bio"}],
                )
                assert seen[-1].headers["if-match"] == 'W/"1.7"'
            else:
                call = om.request(
                    ctx, "GET", "/users/name/private-user", params={"q": "private-query"}
                )
                if mode == "read":
                    await call
                else:
                    with pytest.raises(UpstreamUnavailable):
                        await call
                assert seen[0].url.params["q"] == "private-query"
    assert all(r.headers["authorization"] == "Bearer om-token" for r in seen)
    children = [s for s in spans.get_finished_spans() if s.parent == parent.get_span_context()]
    assert len(children) == len(seen)
    for span, req in zip(children, seen, strict=True):
        assert span.context and f"{span.context.span_id:016x}" in req.headers["traceparent"]
        assert (
            span.attributes
            and span.attributes.get("http.request.method", span.attributes.get("http.method"))
            == req.method
        )
        assert span.status.is_ok == (mode in ("read", "write"))
    output = caplog.text + "".join(s.to_json() for s in children)
    for secret in ("private-user", "private-query", "private-bio", "om-token", '1.7"', path):
        assert secret not in output


async def test_om_http_metrics_do_not_export_sensitive_attributes() -> None:
    """先用普通请求验证内存采集器有效，再核验同客户端的 OM 出站。"""
    from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import InMemoryMetricReader

    reader = InMemoryMetricReader()
    provider = MeterProvider(metric_readers=[reader], shutdown_on_exit=False)
    identifier = "33333333-3333-4333-8333-333333333333"
    requests: list[httpx.Request] = []

    def send(req: httpx.Request) -> httpx.Response:
        requests.append(req)
        return httpx.Response(200, json={"id": identifier, "version": 9.8})

    try:
        async with httpx.AsyncClient(transport=httpx.MockTransport(send)) as http:
            HTTPXClientInstrumentor.instrument_client(http, meter_provider=provider)
            await http.get("https://control.invalid/health")
            control = reader.get_metrics_data()
            assert control and control.resource_metrics
            om = OmClient(om_url="https://private-om.invalid", exchanger=FakeExchanger(), http=http)
            ctx = user_context()
            path = "/users/" + identifier
            _, tag = await om.request_versioned(ctx, path, params={"q": "private@invalid.example"})
            await om.request_write_if_match(
                ctx,
                "PATCH",
                path,
                etag=tag,
                patch=[{"op": "replace", "path": "/description", "value": "private-draft"}],
            )
            assert [r.method for r in requests] == ["GET", "GET", "PATCH"]
            assert requests[-1].headers["if-match"] == 'W/"9.8"'
            exported = reader.get_metrics_data()
            assert exported and exported.resource_metrics
            text = exported.to_json()
            for private in (
                "private-om",
                identifier,
                "om-token",
                "private@invalid.example",
                "private-draft",
                "W/",
            ):
                assert private not in text
    finally:
        provider.shutdown()

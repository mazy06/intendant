"""Adaptateur OpenTelemetry du port `Tracer` et configuration de l'export OTLP."""

from __future__ import annotations

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from intendant.socle.observabilite.tracing import OtelTracer, configure_tracing

pytestmark = pytest.mark.contract


@pytest.fixture
def exporter() -> InMemorySpanExporter:
    return InMemorySpanExporter()


@pytest.fixture
def tracer(exporter: InMemorySpanExporter) -> OtelTracer:
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return OtelTracer(provider, product="socle")


def test_span_carries_org_unit_and_product(
    tracer: OtelTracer, exporter: InMemorySpanExporter
) -> None:
    with tracer.span("pack.resolve", "exemple-france/bu-services"):
        pass

    (span,) = exporter.get_finished_spans()
    assert span.name == "pack.resolve"
    assert dict(span.attributes or {}) == {
        "intendant.uo": "exemple-france/bu-services",
        "intendant.product": "socle",
    }
    assert span.status.status_code is StatusCode.UNSET


def test_failure_marks_the_span_without_recording_the_message(
    tracer: OtelTracer, exporter: InMemorySpanExporter
) -> None:
    with pytest.raises(ValueError, match="alice"), tracer.span("directory.import", ""):
        raise ValueError("alice.martin@exemple-industries.test")

    (span,) = exporter.get_finished_spans()
    assert span.status.status_code is StatusCode.ERROR
    assert span.status.description is None
    assert span.attributes is not None
    assert span.attributes["intendant.error.type"] == "ValueError"
    assert span.events == ()


def test_nested_spans_share_the_trace(tracer: OtelTracer, exporter: InMemorySpanExporter) -> None:
    with tracer.span("pack.secrets.resolve", "exemple-france"), tracer.span("pack.resolve", "x"):
        pass

    inner, outer = exporter.get_finished_spans()
    assert inner.parent is not None
    assert inner.parent.span_id == outer.context.span_id


def test_no_endpoint_means_no_export() -> None:
    tracing = configure_tracing({})

    assert isinstance(tracing.provider, trace.NoOpTracerProvider)
    assert tracing.exporting_to is None
    tracing.shutdown()


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        (
            {"OTEL_EXPORTER_OTLP_ENDPOINT": "http://collecteur:4318/"},
            "http://collecteur:4318/v1/traces",
        ),
        (
            {
                "OTEL_EXPORTER_OTLP_ENDPOINT": "http://collecteur:4318",
                "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT": "http://traces:4318/v1/traces",
            },
            "http://traces:4318/v1/traces",
        ),
    ],
)
def test_otlp_endpoint_comes_from_standard_variables(env: dict[str, str], expected: str) -> None:
    tracing = configure_tracing(env)

    assert isinstance(tracing.provider, TracerProvider)
    assert tracing.exporting_to == expected
    tracing.shutdown()


def test_sdk_can_be_disabled() -> None:
    env = {"OTEL_SDK_DISABLED": "true", "OTEL_EXPORTER_OTLP_ENDPOINT": "http://collecteur:4318"}

    assert configure_tracing(env).exporting_to is None


def test_caller_can_set_the_product_and_technical_attributes(
    tracer: OtelTracer, exporter: InMemorySpanExporter
) -> None:
    with tracer.span("llm.complete", "fr", "documents", {"intendant.task": "extraction"}):
        pass

    (span,) = exporter.get_finished_spans()
    assert dict(span.attributes or {}) == {
        "intendant.uo": "fr",
        "intendant.product": "documents",
        "intendant.task": "extraction",
    }

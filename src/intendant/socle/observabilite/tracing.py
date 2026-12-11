"""Traces OpenTelemetry des traitements, avec l'UO et le produit en attributs.

Attributs posés : `intendant.uo`, `intendant.product`, ceux que l'appelant fournit (identifiants
techniques) et, en cas d'échec, `intendant.error.type` (nom de la classe d'erreur).
Les exceptions ne sont pas enregistrées dans la trace : leur message peut citer une donnée
de l'entrée.

Export OTLP (HTTP/protobuf) activé par les variables standard `OTEL_EXPORTER_OTLP_ENDPOINT`
ou `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` ; `OTEL_SDK_DISABLED=true` coupe tout ;
`OTEL_SERVICE_NAME` nomme le service (`intendant` par défaut). Sans point de collecte, les
traces ne quittent pas le processus.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Status, StatusCode

INSTRUMENTATION = "intendant"
# Une commande ne doit pas attendre un collecteur injoignable : 2 s au plus pour exporter à la
# sortie, sauf délai explicite (`OTEL_EXPORTER_OTLP_TIMEOUT`, `..._TRACES_TIMEOUT`).
DEFAULT_EXPORT_TIMEOUT_SECONDS = 2.0
_TIMEOUT_VARIABLES = ("OTEL_EXPORTER_OTLP_TRACES_TIMEOUT", "OTEL_EXPORTER_OTLP_TIMEOUT")


class OtelTracer:
    """Implémente le port `Tracer` des contextes métier pour un produit donné."""

    def __init__(self, provider: trace.TracerProvider, product: str) -> None:
        self._tracer = provider.get_tracer(INSTRUMENTATION)
        self._product = product

    @contextmanager
    def span(
        self,
        name: str,
        org_unit: str,
        product: str | None = None,
        attributes: Mapping[str, str] | None = None,
    ) -> Iterator[None]:
        """`product` remplace le produit par défaut ; `attributes` : identifiants techniques
        choisis par l'appelant (tâche, modèle), jamais une donnée de l'entrée."""
        attributes = {
            **(attributes or {}),
            "intendant.uo": org_unit,
            "intendant.product": product or self._product,
        }
        with self._tracer.start_as_current_span(
            name, attributes=attributes, record_exception=False, set_status_on_exception=False
        ) as span:
            try:
                yield
            except Exception as error:
                span.set_attribute("intendant.error.type", type(error).__name__)
                span.set_status(Status(StatusCode.ERROR))
                raise


@dataclass(frozen=True, slots=True)
class Tracing:
    provider: trace.TracerProvider
    shutdown: Callable[[], None]
    exporting_to: str | None


def configure_tracing(env: Mapping[str, str]) -> Tracing:
    """Fournisseur de traces selon l'environnement ; `shutdown` vide le tampon à la sortie."""
    endpoint = _traces_endpoint(env)
    if env.get("OTEL_SDK_DISABLED", "").strip().lower() == "true" or endpoint is None:
        return Tracing(trace.NoOpTracerProvider(), lambda: None, None)
    resource = Resource.create({"service.name": env.get("OTEL_SERVICE_NAME") or INSTRUMENTATION})
    provider = TracerProvider(resource=resource)
    timeout = (
        None if any(env.get(v) for v in _TIMEOUT_VARIABLES) else DEFAULT_EXPORT_TIMEOUT_SECONDS
    )
    exporter = OTLPSpanExporter(endpoint=endpoint, timeout=timeout)
    provider.add_span_processor(BatchSpanProcessor(exporter, export_timeout_millis=2_000))
    return Tracing(provider, provider.shutdown, endpoint)


def _traces_endpoint(env: Mapping[str, str]) -> str | None:
    if specific := env.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "").strip():
        return specific
    if base := env.get("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip():
        return base.rstrip("/") + "/v1/traces"
    return None

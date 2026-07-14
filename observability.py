"""Observabilidad: trazas (OpenTelemetry) y logs estructurados en JSON.

Las **métricas** Prometheus (Counter/Histogram + /metrics) ya venían en `app.py`
desde la Clase 4. Aquí sumamos los otros dos pilares:

- **Trazas**: instrumentamos Flask con OpenTelemetry y exportamos los spans por
  OTLP. El destino sale de la variable de entorno `OTEL_EXPORTER_OTLP_ENDPOINT`
  (por ejemplo `http://jaeger:4317`). Cambiar ese endpoint es lo único que
  separa Jaeger en tu máquina de Cloud Trace en la nube.
- **Logs**: cada línea de log se emite como JSON e incluye el `trace_id` del span
  actual, de modo que un log queda correlacionado con su traza.
"""
import json
import logging
import os
import sys

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

SERVICE_NAME = os.environ.get("OTEL_SERVICE_NAME", "incidentes")


def setup_tracing(app):
    """Configura OpenTelemetry: instrumenta Flask y exporta los spans por OTLP.

    Con `OTEL_SDK_DISABLED=true` no se configura nada (útil en los tests, que no
    tienen un backend de trazas a la escucha).
    """
    if os.environ.get("OTEL_SDK_DISABLED", "").lower() == "true":
        return

    provider = TracerProvider(resource=Resource.create({"service.name": SERVICE_NAME}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)

    # Un span por cada request HTTP. Las consultas a la base cuelgan de ese span
    # (ver TimedConnection en app.py), formando la cascada que se ve en Jaeger.
    FlaskInstrumentor().instrument_app(app)


class JsonLogFormatter(logging.Formatter):
    """Formatea cada registro como una línea JSON, con el trace_id del span actual.

    Así los logs quedan correlacionados con las trazas: desde un span en Jaeger
    puedes buscar los logs de esa misma request por su `trace_id`.
    """

    def format(self, record):
        payload = {
            "severity": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
        }
        # Campos estructurados que pasa el llamador vía logging(..., extra={"fields": {...}}).
        fields = getattr(record, "fields", None)
        if fields:
            payload.update(fields)

        ctx = trace.get_current_span().get_span_context()
        if ctx.trace_id:  # 0 cuando no hay traza activa
            payload["trace_id"] = format(ctx.trace_id, "032x")
            payload["span_id"] = format(ctx.span_id, "016x")

        return json.dumps(payload, ensure_ascii=False)


def setup_logging():
    """Envía todos los logs a stdout en formato JSON."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLogFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)

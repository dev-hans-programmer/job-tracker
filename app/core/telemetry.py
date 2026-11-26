"""Instance-local telemetry. No process-global tracer or logger mutation."""

import json
import logging
from datetime import UTC, datetime

from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import CollectorRegistry, Histogram

from app.core.config import Settings


class Telemetry:
    def __init__(self, settings: Settings) -> None:
        self.environment = settings.environment
        self.service = "job-tracker"
        self.logger = logging.getLogger("job_tracker.events")
        self.registry = CollectorRegistry()
        self.duration = Histogram(
            "job_tracker_http_request_duration_seconds",
            "HTTP request duration in seconds",
            ("method", "route", "status"),
            registry=self.registry,
        )
        self.provider = TracerProvider(
            resource=Resource.create(
                {
                    "service.name": self.service,
                    "deployment.environment.name": self.environment,
                }
            )
        )
        if settings.otlp_traces_endpoint is not None:
            exporter = OTLPSpanExporter(endpoint=str(settings.otlp_traces_endpoint))
            self.provider.add_span_processor(BatchSpanProcessor(exporter))
        self.tracer = self.provider.get_tracer("job_tracker")

    def log(self, level: int, event: str, **fields: str | int | float) -> None:
        self.logger.log(
            level,
            json.dumps(
                {
                    "timestamp": datetime.now(UTC).isoformat(),
                    "level": logging.getLevelName(level),
                    "service": self.service,
                    "environment": self.environment,
                    "event": event,
                    **fields,
                }
            ),
        )

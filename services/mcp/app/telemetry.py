"""Azure Monitor OpenTelemetry export, only when a connection string is configured."""

from __future__ import annotations

import logging
import os

from app.settings import Settings

logger = logging.getLogger(__name__)


def configure_telemetry(settings: Settings) -> None:
    if not settings.applicationinsights_connection_string:
        logger.info("APPLICATIONINSIGHTS_CONNECTION_STRING not set; telemetry export disabled.")
        return
    os.environ.setdefault("OTEL_SERVICE_NAME", settings.otel_service_name)
    from azure.monitor.opentelemetry import configure_azure_monitor

    configure_azure_monitor(
        connection_string=settings.applicationinsights_connection_string,
        logger_name="app",
    )

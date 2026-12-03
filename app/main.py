"""FastAPI application entrypoint."""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Response

from app import __version__
from app.cache import SnapshotCache
from app.config import Settings, get_settings
from app.logging_config import configure_logging, mask_secret
from app.metrics.exporter import metrics_payload
from app.orchestrator import CollectionOrchestrator


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    cache = SnapshotCache()
    orchestrator = CollectionOrchestrator(settings, cache)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        orchestrator.start()
        yield
        orchestrator.stop()

    app = FastAPI(
        title="Intune Endpoint UX Exporter",
        version=__version__,
        lifespan=lifespan,
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    def ready() -> Response:
        if cache.ready:
            return Response(content='{"status":"ready"}', media_type="application/json")
        return Response(
            content='{"status":"not_ready","reason":"awaiting_first_collection"}',
            status_code=503,
            media_type="application/json",
        )

    @app.get("/status")
    def status() -> dict[str, Any]:
        snapshot = cache.get_snapshot()
        return {
            "version": __version__,
            "ready": cache.ready,
            "last_success_at": cache.last_success_at,
            "devices_in_snapshot": len(snapshot.devices),
            "partial_failure": snapshot.partial_failure,
            "collectors": [
                {
                    "name": c.name,
                    "success": c.success,
                    "records": c.records,
                    "duration_seconds": round(c.duration_seconds, 3),
                    "error": c.error,
                }
                for c in snapshot.collector_status
            ],
            "configuration": {
                "collection_interval_seconds": settings.intune_collection_interval,
                "graph_use_beta": settings.graph_use_beta,
                "tenant_id": settings.tenant_id,
                "client_id": settings.client_id,
                "client_secret": mask_secret(settings.client_secret),
                "collect_startup": settings.collect_startup,
                "collect_application_reliability": settings.collect_application_reliability,
                "collect_resource_performance": settings.collect_resource_performance,
                "collect_battery": settings.collect_battery,
                "collect_wfa": settings.collect_wfa,
                "collect_application_aggregates": settings.collect_application_aggregates,
            },
        }

    @app.get("/metrics")
    def metrics() -> Response:
        orchestrator.refresh_metrics()
        return Response(content=metrics_payload(), media_type="text/plain; version=0.0.4")

    return app


app = create_app()
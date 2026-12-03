"""Periodic Graph collection orchestration."""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass

from app.auth import create_auth_provider
from app.cache import CollectionSnapshot, SnapshotCache
from app.collectors import application_reliability as app_coll
from app.collectors import battery, devices, resource_performance, startup, work_from_anywhere
from app.collectors.base import run_collector
from app.config import Settings
from app.graph_client import GraphClient, GraphClientStats
from app.metrics.exporter import export_snapshot
from app.logging_config import log_event

logger = logging.getLogger(__name__)


@dataclass
class OrchestratorState:
    last_cycle_success: bool = False
    last_cycle_duration: float = 0.0
    last_graph_requests: int = 0
    last_graph_errors: int = 0
    last_graph_throttles: int = 0
    last_graph_request_duration: float = 0.0
    last_increment_errors: int = 0


class CollectionOrchestrator:
    def __init__(self, settings: Settings, cache: SnapshotCache) -> None:
        self.settings = settings
        self.cache = cache
        self.state = OrchestratorState()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        auth = create_auth_provider(settings)
        self.graph = GraphClient(
            auth=auth,
            timeout=settings.graph_request_timeout,
            max_retries=settings.graph_max_retries,
        )

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._loop, name="graph-collector", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    def run_once(self) -> None:
        self._collect_cycle()

    def refresh_metrics(self) -> None:
        snapshot = self.cache.get_snapshot()
        export_snapshot(
            snapshot,
            exporter_up=1.0 if self.state.last_cycle_success else 0.0,
            collection_duration=self.state.last_cycle_duration,
            graph_requests=self.state.last_graph_requests,
            graph_errors=self.state.last_graph_errors,
            graph_throttles=self.state.last_graph_throttles,
            graph_request_duration=self.state.last_graph_request_duration,
            last_success_at=self.cache.last_success_at,
            increment_errors=0,
        )

    def _loop(self) -> None:
        # Initial collection immediately on startup
        self._collect_cycle()
        while not self._stop.wait(self.settings.intune_collection_interval):
            self._collect_cycle()

    def _collect_cycle(self) -> None:
        start = time.perf_counter()
        devices_map: dict = {}
        name_to_id: dict[str, str] = {}
        statuses = []
        applications = []
        errors = 0

        self.graph.stats = GraphClientStats()

        statuses.append(
            run_collector(
                "managed_devices",
                lambda: devices.collect_managed_devices(
                    self.graph, self.settings, devices_map, name_to_id
                ),
            )
        )
        statuses.append(
            run_collector(
                "device_scores",
                lambda: devices.collect_device_scores(
                    self.graph, self.settings, devices_map, name_to_id
                ),
            )
        )

        if self.settings.collect_startup:
            statuses.append(
                run_collector(
                    "startup",
                    lambda: startup.collect_startup_performance(
                        self.graph, self.settings, devices_map, name_to_id
                    ),
                )
            )

        if self.settings.collect_application_reliability:
            statuses.append(
                run_collector(
                    "app_reliability",
                    lambda: app_coll.collect_app_reliability_devices(
                        self.graph, self.settings, devices_map
                    ),
                )
            )

        if self.settings.collect_resource_performance:
            statuses.append(
                run_collector(
                    "resource_performance",
                    lambda: resource_performance.collect_resource_performance(
                        self.graph, self.settings, devices_map
                    ),
                )
            )

        if self.settings.collect_battery:
            statuses.append(
                run_collector(
                    "battery",
                    lambda: battery.collect_battery_health(
                        self.graph, self.settings, devices_map
                    ),
                )
            )

        if self.settings.collect_wfa:
            statuses.append(
                run_collector(
                    "work_from_anywhere",
                    lambda: work_from_anywhere.collect_work_from_anywhere(
                        self.graph, self.settings, devices_map
                    ),
                )
            )

        if self.settings.collect_application_aggregates:
            def _app_agg() -> int:
                nonlocal applications
                applications = app_coll.collect_app_aggregates(self.graph, self.settings)
                return len(applications)

            statuses.append(run_collector("app_aggregates", _app_agg))

        for st in statuses:
            if not st.success:
                errors += 1
                log_event(
                    logger,
                    "Collector failed",
                    collector=st.name,
                    error=st.error,
                )

        # Core inventory + scores must succeed for a "successful" cycle
        core_ok = all(s.success for s in statuses[:2])
        partial = any(not s.success for s in statuses)

        snapshot = CollectionSnapshot(
            collected_at=time.time(),
            devices=devices_map,
            applications=applications,
            collector_status=statuses,
            collection_errors_total=errors,
            partial_failure=partial,
        )

        if core_ok:
            self.cache.update(snapshot, success=True)
        else:
            log_event(logger, "Core collection failed; retaining previous snapshot")
            snapshot = self.cache.get_snapshot()

        duration = time.perf_counter() - start
        self.state = OrchestratorState(
            last_cycle_success=core_ok,
            last_cycle_duration=duration,
            last_graph_requests=self.graph.stats.requests_total,
            last_graph_errors=self.graph.stats.errors_total,
            last_graph_throttles=self.graph.stats.throttles_total,
            last_graph_request_duration=self.graph.stats.request_duration_seconds,
            last_increment_errors=errors,
        )

        export_snapshot(
            snapshot,
            exporter_up=1.0 if core_ok else 0.0,
            collection_duration=duration,
            graph_requests=self.state.last_graph_requests,
            graph_errors=self.state.last_graph_errors,
            graph_throttles=self.state.last_graph_throttles,
            graph_request_duration=self.state.last_graph_request_duration,
            last_success_at=self.cache.last_success_at,
            increment_errors=errors,
        )

        log_event(
            logger,
            "Collection cycle complete",
            success=core_ok,
            partial_failure=partial,
            devices=len(devices_map),
            duration_seconds=round(duration, 2),
            collector_errors=errors,
        )
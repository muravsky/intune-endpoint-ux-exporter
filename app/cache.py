"""Thread-safe snapshot cache for the latest successful Graph collection."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class CollectorStatus:
    name: str
    success: bool
    duration_seconds: float
    records: int = 0
    error: str | None = None


@dataclass
class DeviceSnapshot:
    device_id: str
    device_name: str = ""
    manufacturer: str = ""
    model: str = ""
    # Management / info labels
    serial_number: str = ""
    os_version: str = ""
    managed_by: str = ""
    ownership: str = ""
    entra_join_type: str = ""
    autopilot_registered: str = ""
    autopilot_profile: str = ""
    # UX scores
    ux_score: float | None = None
    ux_health_status: str = ""
    startup_score: float | None = None
    app_reliability_score: float | None = None
    resource_score: float | None = None
    battery_health_score: float | None = None
    wfa_score: float | None = None
    wfa_windows_score: float | None = None
    wfa_cloud_identity_score: float | None = None
    wfa_cloud_management_score: float | None = None
    wfa_cloud_provisioning_score: float | None = None
    # Startup times (seconds)
    startup_boot_seconds: float | None = None
    startup_signin_seconds: float | None = None
    # App reliability (29-day window per Intune EA documentation for app health aggregates)
    app_crashes: int | None = None
    app_hangs: int | None = None
    # Resource
    cpu_spike_score: float | None = None
    ram_spike_score: float | None = None
    cpu_spike_ratio: float | None = None
    ram_spike_ratio: float | None = None
    # Battery
    battery_capacity_ratio: float | None = None
    battery_estimated_runtime_seconds: float | None = None
    battery_cycle_count: int | None = None


@dataclass
class ApplicationAggregate:
    application: str
    publisher: str = ""
    reliability_score: float | None = None
    active_devices: int | None = None
    affected_devices: int | None = None
    crashes: int | None = None
    hangs: int | None = None
    mean_time_between_failures_seconds: float | None = None


@dataclass
class CollectionSnapshot:
    collected_at: float = 0.0
    devices: dict[str, DeviceSnapshot] = field(default_factory=dict)
    applications: list[ApplicationAggregate] = field(default_factory=list)
    collector_status: list[CollectorStatus] = field(default_factory=list)
    collection_errors_total: int = 0
    partial_failure: bool = False


class SnapshotCache:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._snapshot = CollectionSnapshot()
        self._last_success_at: float | None = None
        self._ready = False

    @property
    def ready(self) -> bool:
        with self._lock:
            return self._ready

    @property
    def last_success_at(self) -> float | None:
        with self._lock:
            return self._last_success_at

    def get_snapshot(self) -> CollectionSnapshot:
        with self._lock:
            import copy

            return copy.deepcopy(self._snapshot)

    def update(self, snapshot: CollectionSnapshot, *, success: bool) -> None:
        with self._lock:
            self._snapshot = snapshot
            if success:
                self._last_success_at = snapshot.collected_at or time.time()
                self._ready = True

    def merge_device_fields(self, device_id: str, **fields: Any) -> None:
        with self._lock:
            snap = self._snapshot.devices.setdefault(
                device_id, DeviceSnapshot(device_id=device_id)
            )
            for key, value in fields.items():
                if hasattr(snap, key) and value is not None:
                    setattr(snap, key, value)
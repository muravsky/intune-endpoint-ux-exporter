"""Prometheus metric registration and snapshot export."""

from __future__ import annotations

from prometheus_client import CollectorRegistry, Gauge, generate_latest

from app.cache import ApplicationAggregate, CollectionSnapshot, DeviceSnapshot

REGISTRY = CollectorRegistry()


def _gauge(name: str, documentation: str, labelnames: tuple[str, ...] = ()) -> Gauge:
    return Gauge(name, documentation, labelnames=labelnames, registry=REGISTRY)


DEVICE_LABELS = ("device", "device_id", "model", "manufacturer")
INFO_LABELS = (
    "device",
    "device_id",
    "serial_number",
    "manufacturer",
    "model",
    "os_version",
    "managed_by",
    "ownership",
    "entra_join_type",
)

GAUGES = {
    "intune_ux_score": _gauge(
        "intune_ux_score", "Overall Endpoint Analytics UX score (0-100)", DEVICE_LABELS
    ),
    "intune_ux_health_status": _gauge(
        "intune_ux_health_status",
        "UX health status (0=unknown, 1=meeting goals, 2=needs attention)",
        DEVICE_LABELS,
    ),
    "intune_ux_startup_score": _gauge(
        "intune_ux_startup_score", "Startup performance score", DEVICE_LABELS
    ),
    "intune_ux_startup_boot_seconds": _gauge(
        "intune_ux_startup_boot_seconds", "Last boot duration in seconds", DEVICE_LABELS
    ),
    "intune_ux_startup_signin_seconds": _gauge(
        "intune_ux_startup_signin_seconds", "Last sign-in duration in seconds", DEVICE_LABELS
    ),
    "intune_ux_app_reliability_score": _gauge(
        "intune_ux_app_reliability_score", "Application reliability score", DEVICE_LABELS
    ),
    "intune_ux_app_crashes": _gauge(
        "intune_ux_app_crashes",
        "Aggregated application crash count for reporting window",
        DEVICE_LABELS,
    ),
    "intune_ux_app_hangs": _gauge(
        "intune_ux_app_hangs",
        "Aggregated application hang count for reporting window",
        DEVICE_LABELS,
    ),
    "intune_ux_resource_score": _gauge(
        "intune_ux_resource_score", "Resource performance score", DEVICE_LABELS
    ),
    "intune_ux_cpu_spike_score": _gauge(
        "intune_ux_cpu_spike_score", "CPU spike time score", DEVICE_LABELS
    ),
    "intune_ux_ram_spike_score": _gauge(
        "intune_ux_ram_spike_score", "RAM spike time score", DEVICE_LABELS
    ),
    "intune_ux_cpu_spike_ratio": _gauge(
        "intune_ux_cpu_spike_ratio", "CPU spike time ratio (0-1)", DEVICE_LABELS
    ),
    "intune_ux_ram_spike_ratio": _gauge(
        "intune_ux_ram_spike_ratio", "RAM spike time ratio (0-1)", DEVICE_LABELS
    ),
    "intune_ux_battery_health_score": _gauge(
        "intune_ux_battery_health_score", "Battery health score", DEVICE_LABELS
    ),
    "intune_ux_battery_capacity_ratio": _gauge(
        "intune_ux_battery_capacity_ratio", "Battery max capacity ratio (0-1)", DEVICE_LABELS
    ),
    "intune_ux_battery_estimated_runtime_seconds": _gauge(
        "intune_ux_battery_estimated_runtime_seconds",
        "Estimated battery runtime when fully charged",
        DEVICE_LABELS,
    ),
    "intune_ux_battery_cycle_count": _gauge(
        "intune_ux_battery_cycle_count", "Full battery drain cycle count", DEVICE_LABELS
    ),
    "intune_wfa_score": _gauge("intune_wfa_score", "Work From Anywhere score", DEVICE_LABELS),
    "intune_wfa_windows_score": _gauge(
        "intune_wfa_windows_score", "WFA Windows score", DEVICE_LABELS
    ),
    "intune_wfa_cloud_identity_score": _gauge(
        "intune_wfa_cloud_identity_score", "WFA cloud identity score", DEVICE_LABELS
    ),
    "intune_wfa_cloud_management_score": _gauge(
        "intune_wfa_cloud_management_score", "WFA cloud management score", DEVICE_LABELS
    ),
    "intune_wfa_cloud_provisioning_score": _gauge(
        "intune_wfa_cloud_provisioning_score", "WFA cloud provisioning score", DEVICE_LABELS
    ),
}

INTUNE_DEVICE_INFO = _gauge(
    "intune_device_info",
    "Intune device metadata (value always 1)",
    INFO_LABELS,
)

APP_LABELS = ("application", "publisher")
APP_GAUGES = {
    "intune_app_reliability_score": _gauge(
        "intune_app_reliability_score", "Application reliability score", APP_LABELS
    ),
    "intune_app_active_devices": _gauge(
        "intune_app_active_devices", "Active devices for application", APP_LABELS
    ),
    "intune_app_affected_devices": _gauge(
        "intune_app_affected_devices", "Affected devices for application", APP_LABELS
    ),
    "intune_app_crashes": _gauge("intune_app_crashes", "Application crash count", APP_LABELS),
    "intune_app_hangs": _gauge("intune_app_hangs", "Application hang count", APP_LABELS),
    "intune_app_mean_time_between_failures_seconds": _gauge(
        "intune_app_mean_time_between_failures_seconds",
        "Mean time between failures in seconds",
        APP_LABELS,
    ),
}

EXPORTER_UP = _gauge(
    "intune_exporter_up",
    "Whether the exporter considers the last collection cycle successful (1/0)",
)
EXPORTER_LAST_SUCCESS = _gauge(
    "intune_exporter_last_success_timestamp_seconds",
    "Unix timestamp of last successful collection",
)
EXPORTER_COLLECTION_DURATION = _gauge(
    "intune_exporter_collection_duration_seconds",
    "Duration of last full collection cycle",
)
EXPORTER_DEVICES_COLLECTED = _gauge(
    "intune_exporter_devices_collected",
    "Number of devices in the latest snapshot",
)
EXPORTER_COLLECTION_ERRORS = _gauge(
    "intune_exporter_collection_errors_total",
    "Cumulative collector errors since process start",
)
EXPORTER_GRAPH_REQUESTS = _gauge(
    "intune_exporter_graph_requests_total",
    "Graph HTTP requests in the last collection window",
)
EXPORTER_GRAPH_ERRORS = _gauge(
    "intune_exporter_graph_errors_total",
    "Graph HTTP errors in the last collection window",
)
EXPORTER_GRAPH_THROTTLES = _gauge(
    "intune_exporter_graph_throttles_total",
    "Graph HTTP 429 responses in the last collection window",
)
EXPORTER_GRAPH_REQUEST_DURATION = _gauge(
    "intune_exporter_graph_request_duration_seconds",
    "Sum of Graph HTTP request durations in the last collection window",
)


_COLLECTION_ERRORS_ACCUMULATOR = 0


def device_label_tuple(snap: DeviceSnapshot) -> tuple[str, str, str, str]:
    device = snap.device_name or snap.device_id
    return (device, snap.device_id, snap.model or "unknown", snap.manufacturer or "unknown")


def _clear_labeled(gauge: Gauge) -> None:
    for metric in list(gauge._metrics.values()):  # noqa: SLF001 — prometheus_client pattern
        gauge.remove(*metric._labelvalues)  # noqa: SLF001


def export_snapshot(
    snapshot: CollectionSnapshot,
    *,
    exporter_up: float,
    collection_duration: float,
    graph_requests: int,
    graph_errors: int,
    graph_throttles: int,
    graph_request_duration: float,
    last_success_at: float | None,
    increment_errors: int = 0,
) -> None:
    global _COLLECTION_ERRORS_ACCUMULATOR
    _COLLECTION_ERRORS_ACCUMULATOR += increment_errors

    for gauge in GAUGES.values():
        _clear_labeled(gauge)
    _clear_labeled(INTUNE_DEVICE_INFO)
    for gauge in APP_GAUGES.values():
        _clear_labeled(gauge)

    for snap in snapshot.devices.values():
        labels = device_label_tuple(snap)
        _set_if_present(GAUGES["intune_ux_score"], labels, snap.ux_score)
        _set_health_status(GAUGES["intune_ux_health_status"], labels, snap.ux_health_status)
        _set_if_present(GAUGES["intune_ux_startup_score"], labels, snap.startup_score)
        _set_if_present(
            GAUGES["intune_ux_startup_boot_seconds"], labels, snap.startup_boot_seconds
        )
        _set_if_present(
            GAUGES["intune_ux_startup_signin_seconds"], labels, snap.startup_signin_seconds
        )
        _set_if_present(
            GAUGES["intune_ux_app_reliability_score"], labels, snap.app_reliability_score
        )
        _set_if_present(GAUGES["intune_ux_app_crashes"], labels, snap.app_crashes)
        _set_if_present(GAUGES["intune_ux_app_hangs"], labels, snap.app_hangs)
        _set_if_present(GAUGES["intune_ux_resource_score"], labels, snap.resource_score)
        _set_if_present(GAUGES["intune_ux_cpu_spike_score"], labels, snap.cpu_spike_score)
        _set_if_present(GAUGES["intune_ux_ram_spike_score"], labels, snap.ram_spike_score)
        _set_if_present(GAUGES["intune_ux_cpu_spike_ratio"], labels, snap.cpu_spike_ratio)
        _set_if_present(GAUGES["intune_ux_ram_spike_ratio"], labels, snap.ram_spike_ratio)
        _set_if_present(
            GAUGES["intune_ux_battery_health_score"], labels, snap.battery_health_score
        )
        _set_if_present(
            GAUGES["intune_ux_battery_capacity_ratio"], labels, snap.battery_capacity_ratio
        )
        _set_if_present(
            GAUGES["intune_ux_battery_estimated_runtime_seconds"],
            labels,
            snap.battery_estimated_runtime_seconds,
        )
        _set_if_present(
            GAUGES["intune_ux_battery_cycle_count"], labels, snap.battery_cycle_count
        )
        _set_if_present(GAUGES["intune_wfa_score"], labels, snap.wfa_score)
        _set_if_present(GAUGES["intune_wfa_windows_score"], labels, snap.wfa_windows_score)
        _set_if_present(
            GAUGES["intune_wfa_cloud_identity_score"], labels, snap.wfa_cloud_identity_score
        )
        _set_if_present(
            GAUGES["intune_wfa_cloud_management_score"], labels, snap.wfa_cloud_management_score
        )
        _set_if_present(
            GAUGES["intune_wfa_cloud_provisioning_score"],
            labels,
            snap.wfa_cloud_provisioning_score,
        )

        if snap.device_id:
            INTUNE_DEVICE_INFO.labels(
                device=snap.device_name or snap.device_id,
                device_id=snap.device_id,
                serial_number=snap.serial_number or "",
                manufacturer=snap.manufacturer or "unknown",
                model=snap.model or "unknown",
                os_version=snap.os_version or "",
                managed_by=snap.managed_by or "",
                ownership=snap.ownership or "",
                entra_join_type=snap.entra_join_type or "",
            ).set(1)

    for app in snapshot.applications:
        app_labels = (app.application, app.publisher or "unknown")
        _set_if_present(APP_GAUGES["intune_app_reliability_score"], app_labels, app.reliability_score)
        _set_if_present(APP_GAUGES["intune_app_active_devices"], app_labels, app.active_devices)
        _set_if_present(APP_GAUGES["intune_app_affected_devices"], app_labels, app.affected_devices)
        _set_if_present(APP_GAUGES["intune_app_crashes"], app_labels, app.crashes)
        _set_if_present(APP_GAUGES["intune_app_hangs"], app_labels, app.hangs)
        _set_if_present(
            APP_GAUGES["intune_app_mean_time_between_failures_seconds"],
            app_labels,
            app.mean_time_between_failures_seconds,
        )

    EXPORTER_UP.set(exporter_up)
    if last_success_at is not None:
        EXPORTER_LAST_SUCCESS.set(last_success_at)
    EXPORTER_COLLECTION_DURATION.set(collection_duration)
    EXPORTER_DEVICES_COLLECTED.set(len(snapshot.devices))
    EXPORTER_COLLECTION_ERRORS.set(_COLLECTION_ERRORS_ACCUMULATOR)
    EXPORTER_GRAPH_REQUESTS.set(graph_requests)
    EXPORTER_GRAPH_ERRORS.set(graph_errors)
    EXPORTER_GRAPH_THROTTLES.set(graph_throttles)
    EXPORTER_GRAPH_REQUEST_DURATION.set(graph_request_duration)


def _set_if_present(gauge: Gauge, labels: tuple[str, ...], value: float | int | None) -> None:
    if value is None:
        return
    gauge.labels(*labels).set(float(value))


def _set_health_status(gauge: Gauge, labels: tuple[str, ...], status: str) -> None:
    if not status:
        return
    try:
        gauge.labels(*labels).set(float(int(status)))
    except ValueError:
        return


def metrics_payload() -> bytes:
    return generate_latest(REGISTRY)
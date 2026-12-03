"""Battery health (beta API)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.cache import DeviceSnapshot
from app.collectors.base import int_value, minutes_to_seconds, percent_to_ratio, score_value

if TYPE_CHECKING:
    from app.config import Settings
    from app.graph_client import GraphClient


def collect_battery_health(
    graph: GraphClient,
    settings: Settings,
    devices: dict[str, DeviceSnapshot],
) -> int:
    if not settings.graph_use_beta:
        raise RuntimeError("Battery health requires GRAPH_USE_BETA=true")
    rows = graph.get_all(
        "deviceManagement/userExperienceAnalyticsBatteryHealthDevicePerformance",
        base_url=settings.graph_beta_base,
    )
    count = 0
    for row in rows:
        device_id = row.get("deviceId")
        if not device_id:
            continue
        snap = devices.setdefault(
            device_id,
            DeviceSnapshot(
                device_id=device_id,
                device_name=row.get("deviceName") or "",
            ),
        )
        snap.device_name = row.get("deviceName") or snap.device_name
        snap.manufacturer = (
            row.get("deviceManufacturerName") or row.get("manufacturer") or snap.manufacturer
        )
        snap.model = row.get("deviceModelName") or row.get("model") or snap.model

        score = score_value(row.get("deviceBatteryHealthScore"))
        if score is not None:
            snap.battery_health_score = score
        elif snap.battery_health_score is None:
            pass

        capacity = percent_to_ratio(row.get("maxCapacityPercentage"))
        if capacity is not None:
            snap.battery_capacity_ratio = capacity

        runtime = minutes_to_seconds(row.get("estimatedRuntimeInMinutes"))
        if runtime is not None:
            snap.battery_estimated_runtime_seconds = runtime

        cycles = int_value(row.get("fullBatteryDrainCount"))
        if cycles is not None:
            snap.battery_cycle_count = cycles
        else:
            details = row.get("deviceBatteriesDetails") or []
            cycle_candidates = [
                int_value(d.get("fullBatteryDrainCount"))
                for d in details
                if isinstance(d, dict)
            ]
            cycle_candidates = [c for c in cycle_candidates if c is not None]
            if cycle_candidates:
                snap.battery_cycle_count = max(cycle_candidates)
        count += 1
    return count
"""Resource performance (beta API)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.cache import DeviceSnapshot
from app.collectors.base import percent_to_ratio, score_value

if TYPE_CHECKING:
    from app.config import Settings
    from app.graph_client import GraphClient


def collect_resource_performance(
    graph: GraphClient,
    settings: Settings,
    devices: dict[str, DeviceSnapshot],
) -> int:
    if not settings.graph_use_beta:
        raise RuntimeError("Resource performance requires GRAPH_USE_BETA=true")
    rows = graph.get_all(
        "deviceManagement/userExperienceAnalyticsResourcePerformance",
        base_url=settings.graph_beta_base,
    )
    count = 0
    for row in rows:
        device_id = row.get("deviceId")
        if not device_id:
            continue
        # Skip model-aggregate rows without per-device identity
        if row.get("deviceCount") and not row.get("deviceName"):
            continue
        snap = devices.setdefault(
            device_id,
            DeviceSnapshot(
                device_id=device_id,
                device_name=row.get("deviceName") or "",
            ),
        )
        snap.device_name = row.get("deviceName") or snap.device_name
        snap.manufacturer = row.get("manufacturer") or snap.manufacturer
        snap.model = row.get("model") or snap.model

        resource_score = score_value(row.get("deviceResourcePerformanceScore"))
        if resource_score is not None:
            snap.resource_score = resource_score
        cpu_score = score_value(row.get("cpuSpikeTimeScore"))
        ram_score = score_value(row.get("ramSpikeTimeScore"))
        if cpu_score is not None:
            snap.cpu_spike_score = cpu_score
        if ram_score is not None:
            snap.ram_spike_score = ram_score
        cpu_ratio = percent_to_ratio(row.get("cpuSpikeTimePercentage"))
        ram_ratio = percent_to_ratio(row.get("ramSpikeTimePercentage"))
        if cpu_ratio is not None:
            snap.cpu_spike_ratio = cpu_ratio
        if ram_ratio is not None:
            snap.ram_spike_ratio = ram_ratio
        count += 1
    return count
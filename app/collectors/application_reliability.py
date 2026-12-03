"""Application reliability (device-level aggregates)."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from app.cache import ApplicationAggregate, DeviceSnapshot
from app.collectors.base import int_value, minutes_to_seconds, score_value

if TYPE_CHECKING:
    from app.config import Settings
    from app.graph_client import GraphClient

logger = logging.getLogger(__name__)

# Intune aggregates app health over a rolling window (documented as ~29 days for related EA reports).
APP_RELIABILITY_WINDOW_DAYS = 29


def collect_app_reliability_devices(
    graph: GraphClient,
    settings: Settings,
    devices: dict[str, DeviceSnapshot],
) -> int:
    rows = graph.get_all(
        "deviceManagement/userExperienceAnalyticsAppHealthDevicePerformance",
        base_url=settings.graph_v1_base,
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
                device_name=row.get("deviceDisplayName") or "",
            ),
        )
        snap.device_name = row.get("deviceDisplayName") or snap.device_name
        snap.manufacturer = row.get("deviceManufacturer") or snap.manufacturer
        snap.model = row.get("deviceModel") or snap.model
        score = score_value(row.get("deviceAppHealthScore"))
        if score is not None:
            snap.app_reliability_score = score
        crashes = int_value(row.get("appCrashCount"))
        hangs = int_value(row.get("appHangCount"))
        if crashes is not None:
            snap.app_crashes = crashes
        if hangs is not None:
            snap.app_hangs = hangs
        count += 1
    return count


def collect_app_aggregates(
    graph: GraphClient,
    settings: Settings,
) -> list[ApplicationAggregate]:
    rows = graph.get_all(
        "deviceManagement/userExperienceAnalyticsAppHealthApplicationPerformance",
        base_url=settings.graph_v1_base,
    )
    apps: list[ApplicationAggregate] = []
    for row in rows:
        app_name = row.get("appDisplayName") or row.get("appName") or "unknown"
        mttf = minutes_to_seconds(row.get("meanTimeToFailureInMinutes"))
        apps.append(
            ApplicationAggregate(
                application=app_name,
                publisher=row.get("appPublisher") or "",
                reliability_score=score_value(row.get("appHealthScore")),
                active_devices=int_value(row.get("activeDeviceCount")),
                crashes=int_value(row.get("appCrashCount")),
                hangs=int_value(row.get("appHangCount")),
                mean_time_between_failures_seconds=mttf,
            )
        )
    return apps
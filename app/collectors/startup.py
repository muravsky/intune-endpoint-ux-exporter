"""Startup performance from userExperienceAnalyticsDevicePerformance."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.cache import DeviceSnapshot
from app.collectors.base import (
    ms_to_seconds,
    normalize_device_name,
    score_value,
)

if TYPE_CHECKING:
    from app.config import Settings
    from app.graph_client import GraphClient


def collect_startup_performance(
    graph: GraphClient,
    settings: Settings,
    devices: dict[str, DeviceSnapshot],
    name_to_id: dict[str, str],
) -> int:
    rows = graph.get_all(
        "deviceManagement/userExperienceAnalyticsDevicePerformance",
        base_url=settings.graph_v1_base,
    )
    count = 0
    for row in rows:
        device_name = row.get("deviceName") or ""
        device_id = name_to_id.get(normalize_device_name(device_name), "")
        if not device_id:
            device_id = normalize_device_name(device_name) or (row.get("id") or "")
        snap = devices.setdefault(
            device_id,
            DeviceSnapshot(device_id=device_id, device_name=device_name),
        )
        snap.device_name = device_name or snap.device_name
        snap.manufacturer = row.get("manufacturer") or snap.manufacturer
        snap.model = row.get("model") or snap.model
        snap.os_version = row.get("operatingSystemVersion") or snap.os_version

        startup = score_value(row.get("startupPerformanceScore"))
        if startup is not None:
            snap.startup_score = startup

        core_boot = row.get("coreBootTimeInMs")
        group_boot = row.get("groupPolicyBootTimeInMs") or 0
        if core_boot is not None:
            total_boot_ms = float(core_boot) + float(group_boot)
            snap.startup_boot_seconds = ms_to_seconds(total_boot_ms)

        core_login = row.get("coreLoginTimeInMs")
        gp_login = row.get("groupPolicyLoginTimeInMs") or 0
        responsive = row.get("responsiveDesktopTimeInMs") or 0
        if core_login is not None:
            total_login_ms = float(core_login) + float(gp_login) + float(responsive)
            snap.startup_signin_seconds = ms_to_seconds(total_login_ms)
        count += 1
    return count
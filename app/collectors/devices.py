"""Managed device inventory and Endpoint Analytics device scores."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from app.cache import DeviceSnapshot
from app.collectors.base import (
    health_status_to_numeric,
    normalize_device_name,
    score_value,
)

if TYPE_CHECKING:
    from app.config import Settings
    from app.graph_client import GraphClient

logger = logging.getLogger(__name__)

# Conservative v1.0 $select (some autopilot/join fields differ by Graph version).
MANAGED_DEVICE_SELECT = (
    "id,deviceName,serialNumber,manufacturer,model,"
    "osVersion,operatingSystem,managementAgent,managedDeviceOwnerType,"
    "azureADRegistered,azureADDeviceId,deviceEnrollmentType"
)


def collect_managed_devices(
    graph: GraphClient,
    settings: Settings,
    devices: dict[str, DeviceSnapshot],
    name_to_id: dict[str, str],
) -> int:
    rows = graph.get_all(
        "deviceManagement/managedDevices",
        base_url=settings.graph_v1_base,
        params={"$select": MANAGED_DEVICE_SELECT},
    )
    count = 0
    for row in rows:
        device_id = row.get("id")
        if not device_id:
            continue
        device_name = row.get("deviceName") or ""
        name_to_id[normalize_device_name(device_name)] = device_id

        join_type = _join_type_label(row)
        snap = devices.setdefault(
            device_id,
            DeviceSnapshot(device_id=device_id, device_name=device_name),
        )
        snap.device_name = device_name or snap.device_name
        snap.serial_number = row.get("serialNumber") or ""
        snap.manufacturer = row.get("manufacturer") or snap.manufacturer
        snap.model = row.get("model") or snap.model
        snap.os_version = row.get("osVersion") or row.get("operatingSystem") or ""
        snap.managed_by = str(row.get("managementAgent") or "")
        snap.ownership = str(row.get("managedDeviceOwnerType") or "")
        snap.entra_join_type = join_type
        snap.autopilot_registered = _bool_label(
            row.get("autopilotEnrolled") if "autopilotEnrolled" in row else row.get("autopilotRegistered")
        )
        snap.autopilot_profile = row.get("enrollmentProfileName") or ""
        count += 1
    return count


def collect_device_scores(
    graph: GraphClient,
    settings: Settings,
    devices: dict[str, DeviceSnapshot],
    name_to_id: dict[str, str],
) -> int:
    rows = graph.get_all(
        "deviceManagement/userExperienceAnalyticsDeviceScores",
        base_url=settings.graph_v1_base,
    )
    count = 0
    for row in rows:
        device_name = row.get("deviceName") or ""
        device_id = name_to_id.get(normalize_device_name(device_name))
        if not device_id:
            # Retain devices seen in EA without a managed-device row.
            device_id = row.get("id") or normalize_device_name(device_name)
        snap = devices.setdefault(
            device_id,
            DeviceSnapshot(device_id=device_id, device_name=device_name),
        )
        snap.device_name = device_name or snap.device_name
        snap.manufacturer = row.get("manufacturer") or snap.manufacturer
        snap.model = row.get("model") or snap.model
        snap.ux_score = score_value(row.get("endpointAnalyticsScore"))
        snap.startup_score = score_value(row.get("startupPerformanceScore"))
        snap.app_reliability_score = score_value(row.get("appReliabilityScore"))
        snap.battery_health_score = score_value(row.get("batteryHealthScore"))
        snap.wfa_score = score_value(row.get("workFromAnywhereScore"))
        status_num = health_status_to_numeric(row.get("healthStatus"))
        if status_num is not None:
            snap.ux_health_status = str(int(status_num))
        count += 1
    return count


def _join_type_label(row: dict) -> str:
    if row.get("joinType"):
        return str(row["joinType"])
    enrollment = row.get("deviceEnrollmentType")
    if enrollment:
        return str(enrollment)
    if row.get("azureADRegistered") is True:
        return "azureADRegistered"
    if row.get("azureADRegistered") is False:
        return "notAzureADRegistered"
    return "unknown"


def _bool_label(value: object) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    return ""
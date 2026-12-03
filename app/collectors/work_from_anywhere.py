"""Work From Anywhere metric devices (beta)."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from app.cache import DeviceSnapshot
from app.collectors.base import score_value

if TYPE_CHECKING:
    from app.config import Settings
    from app.graph_client import GraphClient

logger = logging.getLogger(__name__)

WFA_PATH = (
    "deviceManagement/userExperienceAnalyticsWorkFromAnywhereMetrics"
    "/allDevices/metricDevices"
)


def collect_work_from_anywhere(
    graph: GraphClient,
    settings: Settings,
    devices: dict[str, DeviceSnapshot],
) -> int:
    if not settings.graph_use_beta:
        raise RuntimeError("Work From Anywhere metrics require GRAPH_USE_BETA=true")
    try:
        rows = graph.get_all(WFA_PATH, base_url=settings.graph_beta_base)
    except Exception:
        # Segment shape varies; try flat list from metrics root when nested path fails.
        rows = graph.get_all(
            "deviceManagement/userExperienceAnalyticsWorkFromAnywhereMetrics",
            base_url=settings.graph_beta_base,
        )
    count = 0
    for row in rows:
        device_id = row.get("deviceId") or row.get("managedDeviceId")
        if not device_id:
            continue
        snap = devices.setdefault(
            device_id,
            DeviceSnapshot(
                device_id=device_id,
                device_name=row.get("deviceName") or row.get("deviceDisplayName") or "",
            ),
        )
        overall = score_value(
            row.get("workFromAnywhereScore")
            or row.get("remoteDesktopScore")
            or row.get("wfaScore")
        )
        if overall is not None:
            snap.wfa_score = overall
        windows = score_value(row.get("windowsScore") or row.get("windowsDeviceScore"))
        identity = score_value(row.get("cloudIdentityScore"))
        management = score_value(row.get("cloudManagementScore"))
        provisioning = score_value(row.get("cloudProvisioningScore"))
        if windows is not None:
            snap.wfa_windows_score = windows
        if identity is not None:
            snap.wfa_cloud_identity_score = identity
        if management is not None:
            snap.wfa_cloud_management_score = management
        if provisioning is not None:
            snap.wfa_cloud_provisioning_score = provisioning
        count += 1
    return count
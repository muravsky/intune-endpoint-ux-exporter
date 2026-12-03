"""Shared collector utilities."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from app.cache import CollectorStatus

if TYPE_CHECKING:
    from app.collectors.base import BaseCollector  # noqa: F401


def health_status_to_numeric(status: str | None) -> float | None:
    """Map userExperienceAnalyticsHealthState to intune_ux_health_status values."""
    if not status:
        return None
    normalized = status.strip().lower()
    if normalized in ("unknown", "insufficientdata"):
        return 0.0
    if normalized == "meetinggoals":
        return 1.0
    if normalized == "needsattention":
        return 2.0
    return 0.0


def normalize_device_name(name: str | None) -> str:
    return (name or "").strip().lower()


def score_value(raw: float | int | None) -> float | None:
    """Graph uses -1 as unavailable for double score fields."""
    if raw is None:
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if value < 0:
        return None
    return value


def percent_to_ratio(raw: float | int | None) -> float | None:
    if raw is None:
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if value < 0:
        return None
    return value / 100.0


def ms_to_seconds(raw: float | int | None) -> float | None:
    if raw is None:
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if value < 0:
        return None
    return value / 1000.0


def minutes_to_seconds(raw: float | int | None) -> float | None:
    if raw is None:
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if value < 0:
        return None
    return value * 60.0


def int_value(raw: int | float | None) -> int | None:
    if raw is None:
        return None
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return None
    if value < 0:
        return None
    return value


def run_collector(name: str, fn) -> CollectorStatus:
    start = time.perf_counter()
    try:
        count = fn()
        return CollectorStatus(
            name=name,
            success=True,
            duration_seconds=time.perf_counter() - start,
            records=count or 0,
        )
    except Exception as exc:  # noqa: BLE001 — collector isolation
        return CollectorStatus(
            name=name,
            success=False,
            duration_seconds=time.perf_counter() - start,
            error=str(exc)[:500],
        )
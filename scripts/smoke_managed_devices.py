"""Quick live test: managedDevices collector + token (no Docker)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.auth import create_auth_provider
from app.cache import DeviceSnapshot
from app.collectors import devices
from app.config import get_settings
from app.graph_client import GraphClient


def main() -> int:
    settings = get_settings()
    auth = create_auth_provider(settings)
    token = auth.get_access_token()
    if not token:
        print("FAIL: no access token")
        return 1
    print("OK: acquired Graph token")

    graph = GraphClient(auth=auth, timeout=settings.graph_request_timeout, max_retries=3)
    device_map: dict[str, DeviceSnapshot] = {}
    name_to_id: dict[str, str] = {}
    count = devices.collect_managed_devices(graph, settings, device_map, name_to_id)
    print(f"OK: managedDevices collected {count} records (map size {len(device_map)})")
    if count <= 0:
        print("WARN: zero devices — check permissions or Intune inventory")
        return 2
    if graph.stats.errors_total:
        print(f"FAIL: graph errors {graph.stats.errors_total}")
        return 3
    sample = next(iter(device_map.values()))
    print(
        "Sample:",
        f"device_id={sample.device_id[:8]}...",
        f"name={sample.device_name[:32]}",
        f"model={sample.model or 'n/a'}",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
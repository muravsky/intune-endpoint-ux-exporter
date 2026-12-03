from unittest.mock import patch

from app.cache import CollectionSnapshot, DeviceSnapshot, SnapshotCache
from app.config import Settings
from app.orchestrator import CollectionOrchestrator


class _FakeAuth:
    def get_access_token(self) -> str:
        return "token"


def test_partial_collector_failure_retains_snapshot(settings: Settings):
    settings.collect_startup = False
    settings.collect_application_reliability = False
    settings.collect_resource_performance = False
    settings.collect_battery = False
    settings.collect_wfa = False
    settings.collect_application_aggregates = False
    cache = SnapshotCache()
    cache.update(
        CollectionSnapshot(
            devices={"d1": DeviceSnapshot(device_id="d1", device_name="PC", ux_score=99)}
        ),
        success=True,
    )

    with patch("app.orchestrator.create_auth_provider", return_value=_FakeAuth()):
        orchestrator = CollectionOrchestrator(settings, cache)

    def fail_managed(*_a, **_k):
        raise RuntimeError("graph down")

    with patch("app.orchestrator.devices.collect_managed_devices", side_effect=fail_managed):
        with patch("app.orchestrator.devices.collect_device_scores", return_value=0):
            orchestrator.run_once()

    assert cache.get_snapshot().devices["d1"].ux_score == 99
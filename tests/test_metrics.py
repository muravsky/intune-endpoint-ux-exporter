from app.cache import CollectionSnapshot, DeviceSnapshot
from app.metrics.exporter import metrics_payload, export_snapshot


def test_missing_battery_cycle_not_exported_as_zero():
    snap = CollectionSnapshot(
        devices={
            "id-1": DeviceSnapshot(
                device_id="id-1",
                device_name="laptop01",
                model="X1",
                manufacturer="Lenovo",
                battery_health_score=0,
            )
        }
    )
    export_snapshot(
        snap,
        exporter_up=1,
        collection_duration=1.0,
        graph_requests=1,
        graph_errors=0,
        graph_throttles=0,
        graph_request_duration=0.5,
        last_success_at=1_700_000_000,
    )
    body = metrics_payload().decode()
    assert "intune_ux_battery_health_score{" in body
    assert "intune_ux_battery_cycle_count{" not in body
    assert 'device="laptop01"' in body


def test_battery_cycle_present_when_available():
    snap = CollectionSnapshot(
        devices={
            "id-1": DeviceSnapshot(
                device_id="id-1",
                device_name="laptop01",
                battery_cycle_count=42,
            )
        }
    )
    export_snapshot(
        snap,
        exporter_up=1,
        collection_duration=1.0,
        graph_requests=1,
        graph_errors=0,
        graph_throttles=0,
        graph_request_duration=0.5,
        last_success_at=1_700_000_000,
    )
    body = metrics_payload().decode()
    assert "intune_ux_battery_cycle_count{" in body
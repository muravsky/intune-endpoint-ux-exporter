import time

from app.cache import CollectionSnapshot, DeviceSnapshot, SnapshotCache


def test_cache_keeps_last_snapshot_on_partial_update():
    cache = SnapshotCache()
    snap = CollectionSnapshot(
        collected_at=time.time(),
        devices={"dev1": DeviceSnapshot(device_id="dev1", ux_score=80)},
    )
    cache.update(snap, success=True)
    assert cache.ready
    assert cache.get_snapshot().devices["dev1"].ux_score == 80
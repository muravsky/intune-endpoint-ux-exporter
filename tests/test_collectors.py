import httpx
import respx

from app.collectors import devices, resource_performance
from app.cache import DeviceSnapshot
from app.config import Settings
from app.graph_client import GraphClient


class _FixedTokenAuth:
    def get_access_token(self) -> str:
        return "token"


@respx.mock
def test_device_deduplication_by_managed_device_id(settings: Settings):
    graph = GraphClient(auth=_FixedTokenAuth(), timeout=5, max_retries=2)
    v1 = settings.graph_v1_base
    respx.get(f"{v1}/deviceManagement/managedDevices").mock(
        return_value=httpx.Response(
            200,
            json={
                "value": [
                    {
                        "id": "intune-guid",
                        "deviceName": "PC01",
                        "serialNumber": "SN1",
                        "manufacturer": "Dell",
                        "model": "Latitude",
                    }
                ]
            },
        )
    )
    respx.get(f"{v1}/deviceManagement/userExperienceAnalyticsDeviceScores").mock(
        return_value=httpx.Response(
            200,
            json={
                "value": [
                    {
                        "deviceName": "PC01",
                        "endpointAnalyticsScore": 90,
                        "healthStatus": "meetingGoals",
                    }
                ]
            },
        )
    )
    devices_map: dict[str, DeviceSnapshot] = {}
    name_to_id: dict[str, str] = {}
    devices.collect_managed_devices(graph, settings, devices_map, name_to_id)
    devices.collect_device_scores(graph, settings, devices_map, name_to_id)
    assert len(devices_map) == 1
    assert devices_map["intune-guid"].ux_score == 90


@respx.mock
def test_resource_performance_percent_to_ratio(settings: Settings):
    graph = GraphClient(auth=_FixedTokenAuth(), timeout=5, max_retries=2)
    beta = settings.graph_beta_base
    respx.get(f"{beta}/deviceManagement/userExperienceAnalyticsResourcePerformance").mock(
        return_value=httpx.Response(
            200,
            json={
                "value": [
                    {
                        "deviceId": "d1",
                        "deviceName": "PC01",
                        "cpuSpikeTimePercentage": 30,
                        "ramSpikeTimePercentage": 50,
                        "deviceResourcePerformanceScore": 70,
                        "cpuSpikeTimeScore": 80,
                        "ramSpikeTimeScore": 60,
                    }
                ]
            },
        )
    )
    devices_map: dict[str, DeviceSnapshot] = {}
    resource_performance.collect_resource_performance(graph, settings, devices_map)
    assert devices_map["d1"].cpu_spike_ratio == 0.3
    assert devices_map["d1"].ram_spike_ratio == 0.5
import httpx
import pytest
import respx

from app.config import Settings
from app.graph_client import GraphClient


class _FixedTokenAuth:
    def get_access_token(self) -> str:
        return "test-token"


@pytest.fixture
def graph(settings: Settings):
    return GraphClient(
        auth=_FixedTokenAuth(),
        timeout=5.0,
        max_retries=3,
    )


@respx.mock
def test_pagination(graph: GraphClient, settings: Settings):
    page1 = {
        "value": [{"id": "1"}, {"id": "2"}],
        "@odata.nextLink": "https://graph.microsoft.com/v1.0/next",
    }
    page2 = {"value": [{"id": "3"}]}
    respx.get(f"{settings.graph_v1_base}/deviceManagement/managedDevices").mock(
        return_value=httpx.Response(200, json=page1)
    )
    respx.get("https://graph.microsoft.com/v1.0/next").mock(
        return_value=httpx.Response(200, json=page2)
    )
    items = graph.get_all("deviceManagement/managedDevices", base_url=settings.graph_v1_base)
    assert len(items) == 3


@respx.mock
def test_429_retry_after(graph: GraphClient, settings: Settings):
    url = f"{settings.graph_v1_base}/deviceManagement/managedDevices"
    route = respx.get(url)
    route.side_effect = [
        httpx.Response(429, headers={"Retry-After": "0"}, json={"error": "throttled"}),
        httpx.Response(200, json={"value": []}),
    ]
    items = graph.get_all("deviceManagement/managedDevices", base_url=settings.graph_v1_base)
    assert items == []
    assert graph.stats.throttles_total == 1


@respx.mock
def test_malformed_success_empty_body(graph: GraphClient, settings: Settings):
    url = f"{settings.graph_v1_base}/deviceManagement/managedDevices"
    respx.get(url).mock(return_value=httpx.Response(200, content=b""))
    data = graph.get_json("deviceManagement/managedDevices", base_url=settings.graph_v1_base)
    assert data == {}
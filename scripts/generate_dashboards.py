"""Generate Grafana dashboard JSON (provisioning-ready)."""

from __future__ import annotations

import json
from pathlib import Path

DS = {"type": "prometheus", "uid": "${datasource}"}
DRILL_DEVICE = (
    "/d/endpoint-ux-device-detail/endpoint-ux-device-detail"
    "?var-device=${__data.fields.device}"
)


def _datasource_variable() -> dict:
    return {
        "name": "datasource",
        "type": "datasource",
        "query": "prometheus",
        "current": {"text": "Prometheus", "value": "intune-prometheus"},
        "hide": 0,
    }


def base_dashboard(uid: str, title: str, tags: list[str], variables: list[dict]) -> dict:
    return {
        "uid": uid,
        "title": title,
        "tags": tags,
        "timezone": "browser",
        "schemaVersion": 39,
        "version": 1,
        "refresh": "5m",
        "time": {"from": "now-14d", "to": "now"},
        "templating": {"list": [_datasource_variable(), *variables]},
        "annotations": {"list": []},
        "panels": [],
    }


def stat_panel(id_: int, title: str, expr: str, x: int, y: int, w: int, h: int) -> dict:
    return {
        "id": id_,
        "type": "stat",
        "title": title,
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "datasource": DS,
        "targets": [{"expr": expr, "refId": "A"}],
        "options": {"reduceOptions": {"calcs": ["lastNotNull"]}},
    }


def timeseries_panel(id_: int, title: str, targets: list[dict], x: int, y: int, w: int, h: int) -> dict:
    return {
        "id": id_,
        "type": "timeseries",
        "title": title,
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "datasource": DS,
        "fieldConfig": {"defaults": {"custom": {"drawStyle": "line"}}},
        "targets": [{"expr": t, "refId": chr(65 + i), "legendFormat": t} for i, t in enumerate(targets)],
    }


def table_panel(id_: int, title: str, expr: str, x: int, y: int, w: int, h: int, link_field: str | None = None) -> dict:
    panel = {
        "id": id_,
        "type": "table",
        "title": title,
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "datasource": DS,
        "targets": [{"expr": expr, "refId": "A", "format": "table", "instant": True}],
        "fieldConfig": {"defaults": {"custom": {"align": "auto"}}},
    }
    if link_field:
        panel["fieldConfig"]["overrides"] = [
            {
                "matcher": {"id": "byName", "options": link_field},
                "properties": [
                    {
                        "id": "links",
                        "value": [{"title": "Device detail", "url": DRILL_DEVICE}],
                    }
                ],
            }
        ]
    return panel


def overview() -> dict:
    dash = base_dashboard(
        "endpoint-ux-overview",
        "Endpoint UX Overview",
        ["intune", "endpoint-analytics"],
        [],
    )
    dash["panels"] = [
        stat_panel(1, "Monitored devices", "count(intune_device_info)", 0, 0, 6, 4),
        stat_panel(
            2,
            "Median UX score",
            "quantile(0.5, intune_ux_score)",
            6,
            0,
            6,
            4,
        ),
        stat_panel(
            3,
            "Devices needing attention",
            'count(intune_ux_health_status == 2)',
            12,
            0,
            6,
            4,
        ),
        stat_panel(
            4,
            "% needing attention",
            "100 * count(intune_ux_health_status == 2) / count(intune_device_info)",
            18,
            0,
            6,
            4,
        ),
        timeseries_panel(
            5,
            "Fleet UX trends (median / P10 / P25)",
            [
                "quantile(0.5, intune_ux_score)",
                "quantile(0.1, intune_ux_score)",
                "quantile(0.25, intune_ux_score)",
                "quantile(0.5, intune_ux_startup_score)",
                "quantile(0.5, intune_ux_app_reliability_score)",
                "quantile(0.5, intune_ux_resource_score)",
                "quantile(0.5, intune_ux_battery_health_score)",
            ],
            0,
            4,
            24,
            8,
        ),
        timeseries_panel(
            6,
            "UX score distribution buckets",
            [
                'count(intune_ux_score < 40)',
                'count(intune_ux_score >= 40 and intune_ux_score < 60)',
                'count(intune_ux_score >= 60 and intune_ux_score < 80)',
                'count(intune_ux_score >= 80)',
            ],
            0,
            12,
            12,
            8,
        ),
        table_panel(
            7,
            "Devices requiring attention",
            "topk(50, intune_ux_score < 70)",
            12,
            12,
            12,
            8,
            link_field="device",
        ),
        timeseries_panel(
            8,
            "CPU / RAM spike trends",
            [
                "quantile(0.5, intune_ux_cpu_spike_ratio)",
                "quantile(0.5, intune_ux_ram_spike_ratio)",
            ],
            0,
            20,
            12,
            6,
        ),
        stat_panel(
            9,
            "High RAM pressure (>0.5)",
            "count(intune_ux_ram_spike_ratio > 0.5)",
            12,
            20,
            6,
            6,
        ),
        stat_panel(
            10,
            "Battery capacity <60%",
            "count(intune_ux_battery_capacity_ratio < 0.6)",
            18,
            20,
            6,
            6,
        ),
    ]
    return dash


def correlations() -> dict:
    dash = base_dashboard(
        "endpoint-ux-correlations",
        "Endpoint UX Correlations",
        ["intune", "correlation"],
        [
            {
                "name": "manufacturer",
                "type": "query",
                "datasource": DS,
                "query": "label_values(intune_device_info, manufacturer)",
                "multi": True,
                "includeAll": True,
            },
            {
                "name": "model",
                "type": "query",
                "datasource": DS,
                "query": 'label_values(intune_device_info{manufacturer=~"$manufacturer"}, model)',
                "multi": True,
                "includeAll": True,
            },
            {
                "name": "os_version",
                "type": "query",
                "datasource": DS,
                "query": "label_values(intune_device_info, os_version)",
                "multi": True,
                "includeAll": True,
            },
        ],
    )
    dash["panels"] = [
        table_panel(
            1,
            "UX by hardware model",
            'quantile by (model) (0.5, intune_ux_score{manufacturer=~"$manufacturer", model=~"$model"})',
            0,
            0,
            24,
            8,
        ),
        {
            "id": 2,
            "type": "xychart",
            "title": "CPU vs RAM correlation",
            "gridPos": {"x": 0, "y": 8, "w": 12, "h": 10},
            "datasource": DS,
            "targets": [
                {
                    "expr": 'intune_ux_cpu_spike_ratio{model=~"$model"}',
                    "refId": "A",
                },
                {
                    "expr": 'intune_ux_ram_spike_ratio{model=~"$model"}',
                    "refId": "B",
                },
            ],
        },
        timeseries_panel(
            3,
            "UX vs RAM pressure (selected model)",
            [
                'quantile(0.5, intune_ux_score{model=~"$model"})',
                'quantile(0.5, intune_ux_ram_spike_ratio{model=~"$model"})',
            ],
            12,
            8,
            12,
            10,
        ),
        table_panel(
            4,
            "Metric degradation over range (manual thresholds in queries)",
            'delta(intune_ux_score{model=~"$model"}[7d])',
            0,
            18,
            24,
            8,
        ),
    ]
    return dash


def device_detail() -> dict:
    dash = base_dashboard(
        "endpoint-ux-device-detail",
        "Endpoint UX Device Detail",
        ["intune", "helpdesk"],
        [
            {
                "name": "device",
                "type": "query",
                "datasource": DS,
                "query": "label_values(intune_device_info, device)",
                "includeAll": False,
            }
        ],
    )
    sel = 'device="$device"'
    dash["panels"] = [
        stat_panel(1, "UX score", f"intune_ux_score{{{sel}}}", 0, 0, 4, 4),
        stat_panel(2, "Startup", f"intune_ux_startup_score{{{sel}}}", 4, 0, 4, 4),
        stat_panel(3, "App reliability", f"intune_ux_app_reliability_score{{{sel}}}", 8, 0, 4, 4),
        stat_panel(4, "Resource", f"intune_ux_resource_score{{{sel}}}", 12, 0, 4, 4),
        stat_panel(5, "Battery", f"intune_ux_battery_health_score{{{sel}}}", 16, 0, 4, 4),
        stat_panel(6, "Health status", f"intune_ux_health_status{{{sel}}}", 20, 0, 4, 4),
        timeseries_panel(
            7,
            "UX history",
            [
                f"intune_ux_score{{{sel}}}",
                f"intune_ux_startup_score{{{sel}}}",
                f"intune_ux_app_reliability_score{{{sel}}}",
                f"intune_ux_resource_score{{{sel}}}",
                f"intune_ux_battery_health_score{{{sel}}}",
            ],
            0,
            4,
            24,
            8,
        ),
        timeseries_panel(
            8,
            "Resource history",
            [
                f"intune_ux_cpu_spike_ratio{{{sel}}}",
                f"intune_ux_ram_spike_ratio{{{sel}}}",
            ],
            0,
            12,
            12,
            8,
        ),
        timeseries_panel(
            9,
            "Battery history",
            [
                f"intune_ux_battery_capacity_ratio{{{sel}}}",
                f"intune_ux_battery_estimated_runtime_seconds{{{sel}}}",
                f"intune_ux_battery_cycle_count{{{sel}}}",
            ],
            12,
            12,
            12,
            8,
        ),
        table_panel(
            10,
            "Peer comparison vs model median (PromQL delta)",
            f'intune_ux_ram_spike_ratio{{{sel}}} - quantile(0.5, intune_ux_ram_spike_ratio{{model=~".*"}})',
            0,
            20,
            24,
            6,
        ),
    ]
    return dash


def main() -> None:
    out = Path(__file__).resolve().parents[1] / "dashboards"
    out.mkdir(exist_ok=True)
    for name, builder in [
        ("endpoint-ux-overview.json", overview),
        ("endpoint-ux-correlations.json", correlations),
        ("endpoint-ux-device-detail.json", device_detail),
    ]:
            path = out / name
            path.write_text(json.dumps(builder(), indent=2), encoding="utf-8")
            print(f"Wrote {path}")


if __name__ == "__main__":
    main()
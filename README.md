# Intune Endpoint UX Exporter

[![Docker Hub](https://img.shields.io/badge/Docker%20Hub-muravsky%2Fintune--endpoint--ux--exporter-blue)](https://hub.docker.com/repository/docker/muravsky/intune-endpoint-ux-exporter)

Lightweight **Prometheus-compatible exporter** for Microsoft Intune **Endpoint Analytics** (user experience) data, with Grafana dashboards for fleet, correlation, and device troubleshooting views.

```
Microsoft Graph → Intune UX Exporter → Prometheus / VictoriaMetrics → Grafana
```

## Container image (Docker Hub)

Official image: **[muravsky/intune-endpoint-ux-exporter](https://hub.docker.com/repository/docker/muravsky/intune-endpoint-ux-exporter)** on Docker Hub.

| Reference | |
|-----------|---|
| Image | `docker.io/muravsky/intune-endpoint-ux-exporter` |
| Pull | `docker pull muravsky/intune-endpoint-ux-exporter:latest` |
| Tags | `latest`, plus release tags (e.g. `0.1.0` from `pyproject.toml`) |

**Pull and run** (Entra credentials via `.env`):

```bash
docker pull muravsky/intune-endpoint-ux-exporter:latest
docker run -d --name intune-ux-exporter -p 9105:9105 --env-file .env \
  muravsky/intune-endpoint-ux-exporter:latest
```

Or with Compose:

```bash
# Windows
set DOCKER_IMAGE=muravsky/intune-endpoint-ux-exporter:latest
docker compose -f docker-compose.hub.yml up -d
```

```bash
# Linux / macOS / WSL
export DOCKER_IMAGE=muravsky/intune-endpoint-ux-exporter:latest
docker compose -f docker-compose.hub.yml up -d
```

### Build and push (maintainers)

See `docker/image.env.example`. Set `DOCKERHUB_USER=muravsky`, then:

```powershell
.\scripts\publish-docker-image.ps1
```

```bash
chmod +x scripts/publish-docker-image.sh
./scripts/publish-docker-image.sh
```

If WSL reports `bash\r: No such file or directory`, run `sed -i 's/\r$//' scripts/publish-docker-image.sh` (repo `.gitattributes` keeps `*.sh` as LF on checkout).

Local build only: `.\scripts\publish-docker-image.ps1 -LoadLocally`

## Architecture

```mermaid
flowchart LR
  A[Microsoft Graph] -->|periodic collectors| B[Snapshot cache]
  B --> C[Prometheus metrics]
  D[Prometheus scrape] --> E[/metrics/]
  E --> C
  C --> F[Grafana]
```

- **Graph collectors** run on `INTUNE_COLLECTION_INTERVAL` (default **3600s**), independent of scrape frequency.
- **Prometheus** scrapes `/metrics` every 1–5 minutes without extra Graph calls.
- On Graph failure, the **last successful snapshot** remains exposed; exporter self-metrics show freshness/errors.
- **No internal history DB** — time series history is created by the TSDB.

## Quick start (Docker)

1. Copy `.env.example` to `.env` and set Entra application credentials.
2. Either use the [published image](#container-image-docker-hub) or build locally:

```bash
docker compose up -d intune-ux-exporter
```

Optional: set `DOCKER_IMAGE=muravsky/intune-endpoint-ux-exporter:0.1.0` in `docker/image.env` to align local build tags with Hub.

3. Scrape `http://<host>:9105/metrics`.

Optional local observability stack:

```bash
docker compose --profile observability up -d
```

## Microsoft Entra application setup

1. **App registration** (single tenant or multitenant per your policy).
2. Create a **client secret** (or plan certificate / managed identity later).
3. **Application permission** (admin consent):
   - `DeviceManagementManagedDevices.Read.All`
4. Ensure **Intune license** and **Endpoint Analytics** enabled for the tenant.

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `TENANT_ID` | — | Entra tenant ID |
| `CLIENT_ID` | — | Application (client) ID |
| `CLIENT_SECRET` | — | Client secret |
| `INTUNE_COLLECTION_INTERVAL` | `3600` | Graph collection period (seconds) |
| `GRAPH_REQUEST_TIMEOUT` | `60` | HTTP timeout (seconds) |
| `GRAPH_MAX_RETRIES` | `5` | Max retries (429/5xx) |
| `GRAPH_USE_BETA` | `true` | Use beta API for battery/resource/WFA |
| `LOG_LEVEL` | `INFO` | Logging level |
| `HTTP_LISTEN_ADDRESS` | `0.0.0.0` | Bind address |
| `HTTP_LISTEN_PORT` | `9105` | HTTP port |
| `COLLECT_*` | core on | Toggle optional collectors (see `.env.example`) |

## HTTP endpoints

| Path | Purpose |
|------|---------|
| `GET /metrics` | Prometheus exposition |
| `GET /health` | Liveness |
| `GET /ready` | Readiness (503 until first successful snapshot) |
| `GET /status` | Diagnostics (no tokens/secrets/Graph payloads) |

## Prometheus / VictoriaMetrics scrape

```yaml
scrape_configs:
  - job_name: intune-endpoint-ux-exporter
    scrape_interval: 1m
    static_configs:
      - targets: ["intune-ux-exporter:9105"]
```

See `provisioning/victoriametrics-scrape.yml` for a compose example.

## Grafana provisioning

1. Mount `provisioning/grafana` and `dashboards/` (see `docker-compose.yml` observability profile).
2. Datasource UID defaults to `intune-prometheus`; dashboards use `${datasource}` variable.
3. Dashboards:
   - `dashboards/endpoint-ux-overview.json`
   - `dashboards/endpoint-ux-correlations.json`
   - `dashboards/endpoint-ux-device-detail.json`

Regenerate dashboards after query changes:

```bash
python scripts/generate_dashboards.py
```

**Navigation:** Overview device table links to **Device Detail** via Grafana data links.

## Graph API coverage

See **[docs/API-COVERAGE.md](docs/API-COVERAGE.md)** for:

- Which UI metrics are AVAILABLE vs NOT AVAILABLE
- Beta API usage
- Transformations and known OData quirks

## Metric reference (selected)

| Metric | Type | Labels | Unit | Missing data |
|--------|------|--------|------|--------------|
| `intune_ux_score` | Gauge | device, device_id, model, manufacturer | score 0–100 | omitted |
| `intune_ux_health_status` | Gauge | same | 0/1/2 | omitted |
| `intune_ux_cpu_spike_ratio` | Gauge | same | ratio 0–1 | omitted |
| `intune_ux_battery_capacity_ratio` | Gauge | same | ratio 0–1 | omitted |
| `intune_ux_app_crashes` | Gauge | same | count (~29d window) | omitted |
| `intune_device_info` | Gauge | device_id + metadata | constant `1` | — |
| `intune_exporter_up` | Gauge | — | 1=last cycle OK | |
| `intune_exporter_last_success_timestamp_seconds` | Gauge | — | unix time | |

Full mapping to Microsoft fields is in `docs/API-COVERAGE.md`.

## Example PromQL / MetricsQL queries

```promql
# Fleet median UX
quantile(0.5, intune_ux_score)

# Devices needing attention
count(intune_ux_health_status == 2)

# Sustained RAM pressure (3 scrapes, 1h collection → tune for your scrape interval)
count(count_over_time((intune_ux_ram_spike_ratio > 0.5)[3h:1m]) >= 3)

# Peer deviation (device vs model median) — run in Grafana for selected device
intune_ux_ram_spike_ratio{device="HOSTNAME"}
  - quantile by (model) (0.5, intune_ux_ram_spike_ratio)

# Battery replacement candidates
count(intune_ux_battery_capacity_ratio < 0.7)
```

## Development

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest -q
uvicorn app.main:app --host 0.0.0.0 --port 9105
```

## Troubleshooting

| Symptom | Check |
|---------|-------|
| `/ready` 503 | First collection not finished; verify Entra permissions |
| `intune_exporter_up == 0` | Core collectors failed; see `/status` collector errors |
| Empty device metrics | Endpoint Analytics disabled or insufficient data in tenant |
| Missing battery/resource | Beta API blocked; set `GRAPH_USE_BETA=true`, confirm permissions |
| Stale metrics | Compare `intune_exporter_last_success_timestamp_seconds` with `time()` |

Logs are **JSON** to stdout; tokens and secrets are not logged.

## Security considerations

- Use least-privilege app role (`DeviceManagementManagedDevices.Read.All` only).
- Store `CLIENT_SECRET` in a secret manager / orchestrator secrets, not in images.
- `/status` masks `CLIENT_SECRET`; never enable debug logging of HTTP headers.
- Authentication is isolated in `app/auth.py` for future **certificate** or **managed identity** providers.
- Prometheus labels intentionally exclude usernames, emails, and per-event application dimensions.

## License

This project is released under the **[MIT License](LICENSE)**.

The software is provided **“as is”**, without warranty of any kind. There is **no guarantee** of correctness, availability, security, or fitness for production use. Microsoft Intune, Endpoint Analytics, and Microsoft Graph are third-party services; their behavior and APIs can change without notice. This project is **not affiliated with, endorsed by, or supported by Microsoft**.

Use at your own risk. You are responsible for validating metrics, permissions, and compliance in your environment.
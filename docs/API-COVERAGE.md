# Microsoft Graph API coverage for Intune Endpoint UX Exporter

This document maps each requested Prometheus metric to Microsoft Graph availability.
Classifications follow the project requirements.

**Legend:** AVAILABLE | AVAILABLE WITH TRANSFORMATION | AVAILABLE ONLY AS AGGREGATE | BETA API | NOT AVAILABLE THROUGH GRAPH | UNKNOWN / REQUIRES VALIDATION

## Summary

| Area | Primary Graph resource | API version | Permission |
|------|------------------------|-------------|------------|
| Overall UX scores | `userExperienceAnalyticsDeviceScores` | v1.0 | `DeviceManagementManagedDevices.Read.All` |
| Startup detail | `userExperienceAnalyticsDevicePerformance` | v1.0 | `DeviceManagementManagedDevices.Read.All` |
| App reliability (device) | `userExperienceAnalyticsAppHealthDevicePerformance` | v1.0 | `DeviceManagementManagedDevices.Read.All` |
| App reliability (app) | `userExperienceAnalyticsAppHealthApplicationPerformance` | v1.0 | `DeviceManagementManagedDevices.Read.All` |
| Resource performance | `userExperienceAnalyticsResourcePerformance` | **beta** | `DeviceManagementManagedDevices.Read.All` |
| Battery health | `userExperienceAnalyticsBatteryHealthDevicePerformance` | **beta** | `DeviceManagementManagedDevices.Read.All` |
| Work From Anywhere | `userExperienceAnalyticsWorkFromAnywhereMetrics` | **beta** | `DeviceManagementManagedDevices.Read.All` |
| Device metadata | `managedDevices` | v1.0 | `DeviceManagementManagedDevices.Read.All` |

> **Note:** Intune Graph APIs require an active Intune license and Endpoint Analytics enabled in the tenant.

## Known Microsoft limitations

1. **`userExperienceAnalyticsOverview` singleton** – Documented in community/live testing as removed or non-functional on many tenants; **NOT AVAILABLE** as a reliable API. Fleet-level metrics are computed in Grafana from per-device series (`quantile`, `count`).
2. **Startup history** – `userExperienceAnalyticsDeviceStartupHistory` returns **per boot events**, not current summary state. This exporter uses `userExperienceAnalyticsDevicePerformance` for operational device startup metrics instead of exposing individual boot events to Prometheus.
3. **Startup processes** – `userExperienceAnalyticsDeviceStartupProcesses` has pagination/query quirks (bare list may return one device). **NOT EXPORTED** (high cardinality / incomplete list risk).
4. **Beta APIs** – Battery, resource performance, and WFA may change; pin `GRAPH_USE_BETA=true` and monitor Microsoft release notes.
5. **OData operators** – Some Endpoint Analytics endpoints reject `$top` or `$orderby` (Intune troubleshooting docs). The exporter uses default pagination via `@odata.nextLink` only.
6. **Score sentinel** – Many double score fields use **`-1`** for unavailable; exporter omits those samples (not zero).
7. **App crash/hang counts** – Device-level aggregates in `userExperienceAnalyticsAppHealthDevicePerformance`; rolling window aligns with Intune Endpoint Analytics reporting (approximately **29 days** for related views; field `processedDateTime` marks computation time).
8. **Device join key** – `userExperienceAnalyticsDeviceScores` has `deviceName` but not always `deviceId`; exporter joins via `managedDevices` (`deviceName` → Intune `id`).

## Metric coverage table

| Prometheus metric | Status | Graph endpoint | Field | Transformation |
|-------------------|--------|----------------|-------|----------------|
| `intune_ux_score` | AVAILABLE | `GET /deviceManagement/userExperienceAnalyticsDeviceScores` | `endpointAnalyticsScore` | Omit if score `< 0` |
| `intune_ux_health_status` | AVAILABLE WITH TRANSFORMATION | same | `healthStatus` enum | Map to 0/1/2 |
| `intune_ux_startup_score` | AVAILABLE | Device scores **or** `userExperienceAnalyticsDevicePerformance` | `startupPerformanceScore` | Prefer performance object when collector enabled |
| `intune_ux_startup_boot_seconds` | AVAILABLE WITH TRANSFORMATION | `userExperienceAnalyticsDevicePerformance` | `coreBootTimeInMs` + `groupPolicyBootTimeInMs` | ms → seconds |
| `intune_ux_startup_signin_seconds` | AVAILABLE WITH TRANSFORMATION | same | `coreLoginTimeInMs` + `groupPolicyLoginTimeInMs` + `responsiveDesktopTimeInMs` | ms → seconds |
| `intune_ux_app_reliability_score` | AVAILABLE | Device scores **or** `userExperienceAnalyticsAppHealthDevicePerformance` | `appReliabilityScore` / `deviceAppHealthScore` | Omit if unavailable |
| `intune_ux_app_crashes` | AVAILABLE ONLY AS AGGREGATE | `userExperienceAnalyticsAppHealthDevicePerformance` | `appCrashCount` | Tenant-defined rolling window |
| `intune_ux_app_hangs` | AVAILABLE ONLY AS AGGREGATE | same | `appHangCount` | same |
| `intune_ux_resource_score` | BETA API | `GET /beta/deviceManagement/userExperienceAnalyticsResourcePerformance` | `deviceResourcePerformanceScore` | Per-device rows with `deviceId` |
| `intune_ux_cpu_spike_score` | BETA API | same | `cpuSpikeTimeScore` | |
| `intune_ux_ram_spike_score` | BETA API | same | `ramSpikeTimeScore` | |
| `intune_ux_cpu_spike_ratio` | AVAILABLE WITH TRANSFORMATION | same | `cpuSpikeTimePercentage` | % → ratio (÷100) |
| `intune_ux_ram_spike_ratio` | AVAILABLE WITH TRANSFORMATION | same | `ramSpikeTimePercentage` | % → ratio |
| `intune_ux_battery_health_score` | BETA API | `GET /beta/deviceManagement/userExperienceAnalyticsBatteryHealthDevicePerformance` | `deviceBatteryHealthScore` | Also on device scores v1.0 as lower-fidelity fallback |
| `intune_ux_battery_capacity_ratio` | AVAILABLE WITH TRANSFORMATION | beta battery resource | `maxCapacityPercentage` | % → ratio |
| `intune_ux_battery_estimated_runtime_seconds` | AVAILABLE WITH TRANSFORMATION | same | `estimatedRuntimeInMinutes` | minutes → seconds |
| `intune_ux_battery_cycle_count` | BETA API | same | `fullBatteryDrainCount` or `deviceBatteriesDetails[].fullBatteryDrainCount` | Omit if absent or negative |
| `intune_wfa_score` | BETA API / UNKNOWN | `userExperienceAnalyticsWorkFromAnywhereMetrics/.../metricDevices` | varies | Field names differ by API revision; validate per tenant |
| `intune_wfa_windows_score` | BETA API / UNKNOWN | same | `windowsScore` (if present) | |
| `intune_wfa_cloud_identity_score` | BETA API / UNKNOWN | same | `cloudIdentityScore` | |
| `intune_wfa_cloud_management_score` | BETA API / UNKNOWN | same | `cloudManagementScore` | |
| `intune_wfa_cloud_provisioning_score` | BETA API / UNKNOWN | same | `cloudProvisioningScore` | |
| `intune_device_info` | AVAILABLE | `GET /deviceManagement/managedDevices` + EA segments | serial, OS, join, autopilot | Value `1` |
| `intune_app_*` (aggregates) | AVAILABLE ONLY AS AGGREGATE | `userExperienceAnalyticsAppHealthApplicationPerformance` | per-app fields | Optional collector; labels `application`, `publisher` |

## NOT AVAILABLE THROUGH GRAPH (portal-only or event streams)

The following Intune portal experiences are **not** exported to Prometheus by design:

| UI concept | Reason |
|----------|--------|
| Individual app crash events | Only aggregates available; event streams would explode cardinality |
| Device Timeline events | No stable Graph feed for Prometheus |
| Failure buckets / stop codes per device in UX metrics | Available on `userExperienceAnalyticsDeviceStartupHistory` as **events**, excluded per requirements |
| Real-time per-process resource usage | Not in Endpoint Analytics Graph summaries |
| Historical UX beyond Intune retention | Exporter stores latest snapshot; long history via TSDB scrape retention |

## Validation checklist for your tenant

1. Confirm Endpoint Analytics enabled (devices appear in `userExperienceAnalyticsDeviceScores`).
2. Call beta battery/resource endpoints with app permissions; record HTTP status if empty.
3. Validate WFA nested path responds; adjust collector if Microsoft renames segment.
4. Compare a known device in portal vs `/metrics` labels (`device`, `device_id`).

## References

- [userExperienceAnalyticsDeviceScores](https://learn.microsoft.com/en-us/graph/api/resources/intune-devices-userexperienceanalyticsdevicescores)
- [userExperienceAnalyticsDevicePerformance](https://learn.microsoft.com/en-us/graph/api/resources/intune-devices-userexperienceanalyticsdeviceperformance)
- [userExperienceAnalyticsAppHealthDevicePerformance](https://learn.microsoft.com/en-us/graph/api/resources/intune-devices-userexperienceanalyticsapphealthdeviceperformance)
- [userExperienceAnalyticsResourcePerformance (beta)](https://learn.microsoft.com/en-us/graph/api/resources/intune-devices-userexperienceanalyticsresourceperformance)
- [userExperienceAnalyticsBatteryHealthDevicePerformance (beta)](https://learn.microsoft.com/en-us/graph/api/resources/intune-devices-userexperienceanalyticsbatteryhealthdeviceperformance)
- [Endpoint Analytics troubleshooting (OData limits)](https://learn.microsoft.com/en-us/intune/endpoint-analytics/troubleshoot)
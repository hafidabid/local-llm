## ADDED Requirements

### Requirement: Device usage sampling

The system SHALL collect a point-in-time snapshot of device usage on Apple Silicon,
sourcing CPU% and RAM from `psutil` and GPU/unified-memory counters from MLX Metal APIs.
Sampling MUST NOT raise to callers; any unavailable metric SHALL be reported as `null`
(or `0` for CPU%) and logged, never crash the request.

#### Scenario: CPU and RAM are sampled via psutil

- **WHEN** a device snapshot is collected
- **THEN** `cpu_pct` is the system-wide CPU percent from `psutil.cpu_percent`
- **AND** `ram` contains `used`, `total` (bytes), and `pct` from `psutil.virtual_memory`

#### Scenario: GPU memory is sampled via MLX Metal APIs

- **WHEN** a device snapshot is collected
- **THEN** `gpu` contains `active_mem`, `peak_mem`, and `cache_mem` from
  `mlx.core.metal.get_active_memory`/`get_peak_memory`/`get_cache_memory`
- **AND** `gpu.total_mem` is derived from `mlx.core.metal.device_info`

#### Scenario: A metric source is unavailable

- **WHEN** a metric source raises or is missing (for example the MLX Metal API)
- **THEN** the affected fields are reported as `null` and a warning is logged
- **AND** the remaining metrics are still returned successfully

#### Scenario: No model is loaded at startup

- **WHEN** a snapshot is collected before any model is loaded (e.g. right after startup)
- **THEN** `gpu` memory counters are reported as `0` or `null` without error
- **AND** `active_model` is `null` and `loaded_models` is an empty list

#### Scenario: Peak memory is monotonic across samples

- **WHEN** consecutive snapshots are collected during ongoing generation
- **THEN** each snapshot's `gpu.peak_mem` is greater than or equal to the previous
  snapshot's `gpu.peak_mem`
- **AND** sampling stays cheap enough to run under load without blocking the request

### Requirement: Unified-memory GPU limitation is documented

The system SHALL report Metal memory counters only and MUST NOT report a synthetic GPU
utilization percentage, because Apple Silicon uses a unified memory architecture and Metal
exposes no per-process GPU utilization. The limitation SHALL be documented for clients.

#### Scenario: No GPU utilization percentage is emitted

- **WHEN** a device snapshot is produced
- **THEN** the `gpu` object contains memory counters (`active_mem`, `peak_mem`,
  `cache_mem`, `total_mem`) and no `gpu_pct`/utilization field

#### Scenario: Metal API unavailable or no model loaded

- **WHEN** the MLX Metal API is unavailable, or no model has been loaded yet
- **THEN** the `gpu` memory fields are reported as `null` or `0` gracefully
- **AND** still no synthetic utilization percentage is fabricated

### Requirement: System metrics endpoint

The system SHALL expose `GET /api/system/metrics` returning the current device snapshot
plus runtime context as
`{ cpu_pct, ram: {used,total,pct}, gpu: {active_mem, peak_mem, cache_mem, total_mem},
active_model, loaded_models, uptime_s }`.

#### Scenario: Client requests a metrics snapshot

- **WHEN** a client sends `GET /api/system/metrics`
- **THEN** the response is `200` with `cpu_pct`, `ram`, and `gpu` objects
- **AND** it includes `active_model`, `loaded_models`, and `uptime_s` (seconds since start)

#### Scenario: Active/loaded model context is included

- **WHEN** a metrics snapshot is built
- **THEN** `active_model` reflects the currently active model and `loaded_models` lists
  models currently held in memory
- **AND** when the multi-model registry is unavailable it falls back to the single
  configured model without error

#### Scenario: A sampler raises while building the snapshot

- **WHEN** a client sends `GET /api/system/metrics` and an underlying sampler
  (e.g. `psutil` or the MLX Metal API) raises
- **THEN** the endpoint still returns `200` with partial data, setting the failed
  fields to `null` and logging a warning
- **AND** the endpoint never returns a `500` because telemetry failed

#### Scenario: Snapshot requested before any model is loaded

- **WHEN** a client sends `GET /api/system/metrics` at startup with no model loaded
- **THEN** the response is `200` with `active_model` `null` and `loaded_models` `[]`
- **AND** the `gpu` counters are `0` or `null` without error

### Requirement: Live metrics WebSocket

The system SHALL expose `WS /ws/metrics` that pushes the same device snapshot object as
`GET /api/system/metrics` approximately once per second until the client disconnects.

#### Scenario: Client subscribes to live metrics

- **WHEN** a client connects to `WS /ws/metrics`
- **THEN** the server sends a JSON snapshot (same shape as `GET /api/system/metrics`)
  approximately once per second

#### Scenario: Client disconnects

- **WHEN** the WebSocket client disconnects mid-stream
- **THEN** the push loop catches the disconnect, stops cleanly, and performs no further
  work for that connection
- **AND** no background task or timer outlives the closed socket

#### Scenario: Multiple concurrent subscribers

- **WHEN** several clients connect to `WS /ws/metrics` at the same time
- **THEN** each connection receives its own ~1/second stream of snapshots independently
- **AND** one client disconnecting does not interrupt the streams of the others

### Requirement: Optional metrics persistence

The system SHALL best-effort persist sampled metrics into the `metrics_samples` table
`(ts, cpu_pct, ram_used, ram_total, gpu_active_mem, gpu_peak_mem)` when the SQLite
persistence layer (`app/db.py`, owned by `sqlite-persistence`) is present. Persistence
MUST be optional: its absence or failure SHALL NOT affect live metrics delivery.

#### Scenario: Persistence layer is available

- **WHEN** a metrics sample is taken and the `metrics_samples` accessor exists
- **THEN** a row with `ts`, `cpu_pct`, `ram_used`, `ram_total`, `gpu_active_mem`, and
  `gpu_peak_mem` is inserted

#### Scenario: Persistence layer is absent or fails

- **WHEN** the DB accessor is missing or an insert raises
- **THEN** a warning is logged and live metrics continue to be served unaffected

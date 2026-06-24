## Why

The platform offers no visibility into how hard the machine is working or how fast
generation runs. A local-first Mac app should surface live device usage (CPU, RAM,
Apple-Silicon GPU/Metal memory) and per-generation inference metrics (token counts,
tokens/sec, latency) so the user can size models to their hardware and trust the
system. The frontend's device-usage dashboard depends on these endpoints and shapes.

## What Changes

- Add a sampling layer that collects device usage: CPU% and RAM (used/total/pct) via
  `psutil`, and GPU/unified-memory (active/peak/cache/total) via MLX Metal APIs.
- Add `GET /api/system/metrics` returning a point-in-time snapshot
  `{ cpu_pct, ram, gpu, active_model, loaded_models, uptime_s }`.
- Add `WS /ws/metrics` that pushes the same snapshot object ~1/second for live dashboards.
- Compute per-generation inference metrics (prompt/completion/total tokens, tokens/sec,
  latency) from the tokenizer and stream, and attach a `usage` object to every chat
  response: JSON body, final SSE chunk of `/v1/chat/completions`, and the `/ws/chat`
  `"done"` event.
- Optionally persist samples to the `metrics_samples` table (table owned/declared by
  `sqlite-persistence`); persistence is best-effort and disabled gracefully when the DB
  layer is absent.

## Capabilities

### New Capabilities
- `system-telemetry`: Sampling and exposure of device usage (CPU/RAM via psutil,
  GPU/Metal memory via MLX), plus `GET /api/system/metrics` and `WS /ws/metrics`.
- `inference-telemetry`: Per-generation token counts, tokens/sec, and latency, attached
  as a `usage` object to chat responses (JSON, final SSE chunk, `/ws/chat` "done" event).

### Modified Capabilities
<!-- None: this change only adds new capabilities. Existing chat responses gain a `usage`
     object, but no prior spec-level requirement governs that shape. -->

## Impact

- Code: new `app/telemetry.py` (sampling + tokens/sec helpers) and new routes in
  `app/controllers.py`; small additions to OpenAI/`usage` builders in `app/helpers.py`.
- APIs: new `GET /api/system/metrics`, new `WS /ws/metrics`; chat responses extended with
  a `usage` object (additive, non-breaking).
- Dependencies: adds `psutil`; reuses MLX (`mlx.core.metal`) already present.
- Cross-change: consumes the `metrics_samples` table owned by `sqlite-persistence`
  (optional history) and `active_model`/`loaded_models` from `multi-model-backend`. The
  `react-chat-frontend` device dashboard consumes these endpoints. Shapes are fixed by
  the shared brief.

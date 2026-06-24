## Context

The existing backend (FastAPI + `mlx_lm`) streams tokens and reports only a coarse
`latency_seconds`. The `usage` block emitted by `openai_chat_completion_response` in
`app/helpers.py` is hardcoded to zeros. There is no device-usage endpoint at all.

This change is change #3 of a 5-change proposal. It runs on Mac / Apple Silicon only:
CPU/RAM come from `psutil`; GPU/unified-memory come from MLX Metal APIs. Because Apple
Silicon uses a unified memory architecture and Metal exposes no per-process GPU
utilization, we report Metal memory counters rather than a GPU%.

### Cross-change contracts

The exact endpoint paths and JSON shapes are defined in the shared brief
(`scratchpad/shared-brief.md`, "System & inference telemetry") and are the single source
of truth. This change OWNS those telemetry contracts and defines them in full; it does
not redesign them. Dependency ordering:

- `multi-model-backend` (change #1) provides `active_model` and `loaded_models`, surfaced
  in the metrics snapshot. Before it lands, fall back to the single hardcoded model.
- `sqlite-persistence` (change #2) OWNS and declares the `metrics_samples` table. This
  change only writes rows when that DB layer (`app/db.py`) is present; persistence is
  optional and best-effort.
- `react-chat-frontend` (change #5) CONSUMES `GET /api/system/metrics`, `WS /ws/metrics`,
  and the per-response `usage` object.

## Goals / Non-Goals

**Goals:**
- Expose a single point-in-time device snapshot via `GET /api/system/metrics`.
- Push the same snapshot ~1/second over `WS /ws/metrics` for live dashboards.
- Attach an accurate `usage` object (prompt/completion/total tokens, tokens_per_second,
  latency_seconds) to JSON responses, the final SSE chunk, and the `/ws/chat` "done" event.
- Never crash a request or startup because telemetry failed; degrade to nulls/zeros + log.

**Non-Goals:**
- True per-process GPU utilization percentage (not available on Apple Silicon Metal).
- Cross-platform metrics (NVIDIA/Linux/Windows) — out of scope by platform decision.
- A historical metrics query API or charts backend; we only optionally persist raw samples.
- Authentication/rate-limiting on the metrics endpoints (local app).

## Decisions

### CPU/RAM via `psutil`
Use `psutil.cpu_percent(interval=None)` for a non-blocking system-wide CPU% and
`psutil.virtual_memory()` for `used`/`total`/`percent`. `interval=None` returns the value
since the previous call, so the WS loop's ~1s cadence yields meaningful deltas; the first
read may be `0.0` and is acceptable. Alternative considered: `os`/`resource` parsing —
rejected as platform-fragile and more code. `psutil` is a small, well-supported dependency.

### GPU / unified memory via MLX Metal APIs
Read Metal counters from `mlx.core.metal`: `get_active_memory()` (active allocations),
`get_peak_memory()` (peak since process start / last reset), `get_cache_memory()` (MLX
buffer cache), and `device_info()` for static device facts including total/`max_recommended`
memory used as `total_mem`. Imports are lazy (inside the sampler) per existing convention.
The snapshot's `gpu` object is `{ active_mem, peak_mem, cache_mem, total_mem }` in bytes.
Alternatives considered: `powermetrics` (needs sudo, heavyweight) and IOKit (private,
complex) — rejected for a local dev tool.

### Apple-Silicon unified-memory caveat (no per-process GPU%)
On Apple Silicon, CPU and GPU share one unified memory pool and Metal exposes no
per-process GPU busy percentage. We therefore report **Metal memory counters only** and do
NOT fabricate a `gpu_pct`. The spec and API document this limitation explicitly; clients
should present GPU as memory, not utilization. This is a deliberate honesty trade-off over
a misleading synthetic number.

### Token counts from the tokenizer / stream
- `prompt_tokens`: length of the tokenized prompt. `build_prompt()` already calls
  `tokenizer.apply_chat_template(...)`; we tokenize/measure that prompt to get its length.
- `completion_tokens`: count generated tokens. For streaming, MLX `stream_generate` yields
  per-step responses; count steps (or use the final response's reported token count when
  available). For non-streaming `generate`, re-tokenize the output text as a fallback.
- `total_tokens = prompt_tokens + completion_tokens`.
Alternative considered: trusting only `len(text)` characters — rejected as inaccurate.
Counts are best-effort; if the tokenizer is unavailable, emit `0` and log, never raise.

### tokens/sec computation
`tokens_per_second = completion_tokens / generation_seconds`, where `generation_seconds`
is wall-clock time spent generating (from first generation start to last token), guarded
against divide-by-zero (return `0.0` when elapsed is ~0). We measure completion tokens
only (decode throughput), which matches how users read "tok/s". `latency_seconds` remains
total request wall-clock (including prompt processing) for backward compatibility.

### Sampling interval & WS push
`WS /ws/metrics` pushes one snapshot per `~1.0s` using an `asyncio.sleep(1.0)` loop;
each push calls the same `collect_metrics()` used by `GET /api/system/metrics`, so both
endpoints share one code path. Sampling is cheap (psutil + MLX counter reads), so no
background thread or caching is required. On client disconnect the loop exits cleanly.

### Optional persistence via `sqlite-persistence`
When `app/db.py` exposes an insert for `metrics_samples`, the WS loop best-effort writes
`(ts, cpu_pct, ram_used, ram_total, gpu_active_mem, gpu_peak_mem)`. The table is OWNED by
`sqlite-persistence`; this change does not create or migrate it. If the accessor is
missing or insertion fails, log a warning and continue serving live metrics. Persistence
is off by default until the DB layer exists, so this change ships standalone.

## Risks / Trade-offs

- [First `cpu_percent` read returns 0.0] → Document it; WS cadence self-corrects after the
  first sample, and `GET` callers can poll twice if they need a settled value.
- [No per-process GPU% on Apple Silicon] → Report Metal memory and document the limitation
  in the spec and API response rather than inventing a number.
- [Token counts depend on tokenizer internals across models] → Treat counts as best-effort
  with safe fallbacks (re-tokenize output, or 0) and never raise from telemetry code.
- [MLX Metal API names could shift across versions] → Wrap each counter read in a guarded
  helper that returns `None` on `AttributeError`/exception and logs once.
- [WS loop leaks on abrupt disconnect] → Catch `WebSocketDisconnect`, break the loop, and
  rely on `asyncio.sleep` cancellation; no background tasks outlive the socket.
- [Persistence coupling to a not-yet-landed table] → Feature-detect `app/db.py`; absence is
  a no-op, so this change neither blocks on nor breaks if `sqlite-persistence` is delayed.

## Testing & Verification

Tests use `pytest` + `fastapi.testclient.TestClient`. All telemetry tests mock the
hardware so they run on any machine and in CI: `psutil` and `mlx.core.metal` are patched
(e.g. via `monkeypatch`/`unittest.mock`), and chat tests stub the generator. No real model,
GPU, or network is required.

**Unit — metrics collector (mocked hardware):**
- Mock `psutil.cpu_percent`/`virtual_memory` and `mlx.core.metal.*` so `collect_metrics()`
  returns the documented shape (`cpu_pct`, `ram{used,total,pct}`,
  `gpu{active_mem,peak_mem,cache_mem,total_mem}`, `active_model`, `loaded_models`,
  `uptime_s`) without touching real hardware.
- Graceful failure: make `psutil.virtual_memory` raise → assert `ram` fields are `null`,
  a warning is logged, and other fields (cpu/gpu) still populate (no exception).
- Graceful failure: make `mlx.core.metal.get_active_memory` raise / be absent → assert
  `gpu` fields are `null`/`0`, warning logged, snapshot still returned.
- No model loaded at startup → assert `active_model` is `None`, `loaded_models == []`,
  `gpu` counters `0`/`null`.

**Unit — tokens/sec & usage:**
- Divide-by-zero guard: `build_usage()` with `generation_seconds == 0` (or ~0) →
  `tokens_per_second == 0.0`, no `ZeroDivisionError`.
- Empty generation: `completion_tokens == 0` → `total_tokens == prompt_tokens`,
  `tokens_per_second == 0.0`.
- Tokenizer missing: token counters fall back to `0` and a warning is logged; `usage`
  still produced.
- Normal case: `total_tokens == prompt_tokens + completion_tokens` and
  `tokens_per_second == completion_tokens / generation_seconds`.

**Integration — endpoints (TestClient, mocked hardware):**
- `GET /api/system/metrics` → `200` and asserts the full snapshot shape and key types.
- `GET /api/system/metrics` with a sampler patched to raise → still `200` with partial
  data + `null` fields (assert it does NOT return `500`).
- `WS /ws/metrics` (TestClient `websocket_connect`) → receive at least one snapshot of the
  documented shape; close the socket and assert the server-side loop exits cleanly.
- Usage-in-chat: stub the generator/tokenizer and call `/api/chat` (and the final SSE chunk
  of `/v1/chat/completions`) → assert the `usage` object is present with
  `prompt_tokens`, `completion_tokens`, `total_tokens`, `tokens_per_second`,
  `latency_seconds`, and that counts match the stubbed output.

**Manual verification:**
- `curl -s localhost:8000/api/system/metrics | jq` → confirm shape on Apple Silicon.
- Browser/devtools WS check: connect to `ws://localhost:8000/ws/metrics` and confirm a
  snapshot arrives roughly once per second; close the tab and confirm the server logs a
  clean disconnect with no leaked task.
- `curl` a non-streaming `/api/chat` request and confirm the `usage` block is populated.

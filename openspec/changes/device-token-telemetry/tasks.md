## 1. Dependencies & module scaffolding

- [x] 1.1 Add `psutil` to project dependencies (requirements/pyproject) for CPU/RAM sampling
- [x] 1.2 Create `app/telemetry.py` with lazy MLX imports and reuse of `app.helpers.logger`
- [x] 1.3 Record an app start timestamp (for `uptime_s`) accessible to the sampler

## 2. Device usage sampling

- [x] 2.1 Implement `sample_cpu_ram()` using `psutil.cpu_percent` and `psutil.virtual_memory` → `cpu_pct`, `ram{used,total,pct}`
- [x] 2.2 Implement `sample_gpu()` using `mlx.core.metal.get_active_memory/get_peak_memory/get_cache_memory` and `device_info()` → `gpu{active_mem,peak_mem,cache_mem,total_mem}`, returning `null` fields on failure
- [x] 2.3 Implement `collect_metrics()` combining CPU/RAM/GPU + `active_model`, `loaded_models`, `uptime_s`, with single-model fallback when the registry is absent
- [x] 2.4 Guard every sampler so failures log a warning and never raise

## 3. System metrics endpoints

- [x] 3.1 Add `GET /api/system/metrics` in `app/controllers.py` returning `collect_metrics()`
- [x] 3.2 Add `WS /ws/metrics` pushing `collect_metrics()` every ~1.0s via an `asyncio.sleep` loop
- [x] 3.3 Handle `WebSocketDisconnect` cleanly so the push loop exits without leaks

## 4. Inference token metrics

- [x] 4.1 Implement `count_prompt_tokens()` from the tokenized chat prompt (`build_prompt`/tokenizer)
- [x] 4.2 Count `completion_tokens` from the MLX stream/generate output (step count, fallback re-tokenize)
- [x] 4.3 Implement `build_usage()` computing `total_tokens`, `tokens_per_second` (divide-by-zero guarded), `latency_seconds`
- [x] 4.4 Wire generation timing to measure generation wall-clock separately from total latency

## 5. Attach usage to chat responses

- [x] 5.1 Replace the hardcoded zero `usage` in `openai_chat_completion_response` with `build_usage()` output (and `tokens_per_second`/`latency_seconds`)
- [x] 5.2 Include `usage` in `/api/chat` JSON response
- [x] 5.3 Emit `usage` in the final SSE chunk (before `[DONE]`) of `/v1/chat/completions` streaming
- [x] 5.4 Add `usage` to the `/ws/chat` `"done"` event

## 6. Optional persistence

- [x] 6.1 Feature-detect an `app/db.py` `metrics_samples` insert accessor (owned by `sqlite-persistence`)
- [x] 6.2 Best-effort insert `(ts, cpu_pct, ram_used, ram_total, gpu_active_mem, gpu_peak_mem)` from the WS sampling loop
- [x] 6.3 On missing accessor or insert failure, log a warning and continue serving live metrics

## 7. Verification

- [x] 7.1 Verify `GET /api/system/metrics` returns the documented shape on Apple Silicon
- [x] 7.2 Verify `WS /ws/metrics` pushes ~1/sec and stops cleanly on disconnect
- [x] 7.3 Verify `usage` appears in JSON, final SSE chunk, and `/ws/chat` "done" event with consistent values
- [x] 7.4 Run `openspec validate device-token-telemetry --strict`

## 8. Testing & Verification

- [x] 8.1 Set up `pytest` (+ `fastapi.testclient`) with fixtures that mock `psutil` and `mlx.core.metal` so telemetry tests run on any machine / in CI
- [x] 8.2 Unit-test `collect_metrics()` with mocked hardware → asserts full snapshot shape (`cpu_pct`, `ram`, `gpu`, `active_model`, `loaded_models`, `uptime_s`)
- [x] 8.3 Unit-test graceful failure: `psutil` raising → `ram` fields `null` + warning, snapshot still returned (no exception)
- [x] 8.4 Unit-test graceful failure: `mlx.core.metal` raising/absent → `gpu` fields `null`/`0` + warning, snapshot still returned
- [x] 8.5 Unit-test no-model-loaded snapshot → `active_model` `None`, `loaded_models == []`, `gpu` counters `0`/`null`
- [x] 8.6 Unit-test `build_usage()` divide-by-zero guard (`generation_seconds == 0` → `tokens_per_second == 0.0`) and empty generation (`completion_tokens == 0`)
- [x] 8.7 Unit-test usage object: `total_tokens == prompt_tokens + completion_tokens` and tokens/sec math; tokenizer-missing fallback to `0` + warning
- [x] 8.8 Integration-test `GET /api/system/metrics` returns `200` with the documented shape (mocked hardware)
- [x] 8.9 Integration-test `GET /api/system/metrics` with a sampler patched to raise → still `200` with partial/`null` data, NOT `500`
- [x] 8.10 Integration-test `WS /ws/metrics` receives >=1 snapshot of the documented shape and exits cleanly on disconnect
- [x] 8.11 Integration-test usage-in-chat-response with a stubbed generator → asserts `usage` present in `/api/chat` JSON and the final SSE chunk
- [x] 8.12 Manual smoke checklist: `curl /api/system/metrics | jq`, browser WS check for ~1/sec cadence + clean disconnect, `curl /api/chat` for populated `usage`

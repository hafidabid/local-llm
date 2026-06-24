## 1. Registry (config)

- [x] 1.1 Replace single-model constants in `app/config.py` with a declarative `MODELS` array of dicts (`id, repo_id, slug, params, quant, context_length, default, role`)
- [x] 1.2 Seed the registry: keep Llama-3.2-3B-Instruct-4bit as the default chat model, add 1–2 more chat models, and one embedding-role model
- [x] 1.3 Add `MAX_LOADED_MODELS` (default 1) and derive `MODEL_DIR` per model from `models/<slug>/`
- [x] 1.4 Provide registry lookup helpers (by `id`, by `repo_id`, default chat model, embedding model)

## 2. Provisioning & status (helpers)

- [x] 2.1 Generalize `model_exists()` into a per-model integrity check (folder + required files incl. a weight file)
- [x] 2.2 Implement per-model download wrapping `snapshot_download`, catching network/HF errors and logging a WARNING
- [x] 2.3 Update startup loop in `app/main.py` to iterate `MODELS`, download missing, skip+warn on failure, never raise
- [x] 2.4 Implement `compute_status(model)` returning `loaded` | `downloaded` | `available` | `missing`
- [x] 2.5 Add a connectivity/reachability helper used by status and download/select

## 3. Runtime model manager (helpers)

- [x] 3.1 Implement an in-memory model manager: LRU map of `id -> (model, tokenizer)` and the active `model_id`
- [x] 3.2 Implement load-on-demand with `MAX_LOADED_MODELS` budget and LRU eviction (unload + best-effort MLX metal cache clear)
- [x] 3.3 Initialize active model to the `default: true` chat model; load lazily
- [x] 3.4 Route `generate_text` / `stream_text` through the active (or requested) model; serialize switching with the existing generation semaphore/lock

## 4. API (models + controllers)

- [x] 4.1 Add Pydantic shapes in `app/models.py` for the registry view, select request, and extended OpenAI model entry
- [x] 4.2 Implement `GET /api/models` (app-native registry view with status + `is_active`)
- [x] 4.3 Implement `POST /api/models/select` `{ model_id }` (load/activate; 409 when missing + offline)
- [x] 4.4 Implement `POST /api/models/{id}/download` (download when online; 409 with warning offline/unreachable)
- [x] 4.5 Extend `GET /v1/models` with `status, repo_id, params, quant, size_bytes, context_length, is_active`
- [x] 4.6 Resolve the `model` field in chat endpoints against the registry; default to the active model when omitted

## 5. Backward compatibility & verification

- [x] 5.1 Confirm `/api/chat`, `/v1/chat/completions` (incl. SSE), and `/ws/chat` still work using the active model
- [x] 5.2 Update `/health` to reflect active model / loaded models without breaking its shape
- [x] 5.3 Manually verify offline startup skips unreachable models with WARNING and starts successfully
- [x] 5.4 Manually verify runtime select/switch and that `GET /api/models` + `GET /v1/models` report correct status

## 6. Testing & Verification

- [x] 6.1 Add `pytest` (with `tests/` package and `conftest.py`) if absent; configure a FastAPI `TestClient` fixture and a `tmp_path`-based fake `models/` directory; mock MLX and `huggingface_hub` so the suite needs no network or real model loads
- [x] 6.2 Unit-test registry validation and lookup helpers: exactly-one-default, plus rejection of empty registry, duplicate `id`s, unknown `role`, missing/multiple defaults, and an embedding model marked default; entries with missing optional fields still parse; lookups by `id`/`repo_id`/default-chat/embedding
- [x] 6.3 Unit-test the integrity check: complete folder passes; missing folder, empty folder, metadata-only (no weight file), and partial download all fail without raising
- [x] 6.4 Unit-test `compute_status` across resident/on-disk/connectivity combinations (connectivity helper monkeypatched), `loaded` precedence over `downloaded`, and graceful fallback on an inaccessible path
- [x] 6.5 Unit-test LRU eviction: load within budget (no eviction), load at budget (evict LRU), re-select refreshes recency, budget < 1 treated as 1, embedding model counts against the budget
- [x] 6.6 Integration-test startup online (mocked `snapshot_download` succeeds → downloads missing, marks downloaded; all-present → no download) and offline (mocked download raises → WARNING per model, skip, startup completes, default reported `missing`, single failure does not abort the loop)
- [x] 6.7 Endpoint-test `GET /api/models` and `GET /v1/models`: computed status/role/metadata, exactly one `is_active`, extended `/v1` fields, empty-registry list valid, `size_bytes` null/0 for not-downloaded
- [x] 6.8 Endpoint-test `POST /api/models/select` and `POST /api/models/{id}/download` happy paths (activate/return active model; no-op on already-active; online download reports updated status; already-downloaded skips re-download)
- [x] 6.9 Endpoint-test chat backward compatibility (`/api/chat`, `/v1/chat/completions` incl. SSE, `/ws/chat`) resolving `model` by `id` and `repo_id` and defaulting to the active model when omitted (generation mocked)
- [x] 6.10 Negative-case tests: select `missing`-offline → 409 + active unchanged, unknown `model_id` → 404, missing body field → 422, embedding-role select → 409; download offline/unreachable → 409, unknown id → 404; chat with unknown/embedding/offline-missing model → client error without crash; corrupt/partial dir treated as not-downloaded; unexpected `snapshot_download` exception caught + skipped without crashing startup
- [x] 6.11 Edge-case tests: empty registry and duplicate ids rejected; missing-optional-field entries still listed; model already loaded re-selected (no reload/evict); eviction when keep-N exceeded; model exceeding memory surfaces an error leaving prior active model intact; concurrent select requests serialized to a single deterministic final active model
- [x] 6.12 Document a manual smoke-test checklist: `uvicorn app.main:app` then `curl` `/api/models`, `/v1/models`, `POST /api/models/select`, `POST /api/models/{id}/download`, and `/api/chat` with and without `model`; verify offline startup completes with WARNING logs and a `missing`-model select returns 409

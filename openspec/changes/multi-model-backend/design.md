## Context

The backend (`app/*`) is a FastAPI + MLX service. Today `app/config.py` hardcodes one model; `app/main.py` calls `ensure_model_downloaded()` then `load_model_once()` on startup; `app/helpers.py` holds a module-level `model`/`tokenizer` pair. A missing download raises and crashes startup. There is no way to expose multiple models or switch at runtime.

This is foundation change #1 of five coordinated changes. The model surface defined here is consumed by `device-token-telemetry` (active/loaded models in `/api/system/metrics`), `document-rag-search` (the embedding-role model), and `react-chat-frontend` (model panel). The contracts below are taken from the shared brief and must not be redesigned here.

Constraints: Mac / Apple Silicon only; lazy `mlx` imports inside functions; logging via `app.helpers.logger`; models live under `models/<slug>/`; downloads via `huggingface_hub.snapshot_download`. The app must be fully usable offline.

## Goals / Non-Goals

**Goals:**
- A declarative `MODELS` registry (array of dicts) replaces the single-model constants.
- Startup downloads missing models; offline / unreachable models are skipped with a WARNING and never crash startup.
- Each model exposes a computed `status` (`loaded` | `downloaded` | `available` | `missing`).
- Runtime select / load / switch of the active model, with a memory budget keeping at most N models loaded (default 1).
- New model API and an extended `/v1/models`, with existing chat endpoints backward compatible.

**Non-Goals:**
- Persisting the active model selection to SQLite (the `active_model_id` setting key is owned by `sqlite-persistence`; this change keeps the selection in process memory and will read the persisted value later).
- Actually performing embeddings or RAG (owned by `document-rag-search`); here the embedding model is only registered, provisioned, and selectable.
- Telemetry endpoints (`/api/system/metrics`, `/ws/metrics`) — owned by `device-token-telemetry`.
- Concurrent multi-model inference / quantization conversion / fine-tuning.

## Decisions

### Registry data shape (array of dicts in config)
`app/config.py` exposes `MODELS: list[dict]`, each entry:
`{ id, repo_id, slug, params, quant, context_length, default: bool, role: "chat"|"embedding" }`.
- `id` is the stable app-facing identifier used in API requests (e.g. `local-mlx`); `repo_id` is the Hugging Face source; `slug` is the on-disk folder under `models/<slug>/`.
- Exactly one chat-role entry has `default: true`; it is the initial active model.
- Seed list keeps `mlx-community/Llama-3.2-3B-Instruct-4bit` as default, adds 1–2 chat models (e.g. a Qwen2.5 and a Phi-3.5 MLX 4bit), and one embedding model (e.g. `mlx-community/bge-small-en-v1.5`).
- **Alternative considered:** a SQLite-backed registry. Rejected for this foundation change — config-as-code is simpler, reviewable, and `sqlite-persistence` is a separate later change. Keys remain overridable later via settings.

### How status is computed
Status is derived, not stored, on each query:
- `loaded` — model + tokenizer are resident in memory.
- `downloaded` — `models/<slug>/` exists and passes the integrity check (required files present) but is not loaded.
- `available` — not downloaded locally, but reachable for download (online and repo resolvable). Determined optimistically when connectivity is available; may be reported as `available` without a per-request network probe to keep status cheap.
- `missing` — not downloaded and not reachable (offline or unreachable repo).
- **Integrity check** reuses/extends the existing `model_exists()` approach: folder exists and required files (`config.json`, `tokenizer.json`, plus at least one weight file) are present. A partial/corrupt download counts as not-downloaded.
- **Alternative considered:** caching a status field per model. Rejected — derived status avoids staleness after downloads/loads/unloads.

### Startup download + offline skip/warn
`app/main.py` startup iterates `MODELS`:
1. For each model, if already downloaded (integrity check passes) → mark and continue.
2. Else attempt `snapshot_download`. On success → downloaded.
3. On any network/HF error (offline, timeout, unreachable, gated) → **catch, log a WARNING (`logger.warning`), skip**, and continue to the next model. Startup never raises.
4. After provisioning, lazily load only the default chat model (or defer until first use) so startup stays fast and resilient.
- The download is wrapped so a single failing model cannot abort the loop or crash the app.
- **Alternative considered:** failing fast on the default model. Rejected — the brief mandates the app be fully usable offline; a degraded set of models is acceptable, a crash is not.

### Runtime model load/unload/switch & memory handling
- A small in-memory model manager holds an LRU map of `id -> (model, tokenizer)` plus the current `active_model_id`.
- `MAX_LOADED_MODELS` (default 1) caps resident models; selecting/loading a model beyond the cap unloads the least-recently-used model first (drop references; rely on MLX/Python GC; best-effort `mlx.core.metal` cache clear if available) before loading the new one.
- `select` activates an already-downloaded model, loading it on demand. If the target is `missing` and the app is offline, return `409` (do not crash).
- Embedding-role models can be loaded independently of the active chat model (they do not become the chat "active" model), but still count against the memory budget.
- Loading remains synchronous off the event loop (`asyncio.to_thread`) consistent with existing generation handling.
- **Alternative considered:** keep all models loaded. Rejected — local Mac memory is constrained; default keep-1 matches `MAX_CONCURRENT_GENERATIONS = 1`.

### Backward compatibility with existing /v1 endpoints
- `POST /api/chat`, `POST /v1/chat/completions` (incl. SSE), `WS /ws/chat` keep working. When the request `model` is omitted/empty, the active model is used (today's single-model behavior is the n=1 case).
- A requested `model` is resolved against the registry by `id` (and accepted as `repo_id` for OpenAI-client compatibility); an unknown/unavailable model is a client error rather than a crash.
- `GET /v1/models` keeps its OpenAI list shape and `data` entries, ADDING `status, repo_id, params, quant, size_bytes, context_length, is_active` fields. Existing OpenAI clients that ignore extra fields are unaffected.

## Risks / Trade-offs

- [Reporting `available` without a live probe may be inaccurate] → A later `download`/`select` attempt re-checks reachability and returns `409` with a warning if unreachable; status is advisory, not a guarantee.
- [Unload may not immediately free unified GPU memory] → Best-effort cache clear via `mlx.core.metal` when available; the keep-1 default bounds peak usage; telemetry change will surface real memory.
- [Larger seed registry means more/longer first-run downloads] → Downloads are skippable and lazy-loadable; offline skip ensures startup still completes; embedding model is small.
- [Active selection is in-memory only this change] → Acceptable per Non-Goals; `sqlite-persistence` later supplies the persisted `active_model_id` and this manager will read it on startup.
- [Concurrent select during generation] → Serialized via the existing generation semaphore / manager lock so a switch cannot tear down a model mid-generation.

## Testing & Verification

Testing uses `pytest` with FastAPI's `TestClient` (no real network, no real model loads). MLX and `huggingface_hub` are mocked so the suite runs on any machine and is fully offline by default.

**Unit tests** (pure functions in `app/config.py` / `app/helpers.py`):
- Registry validation: exactly-one-default enforced; empty registry, duplicate `id`s, unknown `role`, no/multiple defaults, and an embedding model marked default all rejected; entries with missing optional fields still parse.
- Registry lookup helpers: by `id`, by `repo_id`, default chat model, embedding model.
- Integrity check: complete folder passes; missing folder, empty folder, metadata-only (no weight file), and partial download all fail without raising.
- `compute_status`: returns `loaded` / `downloaded` / `available` / `missing` for each combination of "resident in memory", "on disk", and "connectivity" (connectivity helper monkeypatched); `loaded` takes precedence over `downloaded`; an inaccessible path falls back rather than raising.
- LRU eviction: loading within budget loads without eviction; loading at budget evicts the least-recently-used; re-selecting a loaded model refreshes recency; a budget below 1 is treated as 1.

**Integration / endpoint tests** (TestClient):
- Startup with network available (mocked `snapshot_download` succeeding) downloads missing models and marks them downloaded; startup with all models present issues no download.
- Startup offline (mocked `snapshot_download` raising a connection error) logs a WARNING per model, skips them, and still starts; a single failing model does not abort the loop; the default model is reported `missing`.
- `GET /api/models` and `GET /v1/models` return the registry with computed status, role, metadata, and exactly one `is_active`; extended `/v1/models` fields present; empty-registry list still valid; `size_bytes` null/0 for not-downloaded.
- `POST /api/models/select`: success activates and returns the active model; selecting the already-active model is a no-op; re-selecting refreshes recency.
- `POST /api/models/{id}/download`: online path downloads and reports updated status; already-downloaded path skips re-download.
- Chat endpoints (`/api/chat`, `/v1/chat/completions` incl. SSE, `/ws/chat`) resolve `model` by `id` and by `repo_id`, default to the active model when omitted, and stay backward compatible (generation mocked).

**Negative-case tests:**
- `POST /api/models/select` for a `missing` model while offline → 409 with warning, active model unchanged; unknown `model_id` → 404; missing body field → 422; embedding-role target → 409.
- `POST /api/models/{id}/download` offline/unreachable → 409 with warning; unknown id → 404.
- Chat with unknown `model` → client error (no crash); chat targeting an embedding-role model → client error; chat to a `missing` model offline → client error.
- Corrupt/partial model directory is treated as not-downloaded and is re-downloaded; an unexpected `snapshot_download` exception is caught, warned, and skipped without crashing startup.

**Edge-case tests:**
- Empty registry and duplicate ids rejected at validation; entries with missing optional fields still listed.
- Model already loaded re-selected (no reload/evict); embedding model counts against the budget and forces eviction when keep-N is exceeded; a model that exceeds memory surfaces an error and leaves the prior active model intact; concurrent select requests are serialized via the manager lock with a single deterministic final active model.

**How offline is simulated:** tests monkeypatch the connectivity helper to report offline and patch `huggingface_hub.snapshot_download` to raise a connection/`HfHubHTTPError`-style error; no test reaches the real network. Online paths patch the same hooks to succeed and write a fake model folder into a `tmp_path` `models/` directory.

**Manual verification (smoke test):** run `uvicorn app.main:app`, then
`curl localhost:8000/api/models`, `curl localhost:8000/v1/models`,
`curl -X POST localhost:8000/api/models/select -d '{"model_id":"..."}' -H 'Content-Type: application/json'`,
`curl -X POST localhost:8000/api/models/<id>/download`, and a `POST /api/chat` with and without a `model` field; disable networking and confirm startup still completes with WARNING logs and that selecting a `missing` model returns 409.

## Cross-change contracts

Per the shared brief (`scratchpad/shared-brief.md`), this change **owns** the Models API contract:
`GET /v1/models` (extended), `GET /api/models`, `POST /api/models/select`, `POST /api/models/{id}/download`, the `MODELS` registry entry shape, and the `status` enum. Downstream consumers: `device-token-telemetry` (active/loaded models), `document-rag-search` (embedding-role model + `embedding_model_id` setting), `react-chat-frontend` (model panel). The `active_model_id` settings key is owned by `sqlite-persistence`; this change keeps the active selection in memory until that store exists. Dependency order: this is foundation change #1; #2 `sqlite-persistence` follows.

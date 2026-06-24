## Why

The backend currently hardcodes a single MLX model (`mlx-community/Llama-3.2-3B-Instruct-4bit`) in `app/config.py`, downloaded and loaded once on startup. Users cannot offer alternative chat models, add an embedding model for RAG, or switch models at runtime, and a download failure (offline / unreachable repo) crashes startup. The platform needs a declarative registry of multiple models, resilient provisioning, and runtime selection so the rest of the platform (telemetry, RAG, frontend) can build on a stable model contract.

## What Changes

- Replace the single `MODEL_REPO_ID` / `MODEL_DIR` constants with a declarative `MODELS` registry (array of dicts) in config, each entry carrying `id, repo_id, slug, params, quant, context_length, default, role`.
- Seed the registry with the current Llama 3.2 3B as the default chat model, 1–2 additional chat models, and one embedding model (for downstream RAG).
- On startup, iterate the registry and download any missing model. **BREAKING (behavioral):** if offline or a model is unreachable, SKIP it and log a WARNING — startup never fails.
- Compute and expose a per-model `status`: `loaded` | `downloaded` | `available` | `missing`.
- Load the default model lazily; allow selecting / loading / switching the active model at runtime, keeping at most N models resident in memory (default 1) by unloading the least-recently-used.
- Add API: `GET /api/models`, `POST /api/models/select`, `POST /api/models/{id}/download`; extend `GET /v1/models` with status/metadata fields; route chat requests through the active model when `model` is omitted.

## Capabilities

### New Capabilities
- `model-registry`: declarative list of models with metadata, a single default chat model, and an embedding-role model.
- `model-provisioning`: startup download of registry models, offline skip-with-warning, integrity/status computation (loaded/downloaded/available/missing).
- `model-runtime`: runtime selection/load/switch of the active model, memory budget (keep N loaded), and the model HTTP API (`/api/models*`, extended `/v1/models`).

### Modified Capabilities
<!-- No existing openspec/specs/ capabilities exist yet; all behavior is introduced as new capabilities. -->

## Impact

- Code: `app/config.py` (registry constants), `app/helpers.py` (multi-model download/load/unload, status), `app/main.py` (startup loop), `app/controllers.py` (new/extended routes), `app/models.py` (model registry / status response shapes).
- APIs: new `/api/models`, `/api/models/select`, `/api/models/{id}/download`; extended `/v1/models`; chat endpoints resolve `model` against the registry.
- Dependencies: continues to use `huggingface_hub.snapshot_download` and `mlx_lm`; no new third-party deps.
- Downstream changes consume the model contract defined here: `device-token-telemetry` (active/loaded models), `document-rag-search` (embedding-role model), `react-chat-frontend` (model panel).

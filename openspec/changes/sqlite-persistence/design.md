## Context

The existing FastAPI backend keeps nothing across requests. Four downstream changes need durable local state: persisted settings (connectivity mode, active model, temperature, search/RAG config), conversation history for the chat UI, document/chunk records for RAG, and optional metrics history. The product is local-first on a single Mac with a single user, so a heavyweight database or migration tooling is unnecessary. This change introduces the smallest persistence layer that satisfies every consumer: one SQLite file accessed through a thin `app/db.py` module, with the full shared schema created on startup.

This change owns the storage contract for the whole platform; the table list and the conversation/settings API surface are fixed by the shared brief (see "Cross-change contracts" below).

## Goals / Non-Goals

**Goals:**
- A single, dependency-free SQLite store at `data/app.db` that is created and schema-bootstrapped automatically on startup.
- A small, importable `app/db.py` accessor: connection helper plus per-entity functions, consistent with the existing module-level-helper style.
- Full ownership of `conversations`, `messages`, and the `settings` key/value store, with HTTP endpoints.
- Automatic message persistence when a chat carries a `conversation_id`.
- Reserve `documents`, `document_chunks`, and `metrics_samples` so other changes can populate them without redefining schema or risking conflicting `CREATE TABLE` statements.

**Non-Goals:**
- No ORM, query builder, or migration framework.
- No vector storage / `sqlite-vec` here — owned by `document-rag-search`.
- No document ingestion, metrics sampling, or search logic (other changes).
- No multi-user, auth, sharding, or remote/networked database.
- No cross-platform DB; Mac single-process is the only target.

## Decisions

### File location & config
`data/app.db` under the repo `BASE_DIR`, exposed as a `DB_PATH` constant in `app/config.py` (override via env if desired). The parent `data/` directory is created on bootstrap with `mkdir(parents=True, exist_ok=True)`, mirroring how `MODEL_DIR`/`LOG_DIR` are handled today.
*Alternative considered:* OS app-data dir — rejected as overkill for a local dev-style app and harder to inspect during review.

### Plain `sqlite3` over an ORM
Use the stdlib `sqlite3` module directly with parameterized SQL. The schema is tiny and stable, the team values matching existing low-dependency style, and raw SQL keeps the layer transparent.
*Alternatives:* SQLAlchemy / SQLModel (extra dependency, migration machinery, more indirection than six small tables justify) — rejected.

### Schema bootstrap strategy
A single `init_db()` runs every `CREATE TABLE IF NOT EXISTS` (plus indexes) idempotently, invoked from the FastAPI `startup` hook in `app/main.py` alongside the existing model hooks. No version table; `IF NOT EXISTS` makes re-runs safe.
*Alternative:* a migrations tool (Alembic) — explicitly out of scope; if the schema ever needs evolving, that is a future change.

### No migration framework — rationale
Single file, single user, schema owned in one place and bootstrapped declaratively. Additive schema changes are made by editing the `CREATE TABLE`/adding new `CREATE TABLE IF NOT EXISTS` statements; destructive changes are rare and can be handled by a one-off script. The cost of a migration framework outweighs its benefit at this scale.

### Connection handling / thread-safety with FastAPI
FastAPI runs sync route handlers and `asyncio.to_thread` work on a threadpool, so connections may be touched from multiple threads. Decision: use a **single module-level connection** opened with `sqlite3.connect(DB_PATH, check_same_thread=False)` and guard all writes (and multi-statement reads) with a module-level `threading.Lock`. Set `PRAGMA journal_mode=WAL` and `PRAGMA foreign_keys=ON` once at open. WAL plus the lock gives safe concurrent access for a single-process app while keeping the accessor simple.
*Alternative:* per-request connection (open/close each call) — simpler isolation but more open/close churn and no shared pragmas; rejected for the single-process case, though the lock + single-connection approach is documented so a future change could swap to per-request without changing the public `app/db.py` function signatures.

### JSON columns
`messages.metadata` and `settings.value` hold JSON. Store as `TEXT` containing `json.dumps(...)`; the accessor serializes on write and `json.loads` on read so callers work with native Python dicts/values. SQLite has no native JSON type; TEXT + stdlib `json` keeps it portable.

### ID generation (UUID)
Primary keys for `conversations`, `messages`, `documents`, `document_chunks` are `TEXT` holding `uuid.uuid4().hex`, generated in `app/db.py` (consistent with the existing `uuid` usage in `app/helpers.py`). `settings` is keyed by its natural `key`; `metrics_samples` id generation is owned by `device-token-telemetry`.

### Reserving documents/chunks/metrics for other changes
`init_db()` creates all six tables so the file is fully shaped from day one and no other change issues conflicting DDL. This change provides **no** populate/query helpers for `documents`, `document_chunks`, or `metrics_samples` — those accessor functions are added by their owning changes. The column definitions here are the canonical contract those changes build against.

### Timestamps
`created_at` / `updated_at` are ISO-8601 UTC strings (`TEXT`), set in the accessor. Text timestamps are human-readable during review and trivially sortable.

## Risks / Trade-offs

- **Single shared connection across threads** → Mitigation: `check_same_thread=False` + a module-level lock around writes and WAL journaling; correct for a single-process app. Documented escape hatch: switch to per-request connections behind the same `app/db.py` API if concurrency grows.
- **No migrations** → Mitigation: schema is small and centralized; additive changes via new `CREATE TABLE IF NOT EXISTS`; a future change can introduce versioning if needed. Risk accepted for current scale.
- **Reserved tables defined here but owned elsewhere** → Mitigation: column shapes are pinned to the shared brief; owning changes only add data/helpers, never redefine DDL. Drift is caught because all DDL lives in one `init_db()`.
- **JSON stored as TEXT (no DB-level validation)** → Mitigation: accessor is the only writer and always round-trips through `json`; invalid JSON cannot be written through the public API.
- **`data/app.db` is local state, not in version control** → Mitigation: created on startup; add to `.gitignore`. Loss of the file loses history but never blocks startup.

## Cross-change contracts

This change OWNS the SQLite storage contract from the shared brief (`scratchpad/shared-brief.md`, "SQLite storage" and the Conversations + Settings API sections):

- Tables `conversations`, `messages`, `documents`, `document_chunks`, `settings`, `metrics_samples` with the exact columns listed in the brief.
- Conversation endpoints: `GET /api/conversations`, `POST /api/conversations {title?, model_id?}`, `GET /api/conversations/{id}` (with messages), `DELETE /api/conversations/{id}`, `PATCH /api/conversations/{id} {title}`; messages persisted automatically when chatting with a `conversation_id`.
- Settings endpoints: `GET /api/settings`, `PUT /api/settings {key: value, ...}`; key names (`connectivity_mode`, `active_model_id`, `default_temperature`, `search_provider`, `search_api_keys`, `mcp_servers`, `rag_enabled`, `embedding_model_id`) are DEFINED by `document-rag-search`, `multi-model-backend`, and `react-chat-frontend` — this change only provides the untyped key/value store.

Dependency ordering: this is foundation change #2. It depends on nothing but is consumed by `device-token-telemetry` (`metrics_samples`), `document-rag-search` (`documents`/`document_chunks`/settings keys), and `react-chat-frontend` (conversations/settings). It should land before those.

## Testing & Verification

Tests use `pytest` plus FastAPI's `TestClient` (httpx) and target the `app/db.py` accessor and the conversation/settings routes. The store is dependency-free, so tests stay fast and hermetic.

### Fixtures & isolation
- A `db_path` fixture builds a throwaway database under pytest's `tmp_path` (e.g. `tmp_path / "app.db"`), and a `db` fixture points `app.config.DB_PATH` (via monkeypatch/env override) at it and calls `init_db()` so each test starts from a fresh, fully-bootstrapped schema.
- For accessor unit tests an in-memory database (`sqlite3.connect(":memory:")`) or a per-test `tmp_path` file is used; the module-level connection is reset between tests (close + reopen) so state does not leak across tests.
- An `app_client` fixture wires the `tmp_path` db into the app and yields a `TestClient`, triggering the startup hook so `init_db()` runs exactly as in production.

### Unit tests (accessor functions against a temp/in-memory db)
- `init_db()`: after running, all six tables (`conversations`, `messages`, `documents`, `document_chunks`, `settings`, `metrics_samples`) and the expected indexes exist (assert via `sqlite_master`).
- Conversation accessors: `create_conversation` (with/without title/model_id, generated UUID id, timestamps), `list_conversations` (empty, recency ordering after updates), `get_conversation` (existing with messages, zero-message, missing → `None`), `rename_conversation` (refreshes `updated_at`, missing → `None`), `delete_conversation` (cascades to messages, returns existence flag, missing → falsey).
- `add_message`: links to conversation, refreshes parent `updated_at`, stores `token_count`/`metadata`, returns generated id; writing to a nonexistent `conversation_id` creates no rows / no phantom conversation.
- Settings accessors: `get_all_settings` (empty → `{}`), `set_settings` (insert, overwrite/upsert, partial update leaves other keys untouched), JSON round-trip of nested/unicode values.
- JSON & ids: `messages.metadata` / `settings.value` round-trip equal Python values; NULL JSON reads back as `None`; generated ids are unique across many rows; parameterized statements neutralize SQL-injection-shaped input.

### Idempotent-bootstrap test
- Call `init_db()` twice (and a third time after inserting rows); assert it raises nothing, tables are unchanged, and previously inserted data is preserved (re-bootstrap is safe on a populated db).

### Thread-safety / concurrency test
- Spawn many threads (e.g. via `ThreadPoolExecutor`) that each perform a burst of writes (create conversations / add messages) through the shared `check_same_thread=False` connection + module lock; assert the final row counts equal the total writes issued, with no `database is locked` errors and no lost updates. A second variant issues concurrent writes to *different* conversations and asserts no cross-conversation leakage.

### Integration tests (endpoints)
- Conversations: `POST` then `GET /api/conversations` (list reflects creation and recency order); `GET /api/conversations/{id}` returns conversation + ordered messages; `PATCH` renames and refreshes ordering; `DELETE` removes it and a follow-up `GET` returns 404. Negative: `GET`/`PATCH`/`DELETE` on an unknown id → 404; `PATCH` with empty/missing title → 422.
- Settings: `GET /api/settings` (empty → `{}`), `PUT` to insert, overwrite, and partially update; assert untouched keys persist; malformed body (non-object) → 422; `{}` is a successful no-op.
- Message persistence during chat: a chat carrying a valid `conversation_id` stores user + assistant messages and refreshes `updated_at`; chat without `conversation_id` persists nothing; chat with an unknown `conversation_id` persists nothing.

### Edge tests
- Unicode/emoji in conversation titles, message content, and settings values round-trip byte-for-byte.
- Empty conversation list and zero-message conversation return empty lists, not errors.
- Very long content (tens of thousands of characters) stored and returned intact.
- Settings overwrite of an existing key returns the new value.
- Large number of messages returned in correct `created_at` order.

### Durability assertion (reopen db)
- Write conversations/messages/settings through the accessor, close the module connection, reopen a fresh `sqlite3.connect` against the same `tmp_path` file, and read the rows back to prove writes were committed (not left in an open transaction) and survive a WAL checkpoint.

### Manual smoke checklist
- Fresh start with no `data/app.db` creates the file and parent dir; restart preserves data.
- `curl` the conversation CRUD endpoints and `GET/PUT /api/settings`; confirm 404s and partial-update behavior.
- Chat with a real `conversation_id` and confirm both messages appear on `GET /api/conversations/{id}`.

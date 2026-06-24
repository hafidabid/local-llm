## Why

The backend is currently stateless: chats vanish after a request, there is nowhere to keep conversation history, user preferences, uploaded documents, or telemetry. Every later change (telemetry history, RAG documents, frontend conversation sidebar, persisted settings) needs a shared, simple local store. This change establishes that foundation with a single SQLite file and no external dependencies.

## What Changes

- Add a small `app/db.py` accessor: a connection helper plus per-entity CRUD functions.
- Store data in a single SQLite file `data/app.db` (path configurable via `app/config.py`), using plain `sqlite3` (no ORM, no migration framework).
- Bootstrap the schema on app startup via `CREATE TABLE IF NOT EXISTS` for all shared tables: `conversations`, `messages`, `documents`, `document_chunks`, `settings`, `metrics_samples`.
- Own and fully populate the `conversations` and `messages` tables plus the `settings` key/value store; **reserve** (create but leave for other changes to populate) `documents`, `document_chunks`, and `metrics_samples`.
- Add conversation CRUD endpoints: `GET/POST /api/conversations`, `GET/DELETE/PATCH /api/conversations/{id}`.
- Persist user and assistant messages automatically when a chat request carries a `conversation_id`.
- Add settings endpoints: `GET /api/settings`, `PUT /api/settings`.

## Capabilities

### New Capabilities
- `data-store`: SQLite database bootstrap, shared schema, the `app/db.py` accessor, connection/thread-safety handling, durability, and the `settings` key/value get/put store.
- `conversation-store`: conversations + messages persistence — CRUD endpoints and automatic message recording during chat.

### Modified Capabilities
<!-- None: no existing specs in openspec/specs/. -->

## Impact

- New code: `app/db.py`; new routes in `app/controllers.py`; startup hook in `app/main.py` to bootstrap schema; new config constant(s) in `app/config.py` (DB path); new Pydantic models in `app/models.py` for conversation/settings request/response shapes.
- New on-disk artifact: `data/app.db` (and its directory), created on first run.
- Dependencies: none new — `sqlite3`, `json`, and `uuid` ship with the Python standard library.
- Cross-change: provides the storage contract consumed by `device-token-telemetry` (`metrics_samples`), `document-rag-search` (`documents`, `document_chunks`, settings keys), and `react-chat-frontend` (conversations, settings).

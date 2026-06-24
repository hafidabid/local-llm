## 1. Config and schema

- [ ] 1.1 Add `DB_PATH` (default `BASE_DIR / "data" / "app.db"`, env-overridable) to `app/config.py`
- [ ] 1.2 Add `data/app.db` (and `data/`) to `.gitignore`
- [ ] 1.3 Define the full schema DDL (`CREATE TABLE IF NOT EXISTS` for `conversations`, `messages`, `documents`, `document_chunks`, `settings`, `metrics_samples`) per the shared brief column lists, including FK columns and useful indexes (e.g. `messages.conversation_id`)

## 2. Database accessor (app/db.py)

- [ ] 2.1 Create `app/db.py` with a module-level connection helper opening `sqlite3.connect(DB_PATH, check_same_thread=False)` and setting `PRAGMA journal_mode=WAL` and `PRAGMA foreign_keys=ON`
- [ ] 2.2 Add a module-level lock and serialize all write operations through it
- [ ] 2.3 Implement `init_db()` that ensures the `data/` dir exists and runs all schema DDL idempotently
- [ ] 2.4 Add JSON serialize/deserialize helpers for `messages.metadata` and `settings.value`
- [ ] 2.5 Add UUID id generation helper for conversation/message ids

## 3. Conversation and message accessor functions

- [ ] 3.1 `create_conversation(title=None, model_id=None)` -> record with generated id and timestamps
- [ ] 3.2 `list_conversations()` -> list ordered by `updated_at` desc
- [ ] 3.3 `get_conversation(id)` -> conversation with its messages ordered `created_at` asc, or None
- [ ] 3.4 `rename_conversation(id, title)` -> updated record (refresh `updated_at`), or None
- [ ] 3.5 `delete_conversation(id)` -> removes conversation and its messages, returns whether it existed
- [ ] 3.6 `add_message(conversation_id, role, content, token_count=None, metadata=None)` and `updated_at` refresh on the parent conversation

## 4. Settings accessor functions

- [ ] 4.1 `get_all_settings()` -> dict of key -> parsed JSON value
- [ ] 4.2 `set_settings(mapping)` -> upsert each key/value pair (JSON-serialized), leaving other keys untouched

## 5. Pydantic models (app/models.py)

- [ ] 5.1 Add request/response models for conversation create/patch and message shape
- [ ] 5.2 Add request/response shapes for settings get/put (free-form key/value object)
- [ ] 5.3 Add optional `conversation_id` to the chat request model(s)

## 6. Routes (app/controllers.py)

- [ ] 6.1 `GET /api/conversations` and `POST /api/conversations`
- [ ] 6.2 `GET /api/conversations/{id}` (with messages, 404 if missing)
- [ ] 6.3 `PATCH /api/conversations/{id}` (rename, 404 if missing) and `DELETE /api/conversations/{id}` (404 if missing)
- [ ] 6.4 `GET /api/settings` and `PUT /api/settings`
- [ ] 6.5 In the chat handler(s), when `conversation_id` is present persist the user and assistant messages and refresh `updated_at`; no-op when absent

## 7. Startup wiring

- [ ] 7.1 Call `init_db()` from the FastAPI `startup` hook in `app/main.py` alongside existing model hooks

## 8. Verification

- [ ] 8.1 Verify a fresh start creates `data/app.db` with all six tables and re-start preserves data
- [ ] 8.2 Verify conversation CRUD endpoints and settings get/put behave per the specs (including 404s and partial settings updates)
- [ ] 8.3 Verify chatting with a `conversation_id` persists user+assistant messages and they appear on conversation fetch
- [ ] 8.4 Run `openspec validate sqlite-persistence --strict`

## 9. Testing & Verification

- [ ] 9.1 Add `pytest` (and `httpx`/`fastapi.testclient`) test setup; create `tests/` with a conftest
- [ ] 9.2 Add a `db` fixture that points `DB_PATH` at a `tmp_path` file, runs `init_db()`, and resets the module connection between tests; add an `app_client` `TestClient` fixture that triggers the startup hook
- [ ] 9.3 Unit-test each conversation/message accessor (`create_conversation`, `list_conversations`, `get_conversation`, `rename_conversation`, `delete_conversation`, `add_message`) including missing-id → `None`/falsey and cascade delete
- [ ] 9.4 Unit-test settings accessors (`get_all_settings` empty → `{}`, `set_settings` insert/overwrite/partial-update) and JSON/id helpers (round-trip, NULL → `None`, unique ids)
- [ ] 9.5 Idempotent-bootstrap test: run `init_db()` multiple times (including after inserting rows) and assert no error, tables unchanged, data preserved
- [ ] 9.6 Concurrency test: many threads write through the shared connection + lock; assert final row counts match writes issued with no `database is locked` errors or lost updates, and no cross-conversation leakage
- [ ] 9.7 Endpoint CRUD tests: conversations create/list/get/rename/delete plus 404s on unknown id and 422 on empty/missing title
- [ ] 9.8 Endpoint settings tests: `GET` empty → `{}`, `PUT` insert/overwrite/partial-update preserves untouched keys, malformed body → 422, `{}` no-op
- [ ] 9.9 Message-persistence-during-chat tests: valid `conversation_id` persists user+assistant and refreshes `updated_at`; no/unknown `conversation_id` persists nothing
- [ ] 9.10 Edge tests: unicode/emoji round-trip (titles, content, settings), zero-message conversation, very long content, settings overwrite, many-message ordering
- [ ] 9.11 Durability test: write rows, close and reopen a fresh connection against the same `tmp_path` db, and assert rows read back intact (committed, survive WAL)
- [ ] 9.12 Manual smoke checklist: fresh start creates `data/app.db` + dir, restart preserves data, `curl` CRUD + settings endpoints, chat with a `conversation_id` shows both messages on fetch

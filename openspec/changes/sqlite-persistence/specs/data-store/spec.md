## ADDED Requirements

### Requirement: Database file and directory bootstrap
The system SHALL persist application data in a single SQLite database file located at a configurable path (default `data/app.db` under the project base directory). On startup the system SHALL ensure the database file's parent directory exists, creating it if missing, and SHALL NOT fail startup if the file does not yet exist.

#### Scenario: First startup creates the database
- **WHEN** the application starts and no database file exists at the configured path
- **THEN** the parent directory is created if missing and a new SQLite database file is created at that path

#### Scenario: Restart reuses the existing database
- **WHEN** the application starts and a database file already exists at the configured path
- **THEN** the existing file is reused and its data is preserved

#### Scenario: Unwritable database location surfaces a clear error
- **WHEN** the configured database path's parent directory cannot be created or written (e.g. a read-only or permission-denied location)
- **THEN** bootstrap raises a clear error identifying the path and the permission problem rather than silently producing a half-initialized store

### Requirement: Schema bootstrap on startup
On startup the system SHALL create all shared tables idempotently using `CREATE TABLE IF NOT EXISTS`, without an ORM or migration framework. The created tables SHALL be `conversations`, `messages`, `documents`, `document_chunks`, `settings`, and `metrics_samples`, with the columns defined in the shared storage contract.

#### Scenario: Tables created on a fresh database
- **WHEN** the schema bootstrap runs against a database with no tables
- **THEN** the `conversations`, `messages`, `documents`, `document_chunks`, `settings`, and `metrics_samples` tables exist afterward

#### Scenario: Bootstrap is idempotent
- **WHEN** the schema bootstrap runs again against a database that already has the tables
- **THEN** it completes without error and existing tables and data are left unchanged

#### Scenario: Reserved tables defined but not populated by this change
- **WHEN** the schema bootstrap completes
- **THEN** `documents`, `document_chunks`, and `metrics_samples` exist with their contracted columns and are left empty for other changes to populate

### Requirement: Database accessor module
The system SHALL provide an `app/db.py` accessor module exposing a connection helper and per-entity functions. All SQL SHALL use parameterized statements. The connection SHALL be usable from FastAPI's threadpool, opened with `check_same_thread=False`, and concurrent writes SHALL be serialized with a lock so multiple threads can use the store safely within a single process.

#### Scenario: Accessor used from a worker thread
- **WHEN** a request handler running on the threadpool calls an `app/db.py` function
- **THEN** the call completes without a SQLite cross-thread error and returns the expected result

#### Scenario: Concurrent writes are serialized
- **WHEN** two write operations are issued at the same time
- **THEN** the writes are applied one at a time without corrupting the database

#### Scenario: High-concurrency writes from many threads preserve every row
- **WHEN** many worker threads each issue a burst of writes through the shared connection and lock simultaneously
- **THEN** the final row count equals the total number of writes issued, with no lost updates or `database is locked` failures

#### Scenario: Parameterized statements prevent SQL injection
- **WHEN** a caller supplies a value containing SQL meta-characters (e.g. `'; DROP TABLE conversations;--`) as conversation title or message content
- **THEN** the value is stored literally as data, no SQL is executed from it, and the tables remain intact

### Requirement: JSON column handling
The system SHALL store JSON-valued columns (`messages.metadata`, `settings.value`) as serialized JSON text. The accessor SHALL serialize Python values to JSON on write and parse JSON back to Python values on read, so callers exchange native Python objects.

#### Scenario: Round-trip of a JSON value
- **WHEN** a caller writes a Python dict or list into a JSON column and later reads the same row
- **THEN** the accessor returns an equal Python value

#### Scenario: Null and absent JSON columns read back safely
- **WHEN** a row is written with no metadata/value (NULL JSON column) and later read
- **THEN** the accessor returns `None` rather than raising a JSON parse error

#### Scenario: Malformed JSON stored out-of-band is handled defensively
- **WHEN** a JSON column somehow contains text that is not valid JSON (e.g. written by an external tool)
- **THEN** the accessor does not crash the request; it surfaces the raw text or a clear error instead of an unhandled exception leaking to the caller

#### Scenario: Unicode and emoji survive the JSON round-trip
- **WHEN** a caller writes a JSON value containing unicode and emoji strings
- **THEN** reading the row returns an equal Python value with characters intact

### Requirement: UUID identifier generation
The system SHALL generate string primary keys for entity rows (`conversations`, `messages`) using UUIDs produced within the accessor, so callers are not required to supply ids.

#### Scenario: New row gets a generated id
- **WHEN** a caller creates a new conversation or message without providing an id
- **THEN** the accessor assigns a unique UUID string as the row's primary key and returns it

#### Scenario: Generated ids are unique across many rows
- **WHEN** a large number of conversations and messages are created in quick succession
- **THEN** every generated id is distinct and no primary-key collision occurs

### Requirement: Settings key/value store
The system SHALL own a `settings` key/value store keyed by `key` with a JSON `value`. It SHALL expose `GET /api/settings` returning all settings as a key/value object, and `PUT /api/settings` accepting an object of one or more key/value pairs that are upserted. Keys not present in the request SHALL remain unchanged. The store SHALL accept arbitrary keys without schema changes.

#### Scenario: Read all settings
- **WHEN** a client sends `GET /api/settings`
- **THEN** the response is a JSON object mapping each stored setting key to its JSON value

#### Scenario: Read settings when none are stored
- **WHEN** a client sends `GET /api/settings` and no settings have been written
- **THEN** the response is an empty JSON object rather than an error

#### Scenario: Unknown key is absent rather than erroring
- **WHEN** a client reads settings and an expected key (e.g. `connectivity_mode`) has never been set
- **THEN** the key is simply absent from the returned object and the caller is responsible for its own default; no error is raised

#### Scenario: Upsert a new setting
- **WHEN** a client sends `PUT /api/settings` with `{ "connectivity_mode": "offline" }` and no such key exists
- **THEN** the key is created with that value and a subsequent `GET /api/settings` includes it

#### Scenario: Update an existing setting without affecting others
- **WHEN** a client sends `PUT /api/settings` with `{ "default_temperature": 0.7 }` while other keys are stored
- **THEN** only `default_temperature` is updated and all other settings retain their previous values

#### Scenario: Overwrite an existing key with a new value
- **WHEN** a client sends `PUT /api/settings` with a key that already exists, supplying a different value
- **THEN** the stored value is replaced (upsert) and a subsequent `GET /api/settings` returns the new value, not the old one

#### Scenario: Structured and unicode JSON values are accepted
- **WHEN** a client sends `PUT /api/settings` with a value that is a nested object/array or contains unicode/emoji (e.g. `mcp_servers` list, unicode label)
- **THEN** the value is stored as JSON and round-trips to an equal structure on read

#### Scenario: Malformed request body is rejected
- **WHEN** a client sends `PUT /api/settings` with a body that is not a JSON object of key/value pairs (e.g. a bare array or invalid JSON)
- **THEN** the system responds with an HTTP 422 validation error and no settings are modified

#### Scenario: Empty settings update is a no-op
- **WHEN** a client sends `PUT /api/settings` with an empty object `{}`
- **THEN** no settings change and the request succeeds

### Requirement: Durability of stored data
Data written to the store SHALL be committed and SHALL survive application restarts.

#### Scenario: Data persists across restart
- **WHEN** a value is written to the store and the application is then restarted
- **THEN** reading after restart returns the previously written value

#### Scenario: Committed data survives reopening the same file
- **WHEN** a conversation and messages are written, the connection is closed, and a fresh connection is opened against the same database file
- **THEN** the previously written rows are read back intact, confirming writes were committed rather than left in an uncommitted transaction

#### Scenario: WAL contents are visible after a clean reopen
- **WHEN** writes are made under WAL journaling and the store is reopened (with any WAL checkpoint applied)
- **THEN** all committed rows are present and no data is lost between the WAL and the main database file

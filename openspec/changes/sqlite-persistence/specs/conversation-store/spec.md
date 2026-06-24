## ADDED Requirements

### Requirement: List conversations
The system SHALL expose `GET /api/conversations` returning all stored conversations as a list, ordered most-recently-updated first. Each conversation entry SHALL include `id`, `title`, `model_id`, `created_at`, and `updated_at`.

#### Scenario: List with existing conversations
- **WHEN** a client sends `GET /api/conversations` and conversations exist
- **THEN** the response is a list of conversation records ordered by `updated_at` descending

#### Scenario: List when empty
- **WHEN** a client sends `GET /api/conversations` and no conversations exist
- **THEN** the response is an empty list

#### Scenario: Large number of conversations ordered by recency
- **WHEN** many conversations exist and several are updated after creation, then a client sends `GET /api/conversations`
- **THEN** the most-recently-updated conversation appears first and the full set is returned ordered by `updated_at` descending

### Requirement: Create conversation
The system SHALL expose `POST /api/conversations` accepting an optional `title` and optional `model_id`. It SHALL create a new conversation with a generated UUID id and `created_at`/`updated_at` timestamps, and return the created record.

#### Scenario: Create with title and model
- **WHEN** a client sends `POST /api/conversations` with `{ "title": "Trip planning", "model_id": "local-mlx" }`
- **THEN** a new conversation is stored with a generated id and the response contains that id, title, model_id, and timestamps

#### Scenario: Create with no body fields
- **WHEN** a client sends `POST /api/conversations` with an empty or partial body
- **THEN** a conversation is still created with a generated id and null/default title and model_id

#### Scenario: Create with a very long title
- **WHEN** a client sends `POST /api/conversations` with a title thousands of characters long
- **THEN** the conversation is created and the full title is stored and returned without truncation

#### Scenario: Create with unicode and emoji title
- **WHEN** a client sends `POST /api/conversations` with a title containing unicode and emoji (e.g. `"旅行 🚀 plan"`)
- **THEN** the conversation is created and the title round-trips byte-for-byte on a subsequent fetch

### Requirement: Get conversation with messages
The system SHALL expose `GET /api/conversations/{id}` returning the conversation record together with its messages ordered by `created_at` ascending. Each message SHALL include `id`, `role`, `content`, `token_count`, `created_at`, and `metadata`. The system SHALL return 404 when the conversation does not exist.

#### Scenario: Fetch an existing conversation
- **WHEN** a client sends `GET /api/conversations/{id}` for an existing conversation
- **THEN** the response contains the conversation fields and a `messages` list ordered oldest-first

#### Scenario: Fetch a missing conversation
- **WHEN** a client sends `GET /api/conversations/{id}` for an id that does not exist
- **THEN** the system responds with HTTP 404

#### Scenario: Fetch a conversation with zero messages
- **WHEN** a client sends `GET /api/conversations/{id}` for a conversation that has no messages
- **THEN** the response contains the conversation fields and an empty `messages` list

#### Scenario: Fetch a conversation with many messages in order
- **WHEN** a conversation has a large number of persisted messages and a client sends `GET /api/conversations/{id}`
- **THEN** all messages are returned ordered by `created_at` ascending with no gaps or reordering

### Requirement: Rename conversation
The system SHALL expose `PATCH /api/conversations/{id}` accepting `{ title }`, updating the conversation's title and refreshing its `updated_at`, and returning the updated record. The system SHALL return 404 when the conversation does not exist.

#### Scenario: Rename an existing conversation
- **WHEN** a client sends `PATCH /api/conversations/{id}` with `{ "title": "Renamed" }`
- **THEN** the conversation's title becomes "Renamed", its `updated_at` is refreshed, and the updated record is returned

#### Scenario: Rename a missing conversation
- **WHEN** a client sends `PATCH /api/conversations/{id}` for an id that does not exist
- **THEN** the system responds with HTTP 404

#### Scenario: Rename with an empty or missing title
- **WHEN** a client sends `PATCH /api/conversations/{id}` with an empty/blank title or a body missing the `title` field
- **THEN** the system rejects the request with an HTTP 422 validation error and the stored title is unchanged

#### Scenario: Rename with unicode title refreshes ordering
- **WHEN** a client sends `PATCH /api/conversations/{id}` with a unicode/emoji title for an older conversation
- **THEN** the title is updated, `updated_at` is refreshed, and the conversation moves to the front of the recency-ordered list

### Requirement: Delete conversation
The system SHALL expose `DELETE /api/conversations/{id}`, removing the conversation and all of its messages. The system SHALL return 404 when the conversation does not exist.

#### Scenario: Delete an existing conversation
- **WHEN** a client sends `DELETE /api/conversations/{id}` for an existing conversation
- **THEN** the conversation and all its messages are removed and a subsequent `GET /api/conversations/{id}` returns 404

#### Scenario: Delete a missing conversation
- **WHEN** a client sends `DELETE /api/conversations/{id}` for an id that does not exist
- **THEN** the system responds with HTTP 404

#### Scenario: Deleting cascades to messages and does not affect others
- **WHEN** a client deletes a conversation that has messages while other conversations also exist
- **THEN** that conversation's message rows are all removed and the other conversations and their messages remain intact

### Requirement: Automatic message persistence during chat
When a chat request carries a `conversation_id` referencing an existing conversation, the system SHALL persist the incoming user message and the generated assistant message to the `messages` table linked to that conversation, and SHALL refresh the conversation's `updated_at`. When no `conversation_id` is provided, chat behavior SHALL be unchanged and nothing is persisted.

#### Scenario: Chat with a conversation id persists both messages
- **WHEN** a chat request includes a `conversation_id` for an existing conversation and a response is generated
- **THEN** the user message and the assistant message are stored as `messages` for that conversation and the conversation's `updated_at` is refreshed

#### Scenario: Chat without a conversation id persists nothing
- **WHEN** a chat request omits `conversation_id`
- **THEN** the response is produced as before and no message rows are created

#### Scenario: Persisted messages are returned on fetch
- **WHEN** messages have been persisted for a conversation and a client sends `GET /api/conversations/{id}`
- **THEN** the stored user and assistant messages appear in the `messages` list in creation order

#### Scenario: Chat referencing a nonexistent conversation id persists nothing
- **WHEN** a chat request carries a `conversation_id` that does not reference any existing conversation
- **THEN** no message rows are created for that id and no phantom conversation is implicitly created, while the chat response itself is still produced

#### Scenario: Very long message content is stored intact
- **WHEN** a chat persists a user or assistant message whose content is extremely long (tens of thousands of characters)
- **THEN** the full content is stored and returned unchanged on a subsequent conversation fetch

#### Scenario: Unicode and emoji message content round-trips
- **WHEN** a chat persists message content containing unicode and emoji
- **THEN** the content is stored and returned byte-for-byte identical on fetch

#### Scenario: Concurrent chats persist to their own conversations safely
- **WHEN** multiple chat requests with different `conversation_id` values persist messages at the same time over the shared connection and lock
- **THEN** every message is written without loss or cross-conversation leakage and each conversation's `updated_at` is refreshed

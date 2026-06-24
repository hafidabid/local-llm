## ADDED Requirements

### Requirement: Streaming chat
The system SHALL stream assistant responses token-by-token over `WS /ws/chat`, rendering tokens as they arrive, and SHALL fall back to SSE via `POST /v1/chat/completions` with `stream:true` when the WebSocket is unavailable.

#### Scenario: User sends a message and sees streaming tokens
- **WHEN** a user submits a chat message
- **THEN** the system shows the user message immediately and appends assistant tokens to the response bubble as they stream in over `WS /ws/chat`

#### Scenario: Stream completes with usage
- **WHEN** the chat stream emits its "done" event
- **THEN** the system marks the assistant message complete and records the returned `usage` (tokens, tokens/sec, latency) for display

#### Scenario: WebSocket unavailable falls back to SSE
- **WHEN** the WebSocket connection cannot be established
- **THEN** the system streams the response via `POST /v1/chat/completions` with `stream:true` and renders tokens from the SSE chunks

#### Scenario: Stream error surfaces to the user
- **WHEN** the chat stream emits an "error" event
- **THEN** the system displays a non-blocking error on the affected message and allows the user to retry

#### Scenario: Backend unreachable when sending
- **WHEN** a user submits a message and neither the WebSocket nor the SSE fallback can reach the backend
- **THEN** the system shows an error toast with a retry affordance on the message rather than a blank screen, and re-enables the input

#### Scenario: WebSocket disconnects mid-stream
- **WHEN** the `WS /ws/chat` connection drops while tokens are still streaming
- **THEN** the system keeps the partial response already rendered and either reconnects to continue or surfaces a non-blocking "connection lost" state with a retry control

#### Scenario: User switches conversations mid-stream
- **WHEN** a user selects a different conversation while a response is still streaming
- **THEN** the system detaches the in-progress stream from the view, renders the selected conversation's history, and does not append further tokens to the now-hidden conversation

### Requirement: User can cancel an in-progress generation
The system SHALL allow the user to cancel a streaming response while it is being generated.

#### Scenario: User cancels a streaming response
- **WHEN** a user clicks the cancel control during an active stream
- **THEN** the system stops the stream, keeps the partial response already rendered, and re-enables the input

#### Scenario: Very long streaming response stays followable
- **WHEN** an assistant response streams a long output that exceeds the visible message area
- **THEN** the system autoscrolls to follow new tokens while the user is at the bottom, keeps the stop/cancel control reachable, and stops autoscrolling if the user scrolls up to read earlier content

### Requirement: Markdown and code rendering
The system SHALL render assistant messages as sanitized markdown with GitHub-flavored markdown support and syntax-highlighted code blocks, each code block offering a copy-to-clipboard action.

#### Scenario: Assistant returns a fenced code block
- **WHEN** an assistant message contains a fenced code block with a language hint
- **THEN** the system renders the block with syntax highlighting and a copy button

#### Scenario: User copies a code block
- **WHEN** a user clicks the copy control on a code block
- **THEN** the system copies the block's contents to the clipboard and confirms with a brief visual indication

#### Scenario: Markdown is sanitized
- **WHEN** an assistant message contains markdown with embedded HTML
- **THEN** the system renders the markdown with potentially unsafe HTML sanitized out

### Requirement: Conversation sidebar and history
The system SHALL list conversations from `GET /api/conversations` in the sidebar and allow creating, selecting, renaming, and deleting conversations using the conversations endpoints.

#### Scenario: User creates a new conversation
- **WHEN** a user clicks "New chat"
- **THEN** the system creates a conversation via `POST /api/conversations`, selects it, and shows an empty chat ready for input

#### Scenario: User opens an existing conversation
- **WHEN** a user selects a conversation in the sidebar
- **THEN** the system loads its messages from `GET /api/conversations/{id}` and renders the full history in the main area

#### Scenario: User renames a conversation
- **WHEN** a user renames a conversation
- **THEN** the system persists the new title via `PATCH /api/conversations/{id}` and updates the sidebar label

#### Scenario: User deletes a conversation
- **WHEN** a user deletes a conversation and confirms
- **THEN** the system removes it via `DELETE /api/conversations/{id}` and removes it from the sidebar

#### Scenario: No conversations yet shows a friendly empty state
- **WHEN** a user opens the app and `GET /api/conversations` returns an empty list
- **THEN** the sidebar shows a friendly empty state inviting the user to start a new chat rather than a blank panel

#### Scenario: Conversation list fails to load
- **WHEN** `GET /api/conversations` fails or the backend is unreachable
- **THEN** the system surfaces a non-blocking error with a retry affordance and does not leave the sidebar blank

### Requirement: Optimistic message rendering
The system SHALL render the user's submitted message and a pending assistant placeholder optimistically before the server response settles.

#### Scenario: Optimistic user message appears instantly
- **WHEN** a user submits a message
- **THEN** the user message and a streaming assistant placeholder appear immediately without waiting for a round trip

#### Scenario: Empty message submission is prevented
- **WHEN** a user attempts to send while the input is empty or only whitespace
- **THEN** the system prevents submission, keeps the send control disabled, and does not create an optimistic message

#### Scenario: Optimistic message rolls back on failure
- **WHEN** the request backing an optimistically rendered message fails
- **THEN** the system marks the message as failed with a retry affordance and reconciles the view with server truth rather than silently dropping it

### Requirement: Temperature control
The system SHALL provide a temperature control bounded by the backend limits and SHALL send the chosen temperature with chat requests, defaulting to the `default_temperature` setting.

#### Scenario: User adjusts temperature for a request
- **WHEN** a user changes the temperature control and sends a message
- **THEN** the system includes the chosen temperature in the chat request

#### Scenario: Temperature defaults from settings
- **WHEN** a user opens a new conversation
- **THEN** the temperature control initializes to the `default_temperature` from settings

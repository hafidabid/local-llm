## ADDED Requirements

### Requirement: Per-generation usage metrics

The system SHALL compute, for every generation, a `usage` object
`{ prompt_tokens, completion_tokens, total_tokens, tokens_per_second, latency_seconds }`.
`prompt_tokens` MUST be derived from the tokenized prompt and `completion_tokens` from the
generated tokens; `total_tokens` MUST equal their sum. Computation MUST be best-effort and
SHALL NOT raise to the caller; unavailable counts default to `0`.

#### Scenario: Token counts come from the tokenizer and stream

- **WHEN** a generation completes
- **THEN** `prompt_tokens` equals the number of tokens in the tokenized chat prompt
- **AND** `completion_tokens` equals the number of generated tokens
- **AND** `total_tokens` equals `prompt_tokens + completion_tokens`

#### Scenario: Tokenizer counts are unavailable

- **WHEN** token counts cannot be computed (for example the tokenizer is not loaded
  or no model is active)
- **THEN** the affected counts default to `0` and a warning is logged
- **AND** the response is still returned with a `usage` object

#### Scenario: Empty generation produces zero completion tokens

- **WHEN** a generation yields no output tokens (empty completion)
- **THEN** `completion_tokens` is `0` and `total_tokens` equals `prompt_tokens`
- **AND** `tokens_per_second` is `0.0` rather than a divide-by-zero error

### Requirement: Tokens-per-second and latency

The system SHALL report `tokens_per_second` as `completion_tokens` divided by the
generation wall-clock seconds (guarded against divide-by-zero, returning `0.0`), and
`latency_seconds` as the total request wall-clock time.

#### Scenario: Throughput is computed

- **WHEN** a generation produces completion tokens over a measured interval
- **THEN** `tokens_per_second` equals `completion_tokens / generation_seconds`
- **AND** `latency_seconds` is the total request wall-clock duration

#### Scenario: Generation interval is effectively zero

- **WHEN** the measured generation interval is ~0 (extremely fast generation, latency ~0)
- **THEN** `tokens_per_second` is reported as `0.0` without a `ZeroDivisionError`
- **AND** `latency_seconds` is a small non-negative number, never negative

#### Scenario: Very long generation accumulates tokens correctly

- **WHEN** a generation produces a large number of completion tokens over many seconds
- **THEN** `completion_tokens` reflects the full count and `tokens_per_second` stays a
  finite, positive value
- **AND** `latency_seconds` covers the full request duration including prompt processing

### Requirement: Usage in chat responses

Every chat response SHALL include the `usage` object. For non-streaming JSON responses
(`/api/chat` and `/v1/chat/completions`) the `usage` object MUST be present in the body.
For SSE streaming (`/v1/chat/completions` with `stream=true`) the `usage` object MUST be
included in the final chunk before `[DONE]`.

#### Scenario: Non-streaming JSON response

- **WHEN** a client requests a non-streaming chat completion
- **THEN** the JSON body includes `usage` with `prompt_tokens`, `completion_tokens`,
  `total_tokens`, `tokens_per_second`, and `latency_seconds`

#### Scenario: SSE streaming response

- **WHEN** a client requests `/v1/chat/completions` with `stream=true`
- **THEN** the final SSE chunk (before the `[DONE]` sentinel) carries the `usage` object

#### Scenario: Token counting degrades when the model is not loaded

- **WHEN** a chat completion is produced but token counting fails (no model/tokenizer)
- **THEN** the response still includes a `usage` object with the affected counts set to `0`
- **AND** the request succeeds rather than returning a `500`

### Requirement: Usage in WebSocket chat done event

The `/ws/chat` WebSocket `"done"` event SHALL include the same `usage` object as the HTTP
chat responses.

#### Scenario: WebSocket generation completes

- **WHEN** a `/ws/chat` generation finishes
- **THEN** the emitted `"done"` event includes `usage` with `prompt_tokens`,
  `completion_tokens`, `total_tokens`, `tokens_per_second`, and `latency_seconds`

#### Scenario: WebSocket client disconnects mid-generation

- **WHEN** a `/ws/chat` client disconnects before generation finishes
- **THEN** the server stops generating, cleans up the connection, and emits no `"done"`
  event for the closed socket
- **AND** no error propagates that would crash the server or other connections

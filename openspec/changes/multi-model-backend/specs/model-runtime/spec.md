## ADDED Requirements

### Requirement: Active model and runtime selection
The system SHALL track a single active chat model and SHALL allow selecting, loading, and switching the active model at runtime. When the active model is not yet loaded, selecting it SHALL load it on demand.

#### Scenario: Select an available model
- **WHEN** a client selects a downloaded model by its `id`
- **THEN** the system SHALL load that model if needed, make it the active model, and return the active model

#### Scenario: Switch active model
- **WHEN** a different model is selected while another model is active
- **THEN** the system SHALL activate the newly selected model for subsequent chat requests

#### Scenario: Select a missing model while offline
- **WHEN** a client selects a model whose status is `missing` and the application is offline
- **THEN** the system SHALL NOT crash and SHALL respond with HTTP 409 and a warning message

#### Scenario: Select the already-active model
- **WHEN** a client selects the model that is already the active model
- **THEN** the system SHALL return the active model unchanged without reloading or evicting it

#### Scenario: Select an unknown model id
- **WHEN** a client selects a `model_id` that does not match any registry entry
- **THEN** the system SHALL return a client error (HTTP 404) and leave the active model unchanged

#### Scenario: Select a downloaded but not-yet-loaded model
- **WHEN** a client selects a model whose status is `downloaded` but not resident in memory
- **THEN** the system SHALL load it on demand and make it the active model

#### Scenario: Concurrent select requests
- **WHEN** two select requests for different models arrive concurrently
- **THEN** the system SHALL serialize them via the manager lock so model load/unload is not torn down mid-switch
- **AND** the final active model SHALL be exactly one of the two requested models

### Requirement: Memory budget for loaded models
The system SHALL keep at most `MAX_LOADED_MODELS` models resident in memory (default 1). When loading a model would exceed the budget, the system SHALL unload the least-recently-used model before loading the new one.

#### Scenario: Loading within budget
- **WHEN** the number of loaded models is below the budget and a new model is loaded
- **THEN** the new model SHALL be loaded without unloading any existing model

#### Scenario: Loading exceeds budget evicts LRU
- **WHEN** the budget is reached and a new model must be loaded
- **THEN** the system SHALL unload the least-recently-used loaded model before loading the new one

#### Scenario: Re-selecting a loaded model refreshes recency
- **WHEN** a model already resident in memory is selected again
- **THEN** the system SHALL mark it most-recently-used and SHALL NOT evict it on the next load

#### Scenario: Embedding model counts against the budget
- **WHEN** an embedding-role model is loaded while the chat model is loaded and `MAX_LOADED_MODELS` is 1
- **THEN** loading the embedding model SHALL evict the least-recently-used model to stay within the budget

#### Scenario: Model larger than available memory
- **WHEN** loading a downloaded model fails because it exceeds available unified memory
- **THEN** the system SHALL surface an error to the caller, leave the previously active model intact, and SHALL NOT crash the process

#### Scenario: Budget of zero or unset
- **WHEN** `MAX_LOADED_MODELS` is misconfigured to a value below 1
- **THEN** the system SHALL treat the effective budget as at least 1 so the active model can be loaded

### Requirement: Chat requests use the active model
Existing chat endpoints SHALL remain backward compatible: when a chat request omits the `model` field, the system SHALL use the active model; when `model` is provided, the system SHALL resolve it against the registry by `id` (accepting `repo_id` for OpenAI-client compatibility).

#### Scenario: Chat without model field
- **WHEN** a chat request is made with no `model` specified
- **THEN** the system SHALL serve the request using the currently active model

#### Scenario: Chat with explicit model
- **WHEN** a chat request specifies a `model` that resolves to a downloaded registry model
- **THEN** the system SHALL use that model for the request

#### Scenario: Chat resolves model by repo_id
- **WHEN** a chat request specifies a `model` equal to a registry entry's `repo_id` rather than its `id`
- **THEN** the system SHALL resolve it to that registry entry for OpenAI-client compatibility

#### Scenario: Chat targets an embedding-role model
- **WHEN** a chat request specifies a `model` that resolves to an `embedding`-role entry
- **THEN** the system SHALL return a client error indicating the model cannot serve chat, and SHALL NOT crash

#### Scenario: Chat with a known but not-downloaded model offline
- **WHEN** a chat request specifies a registry model whose status is `missing` while offline
- **THEN** the system SHALL return a client error rather than attempting generation or crashing

#### Scenario: Switch active model during in-flight generation
- **WHEN** a select request arrives while a generation is in progress
- **THEN** the switch SHALL be serialized with the generation semaphore so the in-flight request completes on its model before the active model is torn down

### Requirement: List models API
The system SHALL expose `GET /api/models` returning the registry in an app-native shape, each entry including `id`, `repo_id`, `slug`, `params`, `quant`, `context_length`, `role`, `status`, and `is_active`.

#### Scenario: Registry view returned
- **WHEN** a client sends `GET /api/models`
- **THEN** the system SHALL return all registry models with their computed status, role, and metadata, and exactly one chat model flagged `is_active`

#### Scenario: Entry with missing optional metadata listed
- **WHEN** a registry entry omits an optional field such as `params` or `quant` and a client sends `GET /api/models`
- **THEN** that entry SHALL still be returned with the omitted field as `null` (or empty) rather than the request failing

#### Scenario: No active model loaded yet
- **WHEN** a client sends `GET /api/models` before any model has been loaded
- **THEN** the default chat model SHALL be reported as `is_active` and no entry SHALL crash status computation

### Requirement: Select model API
The system SHALL expose `POST /api/models/select` accepting `{ model_id }`, which loads/activates the model and returns the active model. It SHALL return HTTP 409 when the requested model is not downloaded and the application is offline.

#### Scenario: Successful selection
- **WHEN** a client sends `POST /api/models/select` with a `model_id` for a downloaded model
- **THEN** the system SHALL activate it and return the active model

#### Scenario: Selection of missing model offline
- **WHEN** a client sends `POST /api/models/select` for a model whose status is `missing` while offline
- **THEN** the system SHALL return HTTP 409 with a warning and leave the active model unchanged

#### Scenario: Select with unknown model_id
- **WHEN** a client sends `POST /api/models/select` with a `model_id` not in the registry
- **THEN** the system SHALL return HTTP 404 and leave the active model unchanged

#### Scenario: Select request missing model_id
- **WHEN** a client sends `POST /api/models/select` with no `model_id` in the body
- **THEN** the system SHALL return HTTP 422 (validation error) and leave the active model unchanged

#### Scenario: Select an embedding-role model
- **WHEN** a client sends `POST /api/models/select` for an `embedding`-role model
- **THEN** the system SHALL return HTTP 409 indicating the model is not a chat model and leave the active chat model unchanged

### Requirement: Download model API
The system SHALL expose `POST /api/models/{id}/download` that triggers a download of the named model when online. When the application is offline or the source is unreachable, it SHALL return HTTP 409 with a warning rather than failing.

#### Scenario: Trigger download online
- **WHEN** a client sends `POST /api/models/{id}/download` for a not-yet-downloaded model while online
- **THEN** the system SHALL download the model and report its updated status

#### Scenario: Trigger download offline
- **WHEN** a client sends `POST /api/models/{id}/download` while offline or the source is unreachable
- **THEN** the system SHALL return HTTP 409 with a warning and SHALL NOT crash

#### Scenario: Download an unknown model id
- **WHEN** a client sends `POST /api/models/{id}/download` for an `id` not in the registry
- **THEN** the system SHALL return HTTP 404 and SHALL NOT attempt a download

#### Scenario: Download an already-downloaded model
- **WHEN** a client sends `POST /api/models/{id}/download` for a model that already passes the integrity check
- **THEN** the system SHALL report its current `downloaded` (or `loaded`) status without re-downloading

### Requirement: Extended OpenAI models listing
The system SHALL keep `GET /v1/models` in OpenAI list shape and SHALL extend each `data` entry with the fields `status`, `repo_id`, `params`, `quant`, `size_bytes`, `context_length`, and `is_active`. Existing OpenAI-compatible clients that ignore extra fields SHALL remain unaffected.

#### Scenario: Extended fields present
- **WHEN** a client sends `GET /v1/models`
- **THEN** the response SHALL be an OpenAI-shaped list whose entries each include `status`, `repo_id`, `params`, `quant`, `size_bytes`, `context_length`, and `is_active`

#### Scenario: Active model flagged
- **WHEN** the models list is returned
- **THEN** the entry for the currently active chat model SHALL have `is_active` true and all others false

#### Scenario: size_bytes for a not-downloaded model
- **WHEN** a model is not present locally and `GET /v1/models` is requested
- **THEN** its `size_bytes` SHALL be reported as `0` or `null` rather than causing the request to fail

#### Scenario: Empty registry listing
- **WHEN** the registry yields no listable models and `GET /v1/models` is requested
- **THEN** the response SHALL still be a valid OpenAI-shaped list with an empty `data` array

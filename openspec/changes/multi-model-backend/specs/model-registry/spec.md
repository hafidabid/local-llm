## ADDED Requirements

### Requirement: Declarative model registry
The system SHALL define a declarative registry of models as an array of dicts in application config (`MODELS`), replacing the single hardcoded model constants. Each registry entry SHALL include the fields `id`, `repo_id`, `slug`, `params`, `quant`, `context_length`, `default`, and `role`.

#### Scenario: Registry is read at startup
- **WHEN** the application starts
- **THEN** it SHALL read the `MODELS` array from config and treat each entry as a known model identified by its `id`

#### Scenario: Entry carries required metadata
- **WHEN** a registry entry is defined
- **THEN** it SHALL provide `id`, `repo_id`, `slug`, `params`, `quant`, `context_length`, `default`, and `role` for that model

#### Scenario: Empty registry rejected at startup
- **WHEN** the application starts and the `MODELS` array is empty
- **THEN** registry validation SHALL fail with a clear error rather than starting with no known models
- **AND** no model SHALL be treated as active

#### Scenario: Duplicate model ids rejected
- **WHEN** two registry entries declare the same `id`
- **THEN** registry validation SHALL fail with an error naming the duplicate `id`
- **AND** the system SHALL NOT silently use one entry over the other

#### Scenario: Entry with missing optional metadata
- **WHEN** a registry entry omits an optional descriptive field such as `params` or `quant`
- **THEN** the entry SHALL still be treated as a known model identified by its `id`
- **AND** the omitted field SHALL be reported as `null` (or empty) in the API rather than causing an error

### Requirement: Model role classification
Each model entry SHALL declare a `role` of either `chat` or `embedding`, and the registry SHALL include at least one `chat` model and at least one `embedding` model.

#### Scenario: Chat and embedding roles present
- **WHEN** the registry is loaded
- **THEN** at least one entry SHALL have `role` `chat` and at least one entry SHALL have `role` `embedding`

#### Scenario: Embedding model is selectable but not a chat target
- **WHEN** a chat request resolves the active model
- **THEN** only `chat`-role models SHALL be eligible as the active chat model, while `embedding`-role models remain registered and independently loadable

#### Scenario: Selecting an embedding-role model as the chat model
- **WHEN** a client sends `POST /api/models/select` with the `model_id` of an `embedding`-role entry
- **THEN** the system SHALL return a client error (HTTP 409) indicating the model is not a chat model
- **AND** the active chat model SHALL remain unchanged

#### Scenario: Unknown role value rejected
- **WHEN** a registry entry declares a `role` other than `chat` or `embedding`
- **THEN** registry validation SHALL fail with an error naming the invalid role

### Requirement: Single default chat model
Exactly one `chat`-role entry in the registry SHALL be marked `default: true`, and that model SHALL be the initial active model. The seed registry SHALL keep `mlx-community/Llama-3.2-3B-Instruct-4bit` as the default chat model and include one or more additional chat models plus one embedding model.

#### Scenario: Default model becomes active
- **WHEN** the application starts and no other active model has been selected
- **THEN** the model whose entry has `default: true` SHALL be the active model

#### Scenario: Exactly one default
- **WHEN** the registry is validated at startup
- **THEN** there SHALL be exactly one `chat`-role entry with `default: true`

#### Scenario: No default chat model declared
- **WHEN** the registry is validated and no `chat`-role entry is marked `default: true`
- **THEN** registry validation SHALL fail with an error stating a default chat model is required

#### Scenario: Multiple default chat models declared
- **WHEN** the registry is validated and more than one `chat`-role entry is marked `default: true`
- **THEN** registry validation SHALL fail with an error naming the conflicting entries

#### Scenario: Embedding model marked default
- **WHEN** an `embedding`-role entry is marked `default: true`
- **THEN** registry validation SHALL fail because the default model MUST be a `chat`-role model

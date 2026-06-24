## ADDED Requirements

### Requirement: Model list with status
The system SHALL display the available models from the models registry, showing each model's id, status ("loaded" | "downloaded" | "available" | "missing"), parameters, quantization, size, and which model is active.

#### Scenario: User views the model panel
- **WHEN** a user opens the model panel
- **THEN** the system lists models with their status and metadata, and visibly marks the active model

#### Scenario: Model list shows loading skeletons
- **WHEN** the model list is being fetched
- **THEN** the system shows skeleton placeholders until the data arrives

#### Scenario: No models available shows empty state
- **WHEN** the models registry returns an empty list
- **THEN** the system shows a friendly empty state explaining no models are registered rather than a blank panel

#### Scenario: Model list fails to load
- **WHEN** the request for models fails or the backend is unreachable
- **THEN** the system surfaces a non-blocking error with a retry affordance instead of showing a blank model panel

### Requirement: Select and switch the active model
The system SHALL allow the user to select a model as active via `POST /api/models/select`, optimistically reflect the change, and reconcile with the server response.

#### Scenario: User activates a downloaded model
- **WHEN** a user selects a model whose status is "downloaded" or "loaded"
- **THEN** the system calls `POST /api/models/select`, marks that model active, and updates subsequent chat requests to use it

#### Scenario: Selecting a missing model while offline is blocked
- **WHEN** a user selects a model whose files are missing while offline and the backend returns 409
- **THEN** the system keeps the previous active model and surfaces a warning explaining the model must be downloaded first

#### Scenario: Rapid model switching settles on the last selection
- **WHEN** a user selects several models in quick succession
- **THEN** the system reconciles with the server so the active marker reflects the last successful selection without leaving stale optimistic active markers on earlier choices

### Requirement: Trigger model download
The system SHALL allow the user to trigger a model download via `POST /api/models/{id}/download` when online, show download progress or pending status, and surface a warning when offline or unreachable.

#### Scenario: User downloads a missing model
- **WHEN** a user triggers a download for a missing model while online
- **THEN** the system calls `POST /api/models/{id}/download`, shows a pending/in-progress state, and updates the model's status when it completes

#### Scenario: Download blocked while offline
- **WHEN** a user triggers a download while offline and the backend returns 409
- **THEN** the system surfaces a non-blocking warning that downloads require online mode and does not change the model's status

#### Scenario: Download fails after starting
- **WHEN** a triggered download fails (network drops or the backend reports an error)
- **THEN** the system surfaces a non-blocking warning, reverts the pending state, and lets the user retry the download

### Requirement: Live device-usage dashboard
The system SHALL display live CPU, RAM, and GPU/unified-memory usage driven by `WS /ws/metrics`, falling back to polling `GET /api/system/metrics` if the socket drops, and SHALL render recent-trend visualizations.

#### Scenario: Dashboard updates from the metrics socket
- **WHEN** the metrics WebSocket pushes a new metrics sample
- **THEN** the dashboard updates the CPU, RAM, and GPU readings and extends their trend charts

#### Scenario: Metrics socket drop falls back to polling
- **WHEN** the metrics WebSocket disconnects
- **THEN** the system polls `GET /api/system/metrics` to keep the dashboard current and attempts to reconnect the socket

#### Scenario: Metrics WebSocket never available falls back to placeholder or polling
- **WHEN** the metrics WebSocket cannot be established at all and polling also returns no data
- **THEN** the dashboard shows a placeholder/empty state explaining metrics are unavailable rather than rendering broken or blank charts

### Requirement: Token and inference metrics display
The system SHALL display per-response inference metrics — prompt tokens, completion tokens, tokens-per-second, and latency — from the `usage` object returned with chat responses.

#### Scenario: Metrics shown after a chat response completes
- **WHEN** a chat response completes and includes a `usage` object
- **THEN** the dashboard shows tokens-in, tokens-out, tokens-per-second, and latency for that response

#### Scenario: No usage available yet shows a neutral placeholder
- **WHEN** no chat response with a `usage` object has completed yet
- **THEN** the system shows a neutral placeholder for the per-response metrics rather than zeros or broken values

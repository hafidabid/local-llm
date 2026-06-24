## ADDED Requirements

### Requirement: Startup download of registry models
On startup the system SHALL iterate the model registry and download any model that is not present locally, using `huggingface_hub.snapshot_download` into `models/<slug>/`. Models already present SHALL be reused without re-downloading.

#### Scenario: Missing model is downloaded
- **WHEN** a registry model is not present locally and the source repository is reachable
- **THEN** the system SHALL download it into `models/<slug>/` and mark it as downloaded

#### Scenario: Present model is reused
- **WHEN** a registry model already exists locally and passes the integrity check
- **THEN** the system SHALL reuse the local files without re-downloading

#### Scenario: Partially downloaded model is re-downloaded
- **WHEN** a registry model's folder exists but fails the integrity check (a prior download was interrupted)
- **THEN** the system SHALL treat it as not present and attempt to download it again
- **AND** SHALL NOT mark it as downloaded based on the partial folder

#### Scenario: All models already present
- **WHEN** every registry model already exists locally and passes integrity
- **THEN** startup SHALL complete without issuing any download and SHALL mark each model as downloaded

### Requirement: Offline skip with warning never fails startup
If the application is offline or a model's source is unreachable during provisioning, the system SHALL skip that model, log a WARNING, and continue. Startup SHALL NOT fail because a model could not be downloaded.

#### Scenario: Offline during startup
- **WHEN** the application starts with no network connectivity and one or more models are not downloaded
- **THEN** the system SHALL log a WARNING for each unreachable model, skip it, and complete startup successfully

#### Scenario: A single unreachable model does not abort the loop
- **WHEN** one model in the registry fails to download but others succeed
- **THEN** the system SHALL log a WARNING for the failed model and continue downloading the remaining models

#### Scenario: Default model unreachable
- **WHEN** the default chat model cannot be downloaded because it is unreachable
- **THEN** startup SHALL still complete, the default model SHALL be reported with status `missing`, and a WARNING SHALL be logged

#### Scenario: Download raises an unexpected error
- **WHEN** `snapshot_download` raises an unexpected non-network exception for one model during provisioning
- **THEN** the system SHALL catch the exception, log a WARNING naming the model, skip it, and continue
- **AND** startup SHALL NOT raise

#### Scenario: Gated or unauthorized repository
- **WHEN** a model's source repository requires authorization and the download is rejected
- **THEN** the system SHALL log a WARNING, mark the model `missing`, and continue without failing startup

### Requirement: Model integrity check
The system SHALL determine whether a model is fully present locally via an integrity check that verifies the model folder exists and contains the required files (at minimum `config.json` and `tokenizer.json` and at least one weight file). A partial or corrupt download SHALL be treated as not downloaded.

#### Scenario: Complete download passes integrity
- **WHEN** a model folder contains all required files
- **THEN** the integrity check SHALL pass and the model SHALL be eligible for loading

#### Scenario: Partial download fails integrity
- **WHEN** a model folder is missing one or more required files
- **THEN** the integrity check SHALL fail and the model SHALL be treated as not downloaded

#### Scenario: Missing model folder entirely
- **WHEN** no folder exists at `models/<slug>/` for a model
- **THEN** the integrity check SHALL fail without raising and the model SHALL be treated as not downloaded

#### Scenario: Folder present but contains only metadata
- **WHEN** a model folder contains `config.json` and `tokenizer.json` but no weight file
- **THEN** the integrity check SHALL fail because at least one weight file is required

#### Scenario: Empty model folder
- **WHEN** a model folder exists but is empty
- **THEN** the integrity check SHALL fail and the model SHALL be treated as not downloaded

### Requirement: Computed model status
The system SHALL compute a status for each registry model from the set `loaded`, `downloaded`, `available`, `missing`: `loaded` when resident in memory, `downloaded` when present locally and passing integrity but not loaded, `available` when not present locally but reachable for download, and `missing` when not present locally and not reachable.

#### Scenario: Loaded model status
- **WHEN** a model's weights and tokenizer are resident in memory
- **THEN** its status SHALL be `loaded`

#### Scenario: Downloaded but not loaded
- **WHEN** a model passes the integrity check but is not loaded in memory
- **THEN** its status SHALL be `downloaded`

#### Scenario: Reachable but not downloaded
- **WHEN** a model is not present locally and the system has connectivity to download it
- **THEN** its status SHALL be `available`

#### Scenario: Not downloaded and offline
- **WHEN** a model is not present locally and the system is offline or the source is unreachable
- **THEN** its status SHALL be `missing`

#### Scenario: Loaded status takes precedence over downloaded
- **WHEN** a model is both present on disk and resident in memory
- **THEN** its status SHALL be reported as `loaded` rather than `downloaded`

#### Scenario: Status computed without raising on disk error
- **WHEN** the on-disk integrity check cannot be completed because the model path is inaccessible
- **THEN** status computation SHALL NOT raise and SHALL fall back to `missing` or `available` based on connectivity

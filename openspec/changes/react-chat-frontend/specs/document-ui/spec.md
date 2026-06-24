## ADDED Requirements

### Requirement: Drag-and-drop document upload
The system SHALL provide a drag-and-drop upload zone that accepts pdf, docx, pptx, and md files and uploads them via multipart `POST /api/documents`, showing upload progress and processing status.

#### Scenario: User drops a PDF onto the upload zone
- **WHEN** a user drags a PDF file onto the upload zone and drops it
- **THEN** the system uploads it via `POST /api/documents`, shows progress, and displays the returned document with its processing status

#### Scenario: User drops an unsupported file type
- **WHEN** a user drops a file whose type is not pdf, docx, pptx, or md
- **THEN** the system rejects it and shows a non-blocking message listing the supported types

#### Scenario: Processing status resolves after upload
- **WHEN** an uploaded document is still being parsed and indexed
- **THEN** the system shows a "processing" state and polls `GET /api/documents/{id}` until the status becomes ready

#### Scenario: Oversized file is rejected with inline validation
- **WHEN** a user drops a file that exceeds the allowed size limit
- **THEN** the system rejects it before or during upload and shows an inline validation message stating the file is too large, without affecting other documents

#### Scenario: Upload request fails
- **WHEN** an upload to `POST /api/documents` fails or the backend is unreachable
- **THEN** the system surfaces a non-blocking error with a retry affordance and does not leave a phantom document in the list

### Requirement: Document list and delete
The system SHALL list uploaded documents from `GET /api/documents` with filename, type, size, and status, and allow deleting a document via `DELETE /api/documents/{id}`.

#### Scenario: User views the document list
- **WHEN** a user opens the document panel
- **THEN** the system lists documents with filename, type, size, and status, showing skeletons while loading

#### Scenario: User deletes a document
- **WHEN** a user deletes a document and confirms
- **THEN** the system removes it via `DELETE /api/documents/{id}` and removes it from the list

#### Scenario: No documents yet shows a friendly empty state
- **WHEN** `GET /api/documents` returns an empty list
- **THEN** the system shows a friendly empty state prompting the user to upload a document rather than a blank panel

#### Scenario: Document list fails to load
- **WHEN** `GET /api/documents` fails or the backend is unreachable
- **THEN** the system surfaces a non-blocking error with a retry affordance instead of a blank panel

### Requirement: RAG toggle
The system SHALL provide a control to enable retrieval-augmented generation for chat, and when enabled SHALL include `use_rag` (and optionally selected `document_ids`) in chat requests.

#### Scenario: User enables RAG for a chat
- **WHEN** a user enables the RAG toggle and sends a message
- **THEN** the system includes `use_rag: true` (with any selected `document_ids`) in the chat request

#### Scenario: User scopes RAG to specific documents
- **WHEN** a user selects specific documents and enables RAG
- **THEN** the system includes those `document_ids` so retrieval is scoped to them

#### Scenario: RAG enabled with no documents available
- **WHEN** a user enables the RAG toggle while no documents have been uploaded
- **THEN** the system explains that RAG needs at least one document and prompts the user to upload one rather than sending an unusable scoped request

### Requirement: Citations display
The system SHALL display the `citations` returned with a RAG chat response, linking each citation to its source document.

#### Scenario: Assistant response includes citations
- **WHEN** a RAG chat response includes a non-empty `citations` array
- **THEN** the system shows the citations alongside the assistant message, each referencing its source document

#### Scenario: RAG response without citations
- **WHEN** a RAG chat response returns an empty or absent `citations` array
- **THEN** the system renders the assistant message normally without a citations section rather than showing an empty citations block

### Requirement: Search and results
The system SHALL provide a search interface that calls `POST /api/search` over selected sources ("documents" and, when online, "web"), displaying results with title, snippet, score, and citation, and surfacing any returned warnings.

#### Scenario: User searches local documents
- **WHEN** a user searches with the "documents" source selected
- **THEN** the system calls `POST /api/search` and displays the returned results with title, snippet, score, and citation

#### Scenario: Web search degrades while offline
- **WHEN** a user includes the "web" source while offline and the response indicates web search was unavailable
- **THEN** the system shows the available document results and surfaces the returned warning that web search was skipped

#### Scenario: Search returns no results
- **WHEN** a search returns an empty results array
- **THEN** the system shows a friendly "no results" empty state rather than a blank area or an error

#### Scenario: Search request fails
- **WHEN** `POST /api/search` fails or the backend is unreachable
- **THEN** the system surfaces a non-blocking error with a retry affordance and does not clear previously shown results without explanation

#### Scenario: Web source disabled while offline
- **WHEN** the app is in offline mode
- **THEN** the system disables the "web" source control and explains it requires online mode, while keeping document search available

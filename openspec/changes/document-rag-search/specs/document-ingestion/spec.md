## ADDED Requirements

### Requirement: Document upload and persistence
The system SHALL accept document uploads via `POST /api/documents` (multipart),
create a `documents` record (id, filename, mime_type, byte_size, status,
page_count, created_at) using the sqlite-persistence layer, and return the
document record including its current ingestion `status`.

#### Scenario: Upload a supported document
- **WHEN** a client `POST`s a PDF file to `/api/documents` as multipart form data
- **THEN** the system creates a `documents` row, begins ingestion, and returns the
  document record with an `id` and a `status` (e.g. `"processing"` or `"ready"`)

#### Scenario: Reject an unsupported file type
- **WHEN** a client uploads a file whose type is not pdf/docx/pptx/md/plain
- **THEN** the system responds with HTTP 415 and a clear message
- **AND** does NOT crash and does NOT create an indexed document

#### Scenario: Reject an oversized upload
- **WHEN** a client uploads a file larger than the configured maximum byte size
- **THEN** the system rejects it with HTTP 413 and a clear message
- **AND** does NOT crash and does NOT create an indexed document

#### Scenario: Empty file upload
- **WHEN** a client uploads a zero-byte (empty) file of a supported type
- **THEN** ingestion completes without raising, the document `status` is set to
  `"failed"` (or `"partial"`), and a warning that no text was extracted is recorded

#### Scenario: Duplicate upload of the same document
- **WHEN** the same file is uploaded a second time
- **THEN** the system creates a distinct `documents` record with its own `id` and
  ingests it independently, without overwriting or corrupting the first document

### Requirement: Per-format text extraction with graceful degradation
The system SHALL extract text from PDF (via pypdf), DOCX (via python-docx), PPTX
(via python-pptx), and Markdown/plain text, importing each parser lazily. When an
optional parser library is missing or extraction fails, the system SHALL mark the
document `status="failed"` (or `"partial"` if some text was extracted) and record
a warning rather than raising.

#### Scenario: Extract text from each supported format
- **WHEN** a valid pdf, docx, pptx, or md/plain file is ingested
- **THEN** the system extracts its text using the matching parser (pypdf,
  python-docx, python-pptx, or UTF-8 read respectively)
- **AND** stores the extracted text as chunks for that document

#### Scenario: Extract text from a unicode/multilingual document
- **WHEN** a supported document containing non-ASCII or mixed-language text is
  ingested
- **THEN** the system extracts and stores the text without mojibake or encoding
  errors, preserving the unicode characters in the persisted chunks

#### Scenario: Corrupt or password-protected file
- **WHEN** a corrupt or password-protected pdf (or otherwise unparseable supported
  file) is ingested
- **THEN** extraction fails gracefully, the document `status` is set to `"failed"`,
  and a warning describing the parse failure is recorded and logged without raising

#### Scenario: Missing optional parser library
- **WHEN** a docx is uploaded but `python-docx` is not installed
- **THEN** ingestion completes without raising, the document `status` is set to
  `"failed"` (or `"partial"`), and a warning describing the missing library is
  recorded and logged

#### Scenario: PDF with no extractable text layer
- **WHEN** a scanned/image-only PDF (no text layer) is ingested
- **THEN** the system records a warning that no text was extracted and sets
  `status` to `"partial"` or `"failed"` without crashing

### Requirement: Token-based chunking
The system SHALL split extracted text into token-based chunks with overlap and
persist them as `document_chunks` rows (document_id, ordinal, text, token_count),
preserving order via `ordinal` and dropping empty/whitespace-only chunks.

#### Scenario: Chunk a long document
- **WHEN** a document with text longer than one chunk is ingested
- **THEN** the system writes multiple `document_chunks` rows with sequential
  `ordinal` values and overlapping content between consecutive chunks

#### Scenario: Drop empty and whitespace-only chunks
- **WHEN** extracted text contains blank or whitespace-only regions at chunk
  boundaries
- **THEN** the system does NOT persist empty/whitespace-only chunks, and the
  retained chunks keep contiguous sequential `ordinal` values

#### Scenario: Very large document spanning many chunks
- **WHEN** a very large document producing many chunks is ingested
- **THEN** the system produces all chunks within the configured size/overlap
  bounds, each within the chunk token limit, without truncating the document or
  exhausting memory

### Requirement: Ingestion status lifecycle
The system SHALL expose document status through a defined lifecycle (e.g.
`processing` → `ready`, or `partial`/`failed`) and surface it on the document
record so clients can poll ingestion progress.

#### Scenario: Status transitions to ready
- **WHEN** a document finishes extraction, chunking, and indexing successfully
- **THEN** its `status` becomes `"ready"` and its chunk count is retrievable

#### Scenario: Status reflects partial or failed ingestion
- **WHEN** ingestion extracts some but not all text, or extraction fails entirely
- **THEN** the document `status` is set to `"partial"` or `"failed"` respectively
  and the associated warning is surfaced on the document record

### Requirement: Document listing, retrieval, and deletion
The system SHALL provide `GET /api/documents` (list), `GET /api/documents/{id}`
(record including status and chunk count), and `DELETE /api/documents/{id}` which
removes the document, its chunks, and any associated vector/FTS index entries.

#### Scenario: List uploaded documents
- **WHEN** a client calls `GET /api/documents`
- **THEN** the system returns all document records with their statuses

#### Scenario: Get a single document with chunk count
- **WHEN** a client calls `GET /api/documents/{id}` for an existing document
- **THEN** the system returns its record including `status` and the number of chunks

#### Scenario: Delete a document and its index entries
- **WHEN** a client calls `DELETE /api/documents/{id}`
- **THEN** the system removes the document, its `document_chunks`, and any vector
  and FTS index entries, and the document no longer appears in listings

#### Scenario: Delete a nonexistent document
- **WHEN** a client calls `DELETE /api/documents/{id}` for an id that does not exist
- **THEN** the system responds with HTTP 404 and a clear message
- **AND** does NOT crash and makes no changes to existing documents

#### Scenario: Get a nonexistent document
- **WHEN** a client calls `GET /api/documents/{id}` for an id that does not exist
- **THEN** the system responds with HTTP 404 and a clear message without crashing

#### Scenario: List documents on an empty corpus
- **WHEN** a client calls `GET /api/documents` and no documents have been uploaded
- **THEN** the system returns an empty list without error

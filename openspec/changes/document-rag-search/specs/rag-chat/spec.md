## ADDED Requirements

### Requirement: RAG retrieval flag on chat requests
The system SHALL extend chat requests to accept `{ use_rag: bool, document_ids?:
[] }`. When `use_rag` is true, the system SHALL retrieve the most relevant chunks
(optionally filtered to `document_ids`) using the semantic-search capability
(vector search or its FTS5 fallback) before generating a response.

#### Scenario: RAG enabled retrieves context
- **WHEN** a chat request arrives with `use_rag: true`
- **THEN** the system retrieves top_k relevant document chunks and uses them when
  generating the answer

#### Scenario: RAG scoped to specific documents
- **WHEN** a chat request arrives with `use_rag: true` and `document_ids: [a, b]`
- **THEN** retrieval is restricted to chunks belonging to documents `a` and `b`

#### Scenario: RAG disabled
- **WHEN** a chat request arrives with `use_rag` false or omitted
- **THEN** the system generates a response without any retrieval or context
  injection

#### Scenario: RAG retrieval uses the keyword fallback
- **WHEN** `use_rag: true` but vector search is unavailable (no sqlite-vec or no
  embeddings)
- **THEN** the system retrieves chunks via the FTS5 keyword fallback and still
  injects context, adding a warning that keyword retrieval was used

#### Scenario: RAG scoped to nonexistent or empty documents
- **WHEN** `use_rag: true` with `document_ids` that do not exist or have no indexed
  chunks
- **THEN** retrieval yields no chunks, the system answers from the model alone with
  empty `citations`, and includes a warning that no matching context was found

### Requirement: Context injection
The system SHALL inject retrieved chunks into the model prompt as numbered,
attributed sources, truncated to a token budget that protects the model context
window, and SHALL instruct the model to cite sources by their index.

#### Scenario: Retrieved chunks are injected as numbered sources
- **WHEN** chunks are retrieved for a RAG chat request
- **THEN** the system prepends a context block listing each chunk as a numbered
  source (filename + chunk ordinal + text) before the user message

#### Scenario: Context fits the token budget
- **WHEN** retrieved chunks exceed the configured context token budget
- **THEN** the system truncates or drops lowest-ranked chunks so the injected
  context stays within budget

### Requirement: Citations in responses
RAG chat responses SHALL include a `citations: []` array, each entry referencing
`{ index, document_id, filename, chunk_ordinal, snippet, score }` for the chunks
used as context.

#### Scenario: Response includes citations
- **WHEN** a RAG chat request produces an answer using retrieved chunks
- **THEN** the response includes a `citations` array with one entry per source
  chunk, each carrying its document id, filename, chunk ordinal, snippet, and score

#### Scenario: No relevant chunks found
- **WHEN** `use_rag: true` but retrieval returns no chunks (empty corpus or no
  matches)
- **THEN** the system answers from the model alone, returns an empty `citations`
  array, and includes a warning that no document context was available

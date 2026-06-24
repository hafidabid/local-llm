from typing import Any, List, Literal, Optional

from pydantic import BaseModel, Field

from app.config import (
    MAX_ALLOWED_TOKENS,
    MAX_TEMPERATURE,
    MAX_TOKENS,
    MIN_TEMPERATURE,
    TEMPERATURE,
)


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    model: Optional[str] = None
    conversation_id: Optional[str] = None
    use_rag: bool = False
    document_ids: Optional[List[str]] = None
    max_tokens: int = Field(default=MAX_TOKENS, ge=1, le=MAX_ALLOWED_TOKENS)
    temperature: float = Field(
        default=TEMPERATURE,
        ge=MIN_TEMPERATURE,
        le=MAX_TEMPERATURE,
    )


class OpenAIChatCompletionRequest(BaseModel):
    model: Optional[str] = None
    messages: List[ChatMessage]
    conversation_id: Optional[str] = None
    max_tokens: int = Field(default=MAX_TOKENS, ge=1, le=MAX_ALLOWED_TOKENS)
    max_completion_tokens: int | None = Field(
        default=None,
        ge=1,
        le=MAX_ALLOWED_TOKENS,
    )
    temperature: float = Field(
        default=TEMPERATURE,
        ge=MIN_TEMPERATURE,
        le=MAX_TEMPERATURE,
    )
    stream: bool = False

    # Accepted for OpenAI-compatible clients. Unsupported fields are ignored.
    top_p: float | None = None
    n: int | None = None
    stop: str | List[str] | None = None
    presence_penalty: float | None = None
    frequency_penalty: float | None = None
    user: str | None = None


class OpenAIModel(BaseModel):
    id: str
    object: Literal["model"] = "model"
    created: int = 0
    owned_by: str = "local"
    # Extended (non-OpenAI) fields; OpenAI clients ignore unknown fields.
    status: Optional[str] = None
    repo_id: Optional[str] = None
    params: Optional[str] = None
    quant: Optional[str] = None
    size_bytes: Optional[int] = None
    context_length: Optional[int] = None
    is_active: bool = False


class OpenAIModelList(BaseModel):
    object: Literal["list"] = "list"
    data: List[OpenAIModel]


class ModelInfo(BaseModel):
    """App-native registry view of a single model."""

    id: str
    repo_id: str
    slug: str
    role: str
    params: Optional[str] = None
    quant: Optional[str] = None
    context_length: Optional[int] = None
    default: bool = False
    status: str
    is_active: bool = False
    size_bytes: Optional[int] = None


class ModelListResponse(BaseModel):
    models: List[ModelInfo]
    active_model_id: Optional[str] = None
    online: bool


class ModelSelectRequest(BaseModel):
    model_id: str


# ---- Conversations & settings -------------------------------------------

class ConversationCreate(BaseModel):
    title: Optional[str] = None
    model_id: Optional[str] = None


class ConversationRename(BaseModel):
    title: str = Field(min_length=1)


class MessageOut(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    token_count: Optional[int] = None
    created_at: str
    metadata: Optional[Any] = None


class ConversationSummary(BaseModel):
    id: str
    title: Optional[str] = None
    model_id: Optional[str] = None
    created_at: str
    updated_at: str


class ConversationDetail(ConversationSummary):
    messages: List[MessageOut] = []


# ---- Documents & search -------------------------------------------------

class DocumentOut(BaseModel):
    id: str
    filename: str
    mime_type: Optional[str] = None
    byte_size: Optional[int] = None
    status: str
    page_count: Optional[int] = None
    chunk_count: Optional[int] = None
    created_at: str
    warnings: List[str] = []


class SearchRequest(BaseModel):
    query: str
    sources: List[str] = ["documents"]
    top_k: int = Field(default=5, ge=1, le=50)
    document_ids: Optional[List[str]] = None


JsonDict = dict[str, Any]


from typing import Any, List, Literal

from pydantic import BaseModel, Field

from app.config import (
    MAX_ALLOWED_TOKENS,
    MAX_TEMPERATURE,
    MAX_TOKENS,
    MIN_TEMPERATURE,
    MODEL_ID,
    TEMPERATURE,
)


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    max_tokens: int = Field(default=MAX_TOKENS, ge=1, le=MAX_ALLOWED_TOKENS)
    temperature: float = Field(
        default=TEMPERATURE,
        ge=MIN_TEMPERATURE,
        le=MAX_TEMPERATURE,
    )


class OpenAIChatCompletionRequest(BaseModel):
    model: str = MODEL_ID
    messages: List[ChatMessage]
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


class OpenAIModelList(BaseModel):
    object: Literal["list"] = "list"
    data: List[OpenAIModel]


JsonDict = dict[str, Any]

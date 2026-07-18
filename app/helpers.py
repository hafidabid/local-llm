import json
import logging
import time
import uuid
from typing import AsyncIterator, Iterable, List, Optional
import asyncio

from fastapi.responses import StreamingResponse

from app.config import LOG_DIR, TEMPERATURE
from app.models import ChatMessage, JsonDict
from app import model_manager
from app.model_manager import get_manager, get_model, default_chat_model, is_downloaded, is_online


LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    filename=LOG_DIR / "app.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger("Local MLX LLM API")


class ModelResolutionError(Exception):
    """Raised when a requested model cannot be used for chat.

    `kind` maps to an HTTP status: 'not_found' -> 404, 'conflict' -> 409.
    """

    def __init__(self, message: str, kind: str = "conflict"):
        super().__init__(message)
        self.message = message
        self.kind = kind


def is_model_loaded() -> bool:
    return get_manager().get_active() is not None


def active_model_id() -> Optional[str]:
    return get_manager().active_id


def resolve_chat_model(model_ref: Optional[str]) -> dict:
    """Resolve a chat request's `model` field to a registry entry.

    Defaults to the active model (or the registry default) when omitted.
    Raises ModelResolutionError for unknown / embedding-role / unreachable models.
    """
    manager = get_manager()

    if model_ref:
        entry = get_model(model_ref)
        if entry is None:
            raise ModelResolutionError(f"unknown model: {model_ref}", kind="not_found")
    else:
        active = manager.active_id
        entry = get_model(active) if active else default_chat_model()

    if entry["role"] != "chat":
        raise ModelResolutionError(
            f"model {entry['id']} has role {entry['role']!r} and cannot be used for chat",
            kind="conflict",
        )

    try:
        model_manager.ensure_model_within_memory_budget(entry)
    except model_manager.ModelTooLargeError as exc:
        raise ModelResolutionError(str(exc), kind="conflict") from exc

    if not is_downloaded(entry) and not manager.is_loaded(entry["id"]):
        raise ModelResolutionError(
            f"model {entry['id']} is not downloaded", kind="conflict"
        )

    return entry


def _ensure_loaded(entry: dict) -> tuple:
    """Load the requested model and make it active; return (model, tokenizer)."""
    return get_manager().set_active(entry)


def build_prompt(tokenizer, messages: List[ChatMessage]):
    """Convert chat messages into the model's chat prompt format."""
    raw_messages = [{"role": msg.role, "content": msg.content} for msg in messages]
    return tokenizer.apply_chat_template(raw_messages, add_generation_prompt=True)


def build_sampler(temperature: float = TEMPERATURE):
    """MLX uses a sampler callable for temperature control."""
    from mlx_lm.sample_utils import make_sampler

    return make_sampler(temp=temperature)


def generate_text(
    messages: List[ChatMessage],
    max_tokens: int,
    temperature: float,
    model_ref: Optional[str] = None,
) -> str:
    from mlx_lm import generate

    entry = resolve_chat_model(model_ref)
    model, tokenizer = _ensure_loaded(entry)
    prompt = build_prompt(tokenizer, messages)

    return generate(
        model,
        tokenizer,
        prompt,
        max_tokens=max_tokens,
        sampler=build_sampler(temperature),
        verbose=False,
    )


def stream_text(
    messages: List[ChatMessage],
    max_tokens: int,
    temperature: float,
    model_ref: Optional[str] = None,
) -> Iterable[str]:
    from mlx_lm import stream_generate

    entry = resolve_chat_model(model_ref)
    model, tokenizer = _ensure_loaded(entry)
    prompt = build_prompt(tokenizer, messages)

    for response in stream_generate(
        model,
        tokenizer,
        prompt,
        max_tokens=max_tokens,
        sampler=build_sampler(temperature),
    ):
        if response.text:
            yield response.text


def new_chat_completion_id() -> str:
    return f"chatcmpl-local-{uuid.uuid4().hex}"


def openai_chat_completion_response(
    *,
    completion_id: str,
    created: int,
    text: str,
    model_id: str,
    usage: Optional[JsonDict] = None,
) -> JsonDict:
    return {
        "id": completion_id,
        "object": "chat.completion",
        "created": created,
        "model": model_id,
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": text,
                },
                "finish_reason": "stop",
            }
        ],
        "usage": usage or {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        },
    }


def openai_stream_chunk(
    *,
    completion_id: str,
    created: int,
    delta: JsonDict,
    finish_reason: str | None = None,
    model_id: str,
) -> JsonDict:
    return {
        "id": completion_id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model_id,
        "choices": [
            {
                "index": 0,
                "delta": delta,
                "finish_reason": finish_reason,
            }
        ],
    }


def sse_data(payload: JsonDict | str) -> str:
    if isinstance(payload, str):
        data = payload
    else:
        data = json.dumps(payload, ensure_ascii=False)
    return f"data: {data}\n\n"


async def _openai_chat_completion_stream_unlocked(
    *,
    messages: List[ChatMessage],
    max_tokens: int,
    temperature: float,
    model_id: str,
    model_ref: Optional[str] = None,
) -> AsyncIterator[str]:
    completion_id = new_chat_completion_id()
    created = int(time.time())

    yield sse_data(
        openai_stream_chunk(
            completion_id=completion_id,
            created=created,
            model_id=model_id,
            delta={"role": "assistant"},
        )
    )

    token_queue: asyncio.Queue[str | None] = asyncio.Queue()
    loop = asyncio.get_running_loop()

    completion_pieces = 0
    completion_text_parts: List[str] = []
    gen_start = time.time()

    def produce_tokens() -> None:
        try:
            for token in stream_text(messages, max_tokens, temperature, model_ref):
                loop.call_soon_threadsafe(token_queue.put_nowait, token)
        finally:
            loop.call_soon_threadsafe(token_queue.put_nowait, None)

    producer = asyncio.create_task(asyncio.to_thread(produce_tokens))

    try:
        while True:
            token = await token_queue.get()
            if token is None:
                break

            completion_pieces += 1
            completion_text_parts.append(token)
            yield sse_data(
                openai_stream_chunk(
                    completion_id=completion_id,
                    created=created,
                    model_id=model_id,
                    delta={"content": token},
                )
            )
    finally:
        await producer

    gen_seconds = time.time() - gen_start
    final_chunk = openai_stream_chunk(
        completion_id=completion_id,
        created=created,
        model_id=model_id,
        delta={},
        finish_reason="stop",
    )
    final_chunk["usage"] = _stream_usage(
        messages, "".join(completion_text_parts), completion_pieces, gen_seconds
    )
    yield sse_data(final_chunk)
    yield sse_data("[DONE]")


def _stream_usage(messages, completion_text, completion_pieces, gen_seconds) -> JsonDict:
    """Best-effort usage for a streamed completion (counts stream steps)."""
    from app import telemetry

    tok = telemetry.active_tokenizer()
    prompt_text = "\n".join(m.content for m in messages)
    prompt_tokens = telemetry.count_tokens(prompt_text, tok)
    # completion token count: prefer re-tokenization, fall back to stream steps
    completion_tokens = telemetry.count_tokens(completion_text, tok) or completion_pieces
    return telemetry.build_usage(
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        generation_seconds=gen_seconds,
        latency_seconds=gen_seconds,
    )


async def openai_chat_completion_stream(
    *,
    messages: List[ChatMessage],
    max_tokens: int,
    temperature: float,
    model_id: str,
    model_ref: Optional[str] = None,
    semaphore: asyncio.Semaphore | None = None,
) -> AsyncIterator[str]:
    if semaphore is None:
        async for event in _openai_chat_completion_stream_unlocked(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            model_id=model_id,
            model_ref=model_ref,
        ):
            yield event
        return

    async with semaphore:
        async for event in _openai_chat_completion_stream_unlocked(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            model_id=model_id,
            model_ref=model_ref,
        ):
            yield event


def openai_streaming_response(
    *,
    messages: List[ChatMessage],
    max_tokens: int,
    temperature: float,
    model_id: str,
    model_ref: Optional[str] = None,
    semaphore: asyncio.Semaphore | None = None,
) -> StreamingResponse:
    return StreamingResponse(
        openai_chat_completion_stream(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            model_id=model_id,
            model_ref=model_ref,
            semaphore=semaphore,
        ),
        media_type="text/event-stream",
    )

import asyncio
import json
import logging
import time
import uuid
from typing import AsyncIterator, Iterable, List

from fastapi.responses import StreamingResponse
from huggingface_hub import snapshot_download

from app.config import LOG_DIR, MODEL_DIR, MODEL_ID, MODEL_REPO_ID, TEMPERATURE
from app.models import ChatMessage, JsonDict


LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    filename=LOG_DIR / "app.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger("Local MLX LLM API")

model = None
tokenizer = None


def model_exists() -> bool:
    """
    Basic check: model folder exists and has required config files.
    This can be made stricter with weight-file checks later.
    """
    if not MODEL_DIR.exists():
        return False

    expected_files = [
        "config.json",
        "tokenizer.json",
    ]

    return all((MODEL_DIR / file).exists() for file in expected_files)


def ensure_model_downloaded() -> None:
    """
    If model is missing, download it from Hugging Face.
    If model exists, reuse local files.
    """
    MODEL_DIR.parent.mkdir(parents=True, exist_ok=True)

    if model_exists():
        logger.info("Model already exists at %s", MODEL_DIR)
        return

    logger.info("Model missing. Downloading %s to %s", MODEL_REPO_ID, MODEL_DIR)

    snapshot_download(
        repo_id=MODEL_REPO_ID,
        local_dir=str(MODEL_DIR),
        local_dir_use_symlinks=False,
    )

    logger.info("Model downloaded successfully.")


def load_model_once() -> None:
    """
    Load MLX model into memory.
    This should happen once on startup.
    """
    global model, tokenizer

    if model is not None and tokenizer is not None:
        return

    logger.info("Loading model from %s", MODEL_DIR)

    from mlx_lm import load

    model, tokenizer = load(str(MODEL_DIR))

    logger.info("Model loaded successfully.")


def is_model_loaded() -> bool:
    return model is not None and tokenizer is not None


def build_prompt(messages: List[ChatMessage]):
    """
    Convert chat messages into the model's chat prompt format.
    The tokenizer knows the correct chat format for the model.
    """
    if tokenizer is None:
        raise RuntimeError("Model tokenizer is not loaded")

    raw_messages = [
        {"role": msg.role, "content": msg.content}
        for msg in messages
    ]

    return tokenizer.apply_chat_template(
        raw_messages,
        add_generation_prompt=True,
    )


def build_sampler(temperature: float = TEMPERATURE):
    """
    MLX uses a sampler callable for temperature control.
    Temperature 0.0 makes generation deterministic.
    """
    from mlx_lm.sample_utils import make_sampler

    return make_sampler(temp=temperature)


def generate_text(messages: List[ChatMessage], max_tokens: int, temperature: float) -> str:
    from mlx_lm import generate

    prompt = build_prompt(messages)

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
) -> Iterable[str]:
    from mlx_lm import stream_generate

    prompt = build_prompt(messages)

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
    model_id: str = MODEL_ID,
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
        "usage": {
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
    model_id: str = MODEL_ID,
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
    model_id: str = MODEL_ID,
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

    def produce_tokens() -> None:
        try:
            for token in stream_text(messages, max_tokens, temperature):
                loop.call_soon_threadsafe(token_queue.put_nowait, token)
        finally:
            loop.call_soon_threadsafe(token_queue.put_nowait, None)

    producer = asyncio.create_task(asyncio.to_thread(produce_tokens))

    try:
        while True:
            token = await token_queue.get()
            if token is None:
                break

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

    yield sse_data(
        openai_stream_chunk(
            completion_id=completion_id,
            created=created,
            model_id=model_id,
            delta={},
            finish_reason="stop",
        )
    )
    yield sse_data("[DONE]")


async def openai_chat_completion_stream(
    *,
    messages: List[ChatMessage],
    max_tokens: int,
    temperature: float,
    model_id: str = MODEL_ID,
    semaphore: asyncio.Semaphore | None = None,
) -> AsyncIterator[str]:
    if semaphore is None:
        async for event in _openai_chat_completion_stream_unlocked(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            model_id=model_id,
        ):
            yield event
        return

    async with semaphore:
        async for event in _openai_chat_completion_stream_unlocked(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            model_id=model_id,
        ):
            yield event


def openai_streaming_response(
    *,
    messages: List[ChatMessage],
    max_tokens: int,
    temperature: float,
    model_id: str = MODEL_ID,
    semaphore: asyncio.Semaphore | None = None,
) -> StreamingResponse:
    return StreamingResponse(
        openai_chat_completion_stream(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            model_id=model_id,
            semaphore=semaphore,
        ),
        media_type="text/event-stream",
    )

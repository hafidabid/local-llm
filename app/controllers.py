import asyncio
import json
import time

from fastapi import (
    APIRouter,
    File,
    HTTPException,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import HTMLResponse

from app.config import (
    MAX_ALLOWED_TOKENS,
    MAX_CONCURRENT_GENERATIONS,
    MAX_TOKENS,
    MIN_TEMPERATURE,
    MAX_TEMPERATURE,
    MODELS,
    TEMPERATURE,
)
from app import db
from app import documents as docs
from app import rag
from app import search
from app import telemetry
from app import model_manager
from app.model_manager import (
    DownloadError,
    compute_status,
    directory_size_bytes,
    download_model,
    get_manager,
    get_model,
    is_online,
)
from app.helpers import (
    ModelResolutionError,
    active_model_id,
    generate_text,
    is_model_loaded,
    logger,
    new_chat_completion_id,
    openai_chat_completion_response,
    openai_streaming_response,
    stream_text,
)
from app.models import (
    ChatMessage,
    ChatRequest,
    ConversationCreate,
    ConversationDetail,
    ConversationRename,
    ConversationSummary,
    DocumentOut,
    ModelInfo,
    ModelListResponse,
    ModelSelectRequest,
    OpenAIChatCompletionRequest,
    OpenAIModel,
    OpenAIModelList,
    SearchRequest,
)


router = APIRouter()

generation_semaphore = asyncio.Semaphore(MAX_CONCURRENT_GENERATIONS)


# --------------------------------------------------------------------------
# Health
# --------------------------------------------------------------------------

@router.get("/health")
def health():
    return {
        "status": "ok",
        "active_model_id": active_model_id(),
        "loaded_models": get_manager().loaded_ids(),
        "model_loaded": is_model_loaded(),
    }


# --------------------------------------------------------------------------
# Model registry API
# --------------------------------------------------------------------------

def _model_info(entry: dict, online: bool) -> ModelInfo:
    status = compute_status(entry, online=online)
    return ModelInfo(
        id=entry["id"],
        repo_id=entry["repo_id"],
        slug=entry["slug"],
        role=entry["role"],
        params=entry.get("params"),
        quant=entry.get("quant"),
        context_length=entry.get("context_length"),
        default=bool(entry.get("default")),
        status=status,
        is_active=(entry["id"] == active_model_id()),
        size_bytes=directory_size_bytes(entry),
    )


@router.get("/api/models", response_model=ModelListResponse)
def list_models():
    online = is_online()
    return ModelListResponse(
        models=[_model_info(entry, online) for entry in MODELS],
        active_model_id=active_model_id(),
        online=online,
    )


@router.post("/api/models/select", response_model=ModelInfo)
def select_model(req: ModelSelectRequest):
    entry = get_model(req.model_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"unknown model: {req.model_id}")

    if entry["role"] != "chat":
        raise HTTPException(
            status_code=409,
            detail=f"model {entry['id']} has role {entry['role']!r} and cannot be the active chat model",
        )

    online = is_online()
    if not model_manager.is_downloaded(entry) and not get_manager().is_loaded(entry["id"]):
        if not online:
            raise HTTPException(
                status_code=409,
                detail=f"model {entry['id']} is not downloaded and host is offline",
            )
        raise HTTPException(
            status_code=409,
            detail=f"model {entry['id']} is not downloaded; download it first",
        )

    try:
        get_manager().set_active(entry)
    except Exception as exc:
        logger.exception("Failed to activate model %s", entry["id"])
        raise HTTPException(status_code=500, detail=f"failed to load model: {exc}")

    return _model_info(entry, online)


@router.post("/api/models/{model_id}/download", response_model=ModelInfo)
def download_model_endpoint(model_id: str):
    entry = get_model(model_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"unknown model: {model_id}")

    if model_manager.is_downloaded(entry):
        return _model_info(entry, is_online())

    if not is_online():
        raise HTTPException(
            status_code=409,
            detail=f"cannot download {entry['id']}: host is offline",
        )

    try:
        download_model(entry)
    except DownloadError as exc:
        logger.warning("Download failed for %s: %s", entry["id"], exc)
        raise HTTPException(status_code=409, detail=str(exc))

    return _model_info(entry, is_online())


# --------------------------------------------------------------------------
# Conversations & settings
# --------------------------------------------------------------------------

@router.get("/api/conversations", response_model=list[ConversationSummary])
def list_conversations():
    return db.list_conversations()


@router.post("/api/conversations", response_model=ConversationSummary)
def create_conversation(req: ConversationCreate):
    return db.create_conversation(title=req.title, model_id=req.model_id)


@router.get("/api/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: str):
    convo = db.get_conversation(conversation_id)
    if convo is None:
        raise HTTPException(status_code=404, detail="conversation not found")
    return convo


@router.patch("/api/conversations/{conversation_id}", response_model=ConversationDetail)
def rename_conversation(conversation_id: str, req: ConversationRename):
    convo = db.rename_conversation(conversation_id, req.title)
    if convo is None:
        raise HTTPException(status_code=404, detail="conversation not found")
    return convo


@router.delete("/api/conversations/{conversation_id}")
def delete_conversation(conversation_id: str):
    if not db.delete_conversation(conversation_id):
        raise HTTPException(status_code=404, detail="conversation not found")
    return {"deleted": conversation_id}


@router.get("/api/settings")
def get_settings():
    return db.get_all_settings()


@router.put("/api/settings")
def put_settings(values: dict):
    if not isinstance(values, dict):
        raise HTTPException(status_code=422, detail="settings body must be an object")
    return db.set_settings(values)


# --------------------------------------------------------------------------
# System & inference telemetry
# --------------------------------------------------------------------------

@router.get("/api/system/metrics")
def system_metrics():
    # collect_metrics() never raises; always 200 with whatever it could sample.
    return telemetry.collect_metrics()


@router.websocket("/ws/metrics")
async def websocket_metrics(websocket: WebSocket):
    await websocket.accept()
    logger.info("Metrics WebSocket client connected")
    try:
        while True:
            snapshot = telemetry.collect_metrics()
            telemetry.maybe_persist_sample(snapshot)
            await websocket.send_json(snapshot)
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        logger.info("Metrics WebSocket client disconnected")
    except Exception:
        logger.exception("Metrics WebSocket error")


# --------------------------------------------------------------------------
# Documents & search
# --------------------------------------------------------------------------

@router.post("/api/documents", response_model=DocumentOut)
async def upload_document(file: UploadFile = File(...)):
    filename = file.filename or "upload"
    try:
        docs.detect_kind(filename)
    except docs.UnsupportedDocument as exc:
        raise HTTPException(status_code=415, detail=str(exc))

    data = await file.read()
    record = db.add_document(
        filename=filename,
        mime_type=file.content_type,
        byte_size=len(data),
        status="processing",
    )

    text, page_count, warnings = docs.extract_text(filename, data)
    if not text:
        db.update_document_status(record["id"], "failed", page_count)
        out = db.get_document(record["id"])
        out["warnings"] = warnings or ["no extractable text"]
        return out

    chunks = docs.chunk_text(text)
    db.add_chunks(record["id"], chunks)
    db.update_document_status(record["id"], "ready", page_count)

    out = db.get_document(record["id"])
    out["warnings"] = warnings
    return out


@router.get("/api/documents", response_model=list[DocumentOut])
def list_documents():
    return db.list_documents()


@router.get("/api/documents/{document_id}", response_model=DocumentOut)
def get_document(document_id: str):
    doc = db.get_document(document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="document not found")
    return doc


@router.delete("/api/documents/{document_id}")
def delete_document(document_id: str):
    if not db.delete_document(document_id):
        raise HTTPException(status_code=404, detail="document not found")
    return {"deleted": document_id}


@router.post("/api/search")
def search_endpoint(req: SearchRequest):
    return search.run_search(
        req.query, sources=req.sources, top_k=req.top_k, document_ids=req.document_ids
    )


# --------------------------------------------------------------------------
# Chat (existing endpoints, now model-aware)
# --------------------------------------------------------------------------

def _persist_exchange(conversation_id, messages, assistant_text):
    """Persist the last user message + assistant reply when a conversation is set.

    No-op when conversation_id is falsey or the conversation does not exist.
    """
    if not conversation_id:
        return
    user_text = messages[-1].content if messages else ""
    if db.add_message(conversation_id, "user", user_text) is None:
        return  # unknown conversation -> persist nothing
    db.add_message(conversation_id, "assistant", assistant_text)


def _resolution_http_error(exc: ModelResolutionError) -> HTTPException:
    status = 404 if exc.kind == "not_found" else 409
    return HTTPException(status_code=status, detail=exc.message)


@router.post("/api/chat")
async def chat(req: ChatRequest):
    start_time = time.time()

    gen_messages = req.messages
    citations: list = []
    if req.use_rag:
        gen_messages, citations = rag.augment_messages(
            req.messages, document_ids=req.document_ids
        )

    async with generation_semaphore:
        try:
            text = await asyncio.to_thread(
                generate_text,
                gen_messages,
                req.max_tokens,
                req.temperature,
                req.model,
            )
        except ModelResolutionError as exc:
            raise _resolution_http_error(exc)

    latency = time.time() - start_time

    usage = telemetry.usage_for_text(
        prompt_text="\n".join(m.content for m in req.messages),
        completion_text=text,
        generation_seconds=latency,
        latency_seconds=latency,
    )

    _persist_exchange(req.conversation_id, req.messages, text)

    logger.info(
        "chat completed latency=%.2fs chars=%d temperature=%.2f",
        latency,
        len(text),
        req.temperature,
    )

    return {
        "text": text,
        "latency_seconds": latency,
        "model": active_model_id(),
        "conversation_id": req.conversation_id,
        "usage": usage,
        "citations": citations,
    }


@router.post("/v1/chat/completions")
async def openai_chat_completions(req: OpenAIChatCompletionRequest):
    model_ref = req.model
    max_tokens = req.max_completion_tokens or req.max_tokens

    if req.stream:
        return openai_streaming_response(
            messages=req.messages,
            max_tokens=max_tokens,
            temperature=req.temperature,
            model_id=model_ref or active_model_id() or "local-mlx",
            model_ref=model_ref,
            semaphore=generation_semaphore,
        )

    start_time = time.time()

    async with generation_semaphore:
        try:
            text = await asyncio.to_thread(
                generate_text,
                req.messages,
                max_tokens,
                req.temperature,
                model_ref,
            )
        except ModelResolutionError as exc:
            raise _resolution_http_error(exc)

    latency = time.time() - start_time
    created = int(time.time())

    usage = telemetry.usage_for_text(
        prompt_text="\n".join(m.content for m in req.messages),
        completion_text=text,
        generation_seconds=latency,
        latency_seconds=latency,
    )

    _persist_exchange(req.conversation_id, req.messages, text)

    logger.info(
        "openai chat completed latency=%.2fs chars=%d temperature=%.2f model=%s",
        latency,
        len(text),
        req.temperature,
        model_ref,
    )

    return openai_chat_completion_response(
        completion_id=new_chat_completion_id(),
        created=created,
        text=text,
        model_id=model_ref or active_model_id() or "local-mlx",
        usage=usage,
    )


@router.get("/v1/models", response_model=OpenAIModelList)
def openai_models():
    online = is_online()
    data = []
    for entry in MODELS:
        info = _model_info(entry, online)
        data.append(
            OpenAIModel(
                id=entry["id"],
                owned_by="local",
                status=info.status,
                repo_id=info.repo_id,
                params=info.params,
                quant=info.quant,
                size_bytes=info.size_bytes,
                context_length=info.context_length,
                is_active=info.is_active,
            )
        )
    return OpenAIModelList(data=data)


@router.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    await websocket.accept()
    logger.info("WebSocket client connected")

    try:
        while True:
            raw = await websocket.receive_text()
            payload = json.loads(raw)

            messages = [ChatMessage(**msg) for msg in payload.get("messages", [])]
            model_ref = payload.get("model")

            max_tokens = int(payload.get("max_tokens", MAX_TOKENS))
            temperature = float(payload.get("temperature", TEMPERATURE))

            if max_tokens < 1 or max_tokens > MAX_ALLOWED_TOKENS:
                raise ValueError(
                    f"max_tokens must be between 1 and {MAX_ALLOWED_TOKENS}"
                )

            if temperature < MIN_TEMPERATURE or temperature > MAX_TEMPERATURE:
                raise ValueError(
                    f"temperature must be between {MIN_TEMPERATURE} and {MAX_TEMPERATURE}"
                )

            await websocket.send_json({
                "type": "start",
                "model": model_ref or active_model_id(),
                "temperature": temperature,
            })

            start_time = time.time()
            completion_parts: list[str] = []

            try:
                async with generation_semaphore:
                    for token in stream_text(messages, max_tokens, temperature, model_ref):
                        completion_parts.append(token)
                        await websocket.send_json({"type": "token", "text": token})
            except ModelResolutionError as exc:
                await websocket.send_json({"type": "error", "message": exc.message})
                continue

            latency = time.time() - start_time
            usage = telemetry.usage_for_text(
                prompt_text="\n".join(m.content for m in messages),
                completion_text="".join(completion_parts),
                generation_seconds=latency,
                latency_seconds=latency,
            )

            await websocket.send_json({
                "type": "done",
                "latency_seconds": latency,
                "usage": usage,
            })

            logger.info(
                "websocket generation done latency=%.2fs temperature=%.2f",
                latency,
                temperature,
            )

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")

    except Exception as e:
        logger.exception("WebSocket error")
        await websocket.send_json({"type": "error", "message": str(e)})


# --------------------------------------------------------------------------
# Placeholder UI (replaced by the React app build in react-chat-frontend)
# --------------------------------------------------------------------------

HTML = """
<!DOCTYPE html>
<html>
<head><title>Local MLX Chat</title></head>
<body style="font-family: system-ui, sans-serif; max-width: 720px; margin: 40px auto;">
  <h1>Local MLX LLM API</h1>
  <p>Backend is running. The React UI lives in <code>ui/</code> (see the
     <code>react-chat-frontend</code> change). Try:</p>
  <ul>
    <li><code>GET /health</code></li>
    <li><code>GET /api/models</code></li>
    <li><code>GET /v1/models</code></li>
    <li><code>POST /v1/chat/completions</code></li>
  </ul>
</body>
</html>
"""


@router.get("/")
def ui():
    return HTMLResponse(HTML)

import asyncio
import json
import time

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

from app.config import (
    MAX_ALLOWED_TOKENS,
    MAX_CONCURRENT_GENERATIONS,
    MAX_TEMPERATURE,
    MAX_TOKENS,
    MIN_TEMPERATURE,
    MODEL_DIR,
    MODEL_ID,
    MODEL_REPO_ID,
    TEMPERATURE,
)
from app.helpers import (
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
    OpenAIChatCompletionRequest,
    OpenAIModel,
    OpenAIModelList,
)


router = APIRouter()

generation_semaphore = asyncio.Semaphore(MAX_CONCURRENT_GENERATIONS)


@router.get("/health")
def health():
    return {
        "status": "ok",
        "model_repo_id": MODEL_REPO_ID,
        "model_dir": str(MODEL_DIR),
        "model_loaded": is_model_loaded(),
    }


@router.post("/api/chat")
async def chat(req: ChatRequest):
    """
    Existing non-streaming endpoint.
    Good for simple local API calls.
    """
    start_time = time.time()

    async with generation_semaphore:
        text = await asyncio.to_thread(
            generate_text,
            req.messages,
            req.max_tokens,
            req.temperature,
        )

    latency = time.time() - start_time

    logger.info(
        "chat completed latency=%.2fs chars=%d temperature=%.2f",
        latency,
        len(text),
        req.temperature,
    )

    return {
        "text": text,
        "latency_seconds": latency,
        "model": MODEL_REPO_ID,
    }


@router.post("/v1/chat/completions")
async def openai_chat_completions(req: OpenAIChatCompletionRequest):
    """
    OpenAI-compatible chat completions endpoint.
    Supports JSON responses and SSE streaming when stream=true.
    """
    model_id = req.model or MODEL_ID
    max_tokens = req.max_completion_tokens or req.max_tokens

    if req.stream:
        return openai_streaming_response(
            messages=req.messages,
            max_tokens=max_tokens,
            temperature=req.temperature,
            model_id=model_id,
            semaphore=generation_semaphore,
        )

    start_time = time.time()

    async with generation_semaphore:
        text = await asyncio.to_thread(
            generate_text,
            req.messages,
            max_tokens,
            req.temperature,
        )

    latency = time.time() - start_time
    created = int(time.time())

    logger.info(
        "openai chat completed latency=%.2fs chars=%d temperature=%.2f model=%s",
        latency,
        len(text),
        req.temperature,
        model_id,
    )

    return openai_chat_completion_response(
        completion_id=new_chat_completion_id(),
        created=created,
        text=text,
        model_id=model_id,
    )


@router.get("/v1/models", response_model=OpenAIModelList)
def openai_models():
    return OpenAIModelList(
        data=[
            OpenAIModel(
                id=MODEL_ID,
                owned_by="local",
            ),
            OpenAIModel(
                id=MODEL_REPO_ID,
                owned_by="mlx-community",
            ),
        ]
    )


@router.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    """
    Existing WebSocket endpoint for local token streaming.
    """
    await websocket.accept()
    logger.info("WebSocket client connected")

    try:
        while True:
            raw = await websocket.receive_text()
            payload = json.loads(raw)

            messages = [
                ChatMessage(**msg)
                for msg in payload.get("messages", [])
            ]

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
                "model": MODEL_REPO_ID,
                "temperature": temperature,
            })

            start_time = time.time()

            async with generation_semaphore:
                for token in stream_text(messages, max_tokens, temperature):
                    await websocket.send_json({
                        "type": "token",
                        "text": token,
                    })

            latency = time.time() - start_time

            await websocket.send_json({
                "type": "done",
                "latency_seconds": latency,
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
        await websocket.send_json({
            "type": "error",
            "message": str(e),
        })


HTML = """
<!DOCTYPE html>
<html>
<head>
  <title>Local MLX Chat</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      max-width: 900px;
      margin: 40px auto;
      padding: 0 20px;
    }

    #chat {
      border: 1px solid #ddd;
      padding: 16px;
      min-height: 300px;
      white-space: pre-wrap;
      border-radius: 8px;
    }

    textarea {
      width: 100%;
      height: 100px;
      margin-top: 16px;
    }

    .controls {
      display: flex;
      align-items: center;
      gap: 12px;
      margin-top: 12px;
    }

    .controls label {
      font-size: 14px;
    }

    input[type="range"] {
      width: 220px;
    }

    button {
      margin-top: 8px;
      padding: 8px 16px;
    }
  </style>
</head>
<body>
  <h1>Local MLX Chat</h1>

  <div id="chat"></div>

  <textarea id="prompt" placeholder="Ask something..."></textarea>
  <div class="controls">
    <label for="temperature">Temperature</label>
    <input
      id="temperature"
      type="range"
      min="0"
      max="2"
      step="0.1"
      value="0.2"
    />
    <span id="temperatureValue">0.2</span>
  </div>
  <br />
  <button onclick="sendMessage()">Send</button>

  <script>
    const chat = document.getElementById("chat");
    const promptBox = document.getElementById("prompt");
    const temperatureInput = document.getElementById("temperature");
    const temperatureValue = document.getElementById("temperatureValue");

    const wsProtocol = location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${wsProtocol}//${location.host}/ws/chat`);

    let assistantBuffer = "";

    temperatureInput.addEventListener("input", function() {
      temperatureValue.textContent = Number(temperatureInput.value).toFixed(1);
    });

    ws.onmessage = function(event) {
      const data = JSON.parse(event.data);

      if (data.type === "start") {
        assistantBuffer = "";
        chat.textContent += "\\nAssistant: ";
      }

      if (data.type === "token") {
        assistantBuffer += data.text;
        chat.textContent += data.text;
      }

      if (data.type === "done") {
        chat.textContent += "\\n\\n[done in " + data.latency_seconds.toFixed(2) + "s]\\n";
      }

      if (data.type === "error") {
        chat.textContent += "\\n[error] " + data.message + "\\n";
      }
    };

    function sendMessage() {
      const text = promptBox.value.trim();

      if (!text) return;

      chat.textContent += "\\nYou: " + text + "\\n";

      ws.send(JSON.stringify({
        messages: [
          { role: "user", content: text }
        ],
        max_tokens: 512,
        temperature: Number(temperatureInput.value)
      }));

      promptBox.value = "";
    }
  </script>
</body>
</html>
"""


@router.get("/")
def ui():
    return HTMLResponse(HTML)

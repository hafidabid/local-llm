import os
from pathlib import Path


APP_NAME = "Local MLX LLM API"

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
LOG_DIR = BASE_DIR / "logs"
DATA_DIR = BASE_DIR / "data"

# Load .env from the repo root (e.g. HF_TOKEN). Real env vars take precedence.
try:
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
except Exception:
    pass

# Hugging Face auth token, used to speed up / authorize model downloads.
HF_TOKEN = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN")

# Enable hf_transfer (HF's recommended high-throughput downloader) when the
# package is installed. Safe no-op otherwise.
try:
    import hf_transfer  # noqa: F401

    os.environ.setdefault("HF_HUB_ENABLE_HF_TRANSFER", "1")
except Exception:
    pass

# SQLite store (env-overridable for tests / alternate locations).
DB_PATH = Path(os.environ.get("APP_DB_PATH", str(DATA_DIR / "app.db")))

HOST = "127.0.0.1"
PORT = 8000

MAX_TOKENS = 4096
MAX_ALLOWED_TOKENS = 4096

TEMPERATURE = 0.2
MIN_TEMPERATURE = 0.0
MAX_TEMPERATURE = 2.0

# Start with 1 concurrent generation for local Mac experiments.
MAX_CONCURRENT_GENERATIONS = 1

# Keep at most this many models resident in memory at once (LRU-evicted).
MAX_LOADED_MODELS = 1

# Declarative model registry (array of dicts).
# Each entry:
#   id              stable app-facing identifier used in API requests
#   repo_id         Hugging Face source repo
#   slug            on-disk folder under models/<slug>/
#   params          human-readable parameter size
#   quant           quantization label
#   context_length  max context window
#   default         exactly one chat-role entry is the initial active model
#   role            "chat" | "embedding"
#
# Edit this list to add/remove models. Missing models are downloaded on
# startup; if offline/unreachable they are skipped with a warning.
MODELS: list[dict] = [
    {
        "id": "local-mlx",
        "repo_id": "mlx-community/Llama-3.2-3B-Instruct-4bit",
        "slug": "llama-3.2-3b-instruct-4bit",
        "params": "3B",
        "quant": "4bit",
        "context_length": 131072,
        "default": True,
        "role": "chat",
    },
    {
        "id": "qwen2.5-3b",
        "repo_id": "mlx-community/Qwen2.5-3B-Instruct-4bit",
        "slug": "qwen2.5-3b-instruct-4bit",
        "params": "3B",
        "quant": "4bit",
        "context_length": 32768,
        "default": False,
        "role": "chat",
    },
    {
        "id": "phi-3.5-mini",
        "repo_id": "mlx-community/Phi-3.5-mini-instruct-4bit",
        "slug": "phi-3.5-mini-instruct-4bit",
        "params": "3.8B",
        "quant": "4bit",
        "context_length": 131072,
        "default": False,
        "role": "chat",
    },
    {
        "id": "bge-small-en",
        "repo_id": "mlx-community/bge-small-en-v1.5-bf16",
        "slug": "bge-small-en-v1.5",
        "params": "33M",
        "quant": "bf16",
        "context_length": 512,
        "default": False,
        "role": "embedding",
    },
]

# Required files for a model directory to count as fully downloaded.
MODEL_REQUIRED_FILES = ["config.json", "tokenizer.json"]
# At least one file matching these patterns must exist (the weights).
MODEL_WEIGHT_PATTERNS = ["*.safetensors", "*.npz", "*.bin", "*.gguf"]

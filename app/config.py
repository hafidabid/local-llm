from pathlib import Path


APP_NAME = "Local MLX LLM API"

# Pick one MLX-compatible model.
MODEL_REPO_ID = "mlx-community/Llama-3.2-3B-Instruct-4bit"
MODEL_ID = "local-mlx"

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "models" / "llama-3.2-3b-instruct-4bit"
LOG_DIR = BASE_DIR / "logs"

HOST = "127.0.0.1"
PORT = 8000

MAX_TOKENS = 4096
MAX_ALLOWED_TOKENS = 4096

TEMPERATURE = 0.2
MIN_TEMPERATURE = 0.0
MAX_TEMPERATURE = 2.0

# Start with 1 concurrent generation for local Mac experiments.
MAX_CONCURRENT_GENERATIONS = 1

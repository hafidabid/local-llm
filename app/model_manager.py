"""Multi-model registry, provisioning, status, and an LRU runtime manager.

This module owns the model contract consumed by the rest of the platform.
MLX and huggingface_hub are imported lazily inside functions so the module
(and its tests) can be imported without a GPU, network, or model weights.
"""
from __future__ import annotations

import socket
import threading
from pathlib import Path
from typing import Optional

from app import config
from app.config import (
    MAX_LOADED_MODELS,
    MAX_MODEL_MEMORY_GB,
    MODEL_REQUIRED_FILES,
    MODEL_WEIGHT_PATTERNS,
    MODELS,
    MODELS_DIR,
)

# Status values, in precedence order (loaded wins over downloaded, etc.).
STATUS_LOADED = "loaded"
STATUS_DOWNLOADED = "downloaded"
STATUS_AVAILABLE = "available"
STATUS_MISSING = "missing"

VALID_ROLES = {"chat", "embedding"}


# --------------------------------------------------------------------------
# Registry validation & lookup
# --------------------------------------------------------------------------

class RegistryError(ValueError):
    """Raised when the model registry is structurally invalid."""


class ModelTooLargeError(RuntimeError):
    """Raised before loading a model that exceeds the configured memory budget."""


def expected_memory_gb(model: dict) -> Optional[float]:
    value = model.get("expected_memory_gb")
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def ensure_model_within_memory_budget(
    model: dict,
    max_memory_gb: float = MAX_MODEL_MEMORY_GB,
) -> None:
    expected = expected_memory_gb(model)
    if expected is None:
        return
    if expected > max_memory_gb:
        raise ModelTooLargeError(
            f"model {model['id']} requires about {expected:g} GB, "
            f"which exceeds the configured {max_memory_gb:g} GB limit"
        )


def validate_registry(models: list[dict] = MODELS) -> None:
    """Validate the declarative registry. Raises RegistryError on problems."""
    if not models:
        raise RegistryError("model registry is empty")

    ids: set[str] = set()
    default_chat_ids: list[str] = []

    for entry in models:
        for required in ("id", "repo_id", "slug", "role"):
            if not entry.get(required):
                raise RegistryError(
                    f"model entry missing required field {required!r}: {entry}"
                )

        model_id = entry["id"]
        if model_id in ids:
            raise RegistryError(f"duplicate model id: {model_id!r}")
        ids.add(model_id)

        role = entry["role"]
        if role not in VALID_ROLES:
            raise RegistryError(
                f"model {model_id!r} has unknown role {role!r} (expected {VALID_ROLES})"
            )

        if entry.get("default"):
            if role != "chat":
                raise RegistryError(
                    f"default model {model_id!r} must have role 'chat', got {role!r}"
                )
            default_chat_ids.append(model_id)

    if len(default_chat_ids) != 1:
        raise RegistryError(
            f"registry must have exactly one default chat model, found {default_chat_ids}"
        )


def get_model(model_ref: str, models: list[dict] = MODELS) -> Optional[dict]:
    """Look up a model by its `id` first, then by `repo_id` (OpenAI clients)."""
    for entry in models:
        if entry["id"] == model_ref:
            return entry
    for entry in models:
        if entry["repo_id"] == model_ref:
            return entry
    return None


def default_chat_model(models: list[dict] = MODELS) -> dict:
    for entry in models:
        if entry.get("default") and entry["role"] == "chat":
            return entry
    # Fallback: first chat model. validate_registry() prevents reaching here.
    for entry in models:
        if entry["role"] == "chat":
            return entry
    raise RegistryError("no chat model in registry")


def embedding_model(models: list[dict] = MODELS) -> Optional[dict]:
    for entry in models:
        if entry["role"] == "embedding":
            return entry
    return None


def model_dir(model: dict) -> Path:
    return MODELS_DIR / model["slug"]


# --------------------------------------------------------------------------
# Integrity & status
# --------------------------------------------------------------------------

def is_downloaded(model: dict) -> bool:
    """True if the model folder exists with required files and a weight file.

    A partial/corrupt download (missing config, tokenizer, or weights) counts
    as not-downloaded. Never raises — an inaccessible path returns False.
    """
    try:
        path = model_dir(model)
        if not path.exists():
            return False
        for required in MODEL_REQUIRED_FILES:
            if not (path / required).exists():
                return False
        for pattern in MODEL_WEIGHT_PATTERNS:
            if any(path.glob(pattern)):
                return True
        return False
    except OSError:
        return False


def directory_size_bytes(model: dict) -> Optional[int]:
    try:
        path = model_dir(model)
        if not path.exists():
            return None
        return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
    except OSError:
        return None


def is_online(host: str = "huggingface.co", port: int = 443, timeout: float = 1.5) -> bool:
    """Best-effort connectivity probe used by status and download/select."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def compute_status(model: dict, *, online: Optional[bool] = None) -> str:
    """Derive a model's status. `online` may be passed to avoid re-probing."""
    if _manager.is_loaded(model["id"]):
        return STATUS_LOADED
    if is_downloaded(model):
        return STATUS_DOWNLOADED
    reachable = is_online() if online is None else online
    return STATUS_AVAILABLE if reachable else STATUS_MISSING


# --------------------------------------------------------------------------
# Provisioning (download)
# --------------------------------------------------------------------------

class DownloadError(RuntimeError):
    """Raised when a model cannot be downloaded (offline / unreachable)."""


def download_model(model: dict) -> None:
    """Download a model from Hugging Face into models/<slug>/.

    Uses HF_TOKEN (from the environment / .env) for authenticated, higher-rate
    downloads and hf_transfer when enabled (see app/config). Raises
    DownloadError on any failure (network, timeout, gated repo) so the caller
    can decide whether to warn-and-skip (startup) or return 409 (API).
    """
    from huggingface_hub import snapshot_download

    path = model_dir(model)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        snapshot_download(
            repo_id=model["repo_id"],
            local_dir=str(path),
            local_dir_use_symlinks=False,
            token=config.HF_TOKEN,
        )
    except Exception as exc:  # network/HF errors are intentionally broad
        raise DownloadError(f"failed to download {model['repo_id']}: {exc}") from exc


def provision_models(models: list[dict] = MODELS, logger=None) -> dict[str, str]:
    """Download missing models on startup. Never raises.

    Offline / unreachable models are skipped with a WARNING. Returns a map of
    model id -> resulting status.
    """
    results: dict[str, str] = {}
    online = is_online()

    for model in models:
        if is_downloaded(model):
            results[model["id"]] = STATUS_DOWNLOADED
            continue

        if not online:
            if logger:
                logger.warning(
                    "Model %s not downloaded and host is offline; skipping.",
                    model["id"],
                )
            results[model["id"]] = STATUS_MISSING
            continue

        try:
            download_model(model)
            results[model["id"]] = STATUS_DOWNLOADED
            if logger:
                logger.info("Downloaded model %s", model["id"])
        except DownloadError as exc:
            if logger:
                logger.warning("Skipping model %s: %s", model["id"], exc)
            results[model["id"]] = STATUS_MISSING

    return results


# --------------------------------------------------------------------------
# Runtime model manager (LRU)
# --------------------------------------------------------------------------

class ModelManager:
    """Holds an LRU map of loaded (model, tokenizer) pairs + the active id."""

    def __init__(self, max_loaded: int = MAX_LOADED_MODELS):
        self.max_loaded = max(1, max_loaded)
        self._loaded: dict[str, tuple] = {}  # id -> (model, tokenizer); insertion order = LRU
        self._active_id: Optional[str] = None
        self._lock = threading.RLock()

    # -- queries -----------------------------------------------------------
    def is_loaded(self, model_id: str) -> bool:
        with self._lock:
            return model_id in self._loaded

    @property
    def active_id(self) -> Optional[str]:
        return self._active_id

    def loaded_ids(self) -> list[str]:
        with self._lock:
            return list(self._loaded.keys())

    # -- loading -----------------------------------------------------------
    def _evict_if_needed(self) -> None:
        while len(self._loaded) >= self.max_loaded and self._loaded:
            oldest_id, _ = next(iter(self._loaded.items()))
            self._unload(oldest_id)

    def _unload(self, model_id: str) -> None:
        self._loaded.pop(model_id, None)
        try:  # best-effort GPU cache clear
            import mlx.core as mx

            if hasattr(mx, "metal") and hasattr(mx.metal, "clear_cache"):
                mx.metal.clear_cache()
        except Exception:
            pass

    def load(self, model: dict) -> tuple:
        """Load (or return cached) (model, tokenizer) for a registry entry."""
        model_id = model["id"]
        with self._lock:
            if model_id in self._loaded:
                # refresh recency
                value = self._loaded.pop(model_id)
                self._loaded[model_id] = value
                return value

            ensure_model_within_memory_budget(model)
            self._evict_if_needed()
            from mlx_lm import load

            value = load(str(model_dir(model)))
            self._loaded[model_id] = value
            return value

    def set_active(self, model: dict) -> tuple:
        """Load the model if needed and mark it the active chat model."""
        value = self.load(model)
        with self._lock:
            self._active_id = model["id"]
        return value

    def get_active(self) -> Optional[tuple]:
        with self._lock:
            if self._active_id is None:
                return None
            return self._loaded.get(self._active_id)


# Module-level singleton used across the app.
_manager = ModelManager()


def get_manager() -> ModelManager:
    return _manager

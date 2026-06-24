"""Device + inference telemetry (Mac / Apple Silicon).

CPU/RAM via psutil; GPU/unified-memory via MLX Metal counters. Apple Silicon
exposes no per-process GPU utilization, so we report Metal *memory* counters
only — never a synthetic GPU%. Every sampler is guarded: failures log and
return null fields rather than raising.
"""
from __future__ import annotations

import time
from typing import Optional

from app.helpers import logger
from app.model_manager import get_manager

# Process start time, used for uptime_s.
_START_TIME = time.time()


# --------------------------------------------------------------------------
# Device sampling
# --------------------------------------------------------------------------

def sample_cpu_ram() -> dict:
    """System-wide CPU% and RAM. Returns null fields on failure."""
    try:
        import psutil

        cpu_pct = psutil.cpu_percent(interval=None)
        vm = psutil.virtual_memory()
        return {
            "cpu_pct": float(cpu_pct),
            "ram": {"used": int(vm.used), "total": int(vm.total), "pct": float(vm.percent)},
        }
    except Exception:
        logger.warning("CPU/RAM sampling failed", exc_info=True)
        return {"cpu_pct": None, "ram": {"used": None, "total": None, "pct": None}}


def _mx_call(name: str, mx) -> Optional[int]:
    """Call mx.<name>() (current API) or mx.metal.<name>() (older API)."""
    for owner in (mx, getattr(mx, "metal", None)):
        fn = getattr(owner, name, None) if owner is not None else None
        if fn is not None:
            try:
                return int(fn())
            except Exception:
                return None
    return None


def sample_gpu() -> dict:
    """MLX unified-memory counters (bytes). Returns null/0 fields on failure.

    Prefers the current top-level `mx.get_*_memory` API and falls back to the
    deprecated `mx.metal.*` namespace. NOTE: Apple Silicon exposes no
    per-process GPU utilization, so this is memory only — never a GPU%.
    """
    gpu = {"active_mem": None, "peak_mem": None, "cache_mem": None, "total_mem": None}
    try:
        import mlx.core as mx

        gpu["active_mem"] = _mx_call("get_active_memory", mx)
        gpu["peak_mem"] = _mx_call("get_peak_memory", mx)
        gpu["cache_mem"] = _mx_call("get_cache_memory", mx)
        try:
            device_info = getattr(mx, "device_info", None) or getattr(
                getattr(mx, "metal", None), "device_info", None
            )
            info = device_info() if device_info else {}
            gpu["total_mem"] = int(
                info.get("max_recommended_working_set_size")
                or info.get("memory_size")
                or 0
            ) or None
        except Exception:
            gpu["total_mem"] = None
        return gpu
    except Exception:
        logger.warning("GPU/Metal sampling failed", exc_info=True)
        return gpu


def collect_metrics() -> dict:
    """Point-in-time device snapshot. Never raises."""
    cpu_ram = sample_cpu_ram()
    gpu = sample_gpu()

    manager = get_manager()
    try:
        active = manager.active_id
        loaded = manager.loaded_ids()
    except Exception:
        active, loaded = None, []

    return {
        "cpu_pct": cpu_ram["cpu_pct"],
        "ram": cpu_ram["ram"],
        "gpu": gpu,
        "active_model": active,
        "loaded_models": loaded,
        "uptime_s": round(time.time() - _START_TIME, 3),
        "gpu_note": "Apple Silicon: Metal memory only; no per-process GPU%.",
    }


# --------------------------------------------------------------------------
# Inference usage
# --------------------------------------------------------------------------

def count_tokens(text: str, tokenizer=None) -> int:
    """Best-effort token count. Uses the tokenizer when available, else a
    cheap word-based fallback. Never raises."""
    if not text:
        return 0
    if tokenizer is not None:
        try:
            return len(tokenizer.encode(text))
        except Exception:
            logger.warning("tokenizer.encode failed; using fallback count", exc_info=True)
    return len(text.split())


def active_tokenizer():
    """Return the active model's tokenizer if loaded, else None."""
    try:
        active = get_manager().get_active()
        if active is None:
            return None
        _model, tokenizer = active
        return tokenizer
    except Exception:
        return None


def build_usage(
    *,
    prompt_tokens: int,
    completion_tokens: int,
    generation_seconds: float,
    latency_seconds: float,
) -> dict:
    """Assemble the usage object. Divide-by-zero guarded."""
    prompt_tokens = max(0, int(prompt_tokens or 0))
    completion_tokens = max(0, int(completion_tokens or 0))
    tps = (
        completion_tokens / generation_seconds
        if generation_seconds and generation_seconds > 0
        else 0.0
    )
    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "tokens_per_second": round(tps, 2),
        "latency_seconds": round(latency_seconds, 3),
    }


def usage_for_text(
    *,
    prompt_text: str,
    completion_text: str,
    generation_seconds: float,
    latency_seconds: float,
) -> dict:
    """Convenience: count tokens for prompt + completion and build usage."""
    tok = active_tokenizer()
    return build_usage(
        prompt_tokens=count_tokens(prompt_text, tok),
        completion_tokens=count_tokens(completion_text, tok),
        generation_seconds=generation_seconds,
        latency_seconds=latency_seconds,
    )


def maybe_persist_sample(snapshot: dict) -> None:
    """Best-effort write of a metrics sample if the DB layer supports it."""
    try:
        from app import db

        insert = getattr(db, "add_metrics_sample", None)
        if insert is None:
            return
        insert(snapshot)
    except Exception:
        logger.warning("metrics sample persistence failed", exc_info=True)

import sys
import types

import pytest

from app import telemetry


# ---- collect_metrics shape & graceful failures ---------------------------

def test_collect_metrics_shape(reset_manager):
    m = telemetry.collect_metrics()
    assert set(m) >= {"cpu_pct", "ram", "gpu", "active_model", "loaded_models", "uptime_s"}
    assert set(m["ram"]) == {"used", "total", "pct"}
    assert set(m["gpu"]) == {"active_mem", "peak_mem", "cache_mem", "total_mem"}
    assert isinstance(m["loaded_models"], list)
    assert isinstance(m["uptime_s"], float)


def test_cpu_ram_graceful_failure(monkeypatch):
    import psutil

    monkeypatch.setattr(psutil, "virtual_memory", lambda: (_ for _ in ()).throw(RuntimeError("boom")))
    out = telemetry.sample_cpu_ram()
    assert out["ram"] == {"used": None, "total": None, "pct": None}


def test_gpu_graceful_failure(monkeypatch):
    fake_mlx = types.ModuleType("mlx")
    fake_core = types.ModuleType("mlx.core")

    def boom():
        raise RuntimeError("metal down")

    fake_core.metal = types.SimpleNamespace(
        get_active_memory=boom, get_peak_memory=boom,
        get_cache_memory=boom, device_info=boom,
    )
    fake_mlx.core = fake_core
    monkeypatch.setitem(sys.modules, "mlx", fake_mlx)
    monkeypatch.setitem(sys.modules, "mlx.core", fake_core)

    gpu = telemetry.sample_gpu()
    assert gpu == {"active_mem": None, "peak_mem": None, "cache_mem": None, "total_mem": None}


def test_no_model_loaded_snapshot(reset_manager):
    m = telemetry.collect_metrics()
    assert m["active_model"] is None
    assert m["loaded_models"] == []


# ---- build_usage ---------------------------------------------------------

def test_build_usage_divide_by_zero():
    u = telemetry.build_usage(prompt_tokens=5, completion_tokens=10,
                              generation_seconds=0, latency_seconds=0)
    assert u["tokens_per_second"] == 0.0
    assert u["total_tokens"] == 15


def test_build_usage_empty_completion():
    u = telemetry.build_usage(prompt_tokens=7, completion_tokens=0,
                              generation_seconds=1.0, latency_seconds=1.0)
    assert u["total_tokens"] == 7
    assert u["tokens_per_second"] == 0.0


def test_build_usage_math():
    u = telemetry.build_usage(prompt_tokens=3, completion_tokens=10,
                              generation_seconds=2.0, latency_seconds=2.5)
    assert u["tokens_per_second"] == 5.0
    assert u["total_tokens"] == 13
    assert u["latency_seconds"] == 2.5


def test_count_tokens_fallback_and_tokenizer_error():
    assert telemetry.count_tokens("a b c", None) == 3
    assert telemetry.count_tokens("", None) == 0

    class BadTok:
        def encode(self, text):
            raise RuntimeError("nope")

    # falls back to word count when tokenizer raises
    assert telemetry.count_tokens("one two", BadTok()) == 2


# ---- endpoints -----------------------------------------------------------

def test_metrics_endpoint_200_shape(client):
    r = client.get("/api/system/metrics")
    assert r.status_code == 200
    body = r.json()
    assert "cpu_pct" in body and "gpu" in body and "uptime_s" in body


def test_metrics_endpoint_partial_not_500(client, monkeypatch):
    import psutil

    monkeypatch.setattr(
        psutil, "virtual_memory",
        lambda: (_ for _ in ()).throw(RuntimeError("boom")),
    )
    r = client.get("/api/system/metrics")
    assert r.status_code == 200
    assert r.json()["ram"]["total"] is None  # partial data, null field


def test_ws_metrics_receives_snapshot(client):
    with client.websocket_connect("/ws/metrics") as ws:
        snap = ws.receive_json()
        assert "cpu_pct" in snap and "gpu" in snap and "loaded_models" in snap


def test_usage_in_chat_response(client):
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "hi there"}]})
    assert r.status_code == 200
    usage = r.json()["usage"]
    assert set(usage) == {
        "prompt_tokens", "completion_tokens", "total_tokens",
        "tokens_per_second", "latency_seconds",
    }
    # stubbed reply "stubbed reply" -> 2 words via fallback tokenizer
    assert usage["completion_tokens"] == 2


def test_usage_in_v1_nonstream(client):
    r = client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "hi"}]})
    assert r.status_code == 200
    assert "usage" in r.json()
    assert r.json()["usage"]["total_tokens"] >= 0

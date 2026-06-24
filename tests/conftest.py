"""Shared fixtures. Everything here keeps the suite offline and model-free:
MLX and huggingface_hub are never really imported, no network is touched.
"""
import sys
import types

import pytest


def write_fake_model(models_dir, slug: str, *, with_weights: bool = True,
                     with_config: bool = True, with_tokenizer: bool = True):
    """Create a fake downloaded-model folder under models_dir/<slug>/."""
    path = models_dir / slug
    path.mkdir(parents=True, exist_ok=True)
    if with_config:
        (path / "config.json").write_text("{}")
    if with_tokenizer:
        (path / "tokenizer.json").write_text("{}")
    if with_weights:
        (path / "model.safetensors").write_text("weights")
    return path


@pytest.fixture
def models_dir(tmp_path, monkeypatch):
    """Point the model manager at an empty temp models/ directory."""
    from app import model_manager

    d = tmp_path / "models"
    d.mkdir()
    monkeypatch.setattr(model_manager, "MODELS_DIR", d)
    return d


@pytest.fixture
def offline(monkeypatch):
    from app import model_manager

    monkeypatch.setattr(model_manager, "is_online", lambda *a, **k: False)
    return False


@pytest.fixture
def online(monkeypatch):
    from app import model_manager

    monkeypatch.setattr(model_manager, "is_online", lambda *a, **k: True)
    return True


@pytest.fixture
def fake_mlx(monkeypatch):
    """Inject a fake `mlx_lm` so ModelManager.load() returns sentinels."""
    calls = {"load": []}

    fake = types.ModuleType("mlx_lm")

    def fake_load(path):
        calls["load"].append(path)
        return (f"model::{path}", f"tokenizer::{path}")

    fake.load = fake_load
    monkeypatch.setitem(sys.modules, "mlx_lm", fake)

    # also stub mlx.core so metal cache-clear is a no-op
    mlx = types.ModuleType("mlx")
    core = types.ModuleType("mlx.core")
    core.metal = types.SimpleNamespace(clear_cache=lambda: None)
    mlx.core = core
    monkeypatch.setitem(sys.modules, "mlx", mlx)
    monkeypatch.setitem(sys.modules, "mlx.core", core)
    return calls


@pytest.fixture
def reset_manager(monkeypatch):
    """Give each test a fresh module-level ModelManager."""
    from app import model_manager

    mgr = model_manager.ModelManager(max_loaded=1)
    monkeypatch.setattr(model_manager, "_manager", mgr)
    return mgr


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    """Point the SQLite store at a throwaway tmp file with a fresh schema."""
    from app import config, db

    monkeypatch.setattr(config, "DB_PATH", tmp_path / "app.db")
    db.reset_connection()
    db.init_db()
    yield
    db.reset_connection()


@pytest.fixture
def client(models_dir, offline, reset_manager, fake_mlx, temp_db, monkeypatch):
    """A TestClient whose startup runs offline (no downloads, no real loads)
    and whose generation is stubbed so chat endpoints need no real model.

    The default chat model is pre-staged as "downloaded" so startup activates
    it (via the fake MLX loader) and backward-compatible chat works.
    """
    from fastapi.testclient import TestClient
    from app import controllers
    from app.config import MODELS
    from app import model_manager
    import app.main as main_module

    monkeypatch.setattr(main_module.model_manager, "is_online", lambda *a, **k: False)
    # controllers binds is_online at import time — patch its reference too
    monkeypatch.setattr(controllers, "is_online", lambda *a, **k: False)

    default = model_manager.default_chat_model(MODELS)
    write_fake_model(models_dir, default["slug"])

    def fake_generate(messages, max_tokens, temperature, model_ref=None):
        from app.helpers import resolve_chat_model
        resolve_chat_model(model_ref)
        return "stubbed reply"

    monkeypatch.setattr(controllers, "generate_text", fake_generate)

    with TestClient(main_module.app) as c:
        yield c

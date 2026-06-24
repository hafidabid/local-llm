import pytest

from app import model_manager as mm
from app.config import MODELS


def _entry(**over):
    base = {
        "id": "a", "repo_id": "org/a", "slug": "a",
        "role": "chat", "default": True,
    }
    base.update(over)
    return base


# ---- validate_registry ---------------------------------------------------

def test_real_registry_is_valid():
    mm.validate_registry(MODELS)  # should not raise


def test_empty_registry_rejected():
    with pytest.raises(mm.RegistryError):
        mm.validate_registry([])


def test_duplicate_ids_rejected():
    reg = [_entry(id="x"), _entry(id="x", default=False)]
    with pytest.raises(mm.RegistryError):
        mm.validate_registry(reg)


def test_unknown_role_rejected():
    with pytest.raises(mm.RegistryError):
        mm.validate_registry([_entry(role="vision")])


def test_no_default_rejected():
    with pytest.raises(mm.RegistryError):
        mm.validate_registry([_entry(default=False)])


def test_multiple_defaults_rejected():
    reg = [_entry(id="a"), _entry(id="b")]
    with pytest.raises(mm.RegistryError):
        mm.validate_registry(reg)


def test_embedding_marked_default_rejected():
    with pytest.raises(mm.RegistryError):
        mm.validate_registry([_entry(role="embedding", default=True)])


def test_missing_required_field_rejected():
    bad = _entry()
    del bad["repo_id"]
    with pytest.raises(mm.RegistryError):
        mm.validate_registry([bad])


def test_missing_optional_field_still_valid():
    entry = _entry()  # no params/quant/context_length
    mm.validate_registry([entry])


# ---- lookups -------------------------------------------------------------

def test_get_model_by_id_then_repo_id():
    assert mm.get_model("local-mlx")["id"] == "local-mlx"
    repo = MODELS[0]["repo_id"]
    assert mm.get_model(repo)["repo_id"] == repo


def test_get_model_unknown_returns_none():
    assert mm.get_model("does-not-exist") is None


def test_default_chat_model_is_chat_and_default():
    d = mm.default_chat_model(MODELS)
    assert d["role"] == "chat" and d["default"] is True


def test_embedding_model_present():
    e = mm.embedding_model(MODELS)
    assert e is not None and e["role"] == "embedding"

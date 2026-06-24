from tests.conftest import write_fake_model

from app import model_manager as mm


def _m(slug="m"):
    return {"id": "m", "repo_id": "org/m", "slug": slug, "role": "chat", "default": True}


# ---- is_downloaded / integrity ------------------------------------------

def test_complete_folder_is_downloaded(models_dir):
    write_fake_model(models_dir, "m")
    assert mm.is_downloaded(_m()) is True


def test_missing_folder_not_downloaded(models_dir):
    assert mm.is_downloaded(_m()) is False


def test_empty_folder_not_downloaded(models_dir):
    (models_dir / "m").mkdir()
    assert mm.is_downloaded(_m()) is False


def test_metadata_only_no_weights_not_downloaded(models_dir):
    write_fake_model(models_dir, "m", with_weights=False)
    assert mm.is_downloaded(_m()) is False


def test_partial_missing_tokenizer_not_downloaded(models_dir):
    write_fake_model(models_dir, "m", with_tokenizer=False)
    assert mm.is_downloaded(_m()) is False


# ---- compute_status ------------------------------------------------------

def test_status_loaded_takes_precedence(models_dir, reset_manager):
    write_fake_model(models_dir, "m")
    reset_manager._loaded["m"] = ("model", "tok")
    assert mm.compute_status(_m(), online=True) == mm.STATUS_LOADED


def test_status_downloaded(models_dir, reset_manager):
    write_fake_model(models_dir, "m")
    assert mm.compute_status(_m(), online=False) == mm.STATUS_DOWNLOADED


def test_status_available_when_online(models_dir, reset_manager):
    assert mm.compute_status(_m(), online=True) == mm.STATUS_AVAILABLE


def test_status_missing_when_offline(models_dir, reset_manager):
    assert mm.compute_status(_m(), online=False) == mm.STATUS_MISSING


def test_status_probes_when_online_unspecified(models_dir, reset_manager, monkeypatch):
    monkeypatch.setattr(mm, "is_online", lambda *a, **k: True)
    assert mm.compute_status(_m()) == mm.STATUS_AVAILABLE

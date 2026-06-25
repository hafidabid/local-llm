import logging

from tests.conftest import write_fake_model

from app import model_manager as mm


REG = [
    {"id": "a", "repo_id": "org/a", "slug": "a", "role": "chat", "default": True},
    {"id": "b", "repo_id": "org/b", "slug": "b", "role": "chat"},
]


def test_all_present_no_download(models_dir, monkeypatch):
    write_fake_model(models_dir, "a")
    write_fake_model(models_dir, "b")
    monkeypatch.setattr(mm, "is_online", lambda *a, **k: True)
    called = []
    monkeypatch.setattr(mm, "download_model", lambda m: called.append(m["id"]))

    result = mm.provision_models(REG)
    assert called == []
    assert result == {"a": mm.STATUS_DOWNLOADED, "b": mm.STATUS_DOWNLOADED}


def test_online_downloads_missing(models_dir, monkeypatch):
    monkeypatch.setattr(mm, "is_online", lambda *a, **k: True)
    downloaded = []

    def fake_dl(m):
        downloaded.append(m["id"])
        write_fake_model(models_dir, m["slug"])

    monkeypatch.setattr(mm, "download_model", fake_dl)
    result = mm.provision_models(REG)
    assert set(downloaded) == {"a", "b"}
    assert result == {"a": mm.STATUS_DOWNLOADED, "b": mm.STATUS_DOWNLOADED}


def test_offline_skips_with_warning(models_dir, monkeypatch, caplog):
    monkeypatch.setattr(mm, "is_online", lambda *a, **k: False)
    logger = logging.getLogger("test-provision")
    with caplog.at_level(logging.WARNING):
        result = mm.provision_models(REG, logger=logger)
    assert result == {"a": mm.STATUS_MISSING, "b": mm.STATUS_MISSING}
    assert "offline" in caplog.text.lower()


def test_download_model_passes_hf_token(models_dir, monkeypatch):
    import huggingface_hub
    from app import config
    from tests.conftest import write_fake_model

    captured = {}

    def fake_snap(**kwargs):
        captured.update(kwargs)
        write_fake_model(models_dir, "m")

    monkeypatch.setattr(huggingface_hub, "snapshot_download", fake_snap)
    monkeypatch.setattr(config, "HF_TOKEN", "hf_test_123")

    mm.download_model({"id": "m", "repo_id": "org/m", "slug": "m", "role": "chat"})
    assert captured["repo_id"] == "org/m"
    assert captured["token"] == "hf_test_123"


def test_download_model_token_none_when_unset(models_dir, monkeypatch):
    import huggingface_hub
    from app import config
    from tests.conftest import write_fake_model

    captured = {}
    monkeypatch.setattr(huggingface_hub, "snapshot_download",
                        lambda **kw: (captured.update(kw), write_fake_model(models_dir, "m")))
    monkeypatch.setattr(config, "HF_TOKEN", None)
    mm.download_model({"id": "m", "repo_id": "org/m", "slug": "m", "role": "chat"})
    assert captured["token"] is None  # huggingface_hub falls back to its own auth


def test_single_download_failure_does_not_abort_loop(models_dir, monkeypatch):
    monkeypatch.setattr(mm, "is_online", lambda *a, **k: True)

    def fake_dl(m):
        if m["id"] == "a":
            raise mm.DownloadError("boom")
        write_fake_model(models_dir, m["slug"])

    monkeypatch.setattr(mm, "download_model", fake_dl)
    logger = logging.getLogger("test-provision-2")
    result = mm.provision_models(REG, logger=logger)
    # a failed but b still downloaded — loop continued
    assert result == {"a": mm.STATUS_MISSING, "b": mm.STATUS_DOWNLOADED}

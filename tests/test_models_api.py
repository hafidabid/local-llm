from tests.conftest import write_fake_model

from app.config import MODELS
from app import model_manager as mm


def test_health_shape(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "active_model_id" in body and "loaded_models" in body


def test_list_models_status_and_single_active(client):
    r = client.get("/api/models")
    assert r.status_code == 200
    body = r.json()
    assert len(body["models"]) == len(MODELS)
    active = [m for m in body["models"] if m["is_active"]]
    assert len(active) == 1
    # default chat model is the active one offline (pre-staged in fixture)
    assert active[0]["id"] == mm.default_chat_model(MODELS)["id"]
    # offline + not downloaded -> missing for the others
    others = [m for m in body["models"] if not m["is_active"]]
    assert all(m["status"] in ("missing", "downloaded", "loaded") for m in others)


def test_v1_models_extended_fields(client):
    r = client.get("/v1/models")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data and all("status" in m and "repo_id" in m for m in data)
    assert any(m["is_active"] for m in data)


def test_select_unknown_model_404(client):
    r = client.post("/api/models/select", json={"model_id": "nope"})
    assert r.status_code == 404


def test_select_missing_offline_409(client, models_dir):
    # qwen is not downloaded and we are offline -> 409
    r = client.post("/api/models/select", json={"model_id": "qwen2.5-3b"})
    assert r.status_code == 409


def test_select_embedding_role_409(client):
    r = client.post("/api/models/select", json={"model_id": "bge-small-en"})
    assert r.status_code == 409


def test_select_missing_body_422(client):
    r = client.post("/api/models/select", json={})
    assert r.status_code == 422


def test_select_downloaded_model_succeeds(client, models_dir):
    # stage qwen as downloaded, then select it
    write_fake_model(models_dir, "qwen2.5-3b-instruct-4bit")
    r = client.post("/api/models/select", json={"model_id": "qwen2.5-3b"})
    assert r.status_code == 200
    assert r.json()["id"] == "qwen2.5-3b"
    assert r.json()["is_active"] is True


def test_select_over_budget_model_409(client, models_dir):
    write_fake_model(models_dir, "gemma-4-26b-a4b-it")
    r = client.post("/api/models/select", json={"model_id": "gemma-4-26b-a4b-it"})
    assert r.status_code == 409
    assert "exceeds the configured 40 GB limit" in r.json()["detail"]


def test_download_unknown_404(client):
    r = client.post("/api/models/nope/download")
    assert r.status_code == 404


def test_download_offline_409(client):
    r = client.post("/api/models/qwen2.5-3b/download")
    assert r.status_code == 409


def test_download_already_downloaded_skips(client, models_dir):
    write_fake_model(models_dir, "qwen2.5-3b-instruct-4bit")
    r = client.post("/api/models/qwen2.5-3b/download")
    assert r.status_code == 200
    assert r.json()["status"] in ("downloaded", "loaded")


# ---- chat backward compatibility ----------------------------------------

def test_chat_default_model(client):
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "hi"}]})
    assert r.status_code == 200
    assert r.json()["text"] == "stubbed reply"


def test_chat_by_repo_id(client):
    repo = mm.default_chat_model(MODELS)["repo_id"]
    r = client.post("/api/chat", json={
        "messages": [{"role": "user", "content": "hi"}],
        "model": repo,
    })
    assert r.status_code == 200


def test_chat_unknown_model_404(client):
    r = client.post("/api/chat", json={
        "messages": [{"role": "user", "content": "hi"}],
        "model": "ghost",
    })
    assert r.status_code == 404


def test_chat_embedding_model_409(client):
    r = client.post("/api/chat", json={
        "messages": [{"role": "user", "content": "hi"}],
        "model": "bge-small-en",
    })
    assert r.status_code == 409


def test_v1_chat_completions_nonstream(client):
    r = client.post("/v1/chat/completions", json={
        "messages": [{"role": "user", "content": "hi"}],
    })
    assert r.status_code == 200
    assert r.json()["choices"][0]["message"]["content"] == "stubbed reply"

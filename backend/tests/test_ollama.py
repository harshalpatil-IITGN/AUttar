"""Exercise Ollama fallback and the boundary between model output and citation reveal."""

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from backend.app.adapters import ollama
from backend.app.adapters.ollama import OllamaClient, OllamaEmbedder, OllamaError, OllamaSettings
from backend.app.domain.live_snapshot import LiveSnapshot
from backend.app.main import create_app

from test_live_citation import EXCERPT, HOST, QUESTION, snapshot_payload

SETTINGS = OllamaSettings("http://127.0.0.1:11434", "primary:8b", "fallback:3b", "embedding:latest")
DIGEST = "a" * 64


def test_dotenv_is_opt_in_and_process_values_override_it(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text(
        "AUTTAR_MODE=local\nAUTTAR_OLLAMA_URL=http://127.0.0.1:11434\n"
        "AUTTAR_LLM_MODEL=file-model:8b\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(ollama, "ROOT", tmp_path)
    for key in (*ollama.SETTINGS, "AUTTAR_LOAD_LOCAL_ENV"):
        monkeypatch.delenv(key, raising=False)
    assert OllamaSettings.load() is None
    monkeypatch.setenv("AUTTAR_LOAD_LOCAL_ENV", "1")
    monkeypatch.setenv("AUTTAR_LLM_MODEL", "shell-model:8b")
    settings = OllamaSettings.load()
    assert settings.url == "http://127.0.0.1:11434"
    assert settings.model == "shell-model:8b"


@pytest.mark.parametrize("url", ["https://example.invalid:11434", "http://127.0.0.1:11434/api",
                                 "http://name@localhost:11434"])
def test_transport_rejects_nonlocal_or_ambiguous_origins(url):
    with pytest.raises(ValueError, match="local HTTP origin"):
        OllamaClient(replace(SETTINGS, url=url))


def test_invalid_primary_output_falls_back_to_local_model(monkeypatch):
    client = OllamaClient(SETTINGS)
    attempts = []

    def request(path, body=None, **kwargs):
        if path == "/api/tags":
            return {"models": [{"name": tag, "digest": DIGEST} for tag in (SETTINGS.model, SETTINGS.fallback)]}
        assert path == "/api/chat" and body["stream"] is False
        attempts.append(body["model"])
        content = '{"choice":99}' if len(attempts) == 1 else '{"choice":1}'
        return {"done": True, "message": {"content": content}}

    monkeypatch.setattr(client, "request", request)
    assert client.choose_excerpt("debit card", [EXCERPT]) == 0
    assert attempts == [SETTINGS.model, SETTINGS.fallback]


def test_query_rejects_an_embedding_model_changed_after_snapshot(monkeypatch):
    client = OllamaClient(SETTINGS)
    embedder = OllamaEmbedder(client, 2, DIGEST)
    monkeypatch.setattr(client, "model_digest", lambda name: "b" * 64)

    with pytest.raises(OllamaError, match="changed"):
        embedder.embed("synthetic question")


def test_selector_sees_verified_excerpts_and_cannot_change_citations(snapshot_payload):
    snapshot = LiveSnapshot(snapshot_payload, approved_host=HOST)
    calls = []

    def choose(topic, excerpts):
        calls.append((topic, excerpts))
        return 99  # Invalid model choice must never cause any text to be revealed.

    client = TestClient(create_app(snapshot, choose=choose))
    guarded = client.post("/v1/chat", json={"message": QUESTION + " OTP 123456"})
    refused = client.post("/v1/chat", json={"message": QUESTION})
    assert calls == [("debit card", [EXCERPT])]
    assert all("CANNOT_FIND" in reply.text and EXCERPT not in reply.text for reply in (guarded, refused))
    assert "123456" not in guarded.text

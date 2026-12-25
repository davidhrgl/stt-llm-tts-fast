import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.registry import OPTIONS


@pytest.fixture
def client(monkeypatch):
    async def ok():
        return True, None

    for option in OPTIONS:
        monkeypatch.setattr(option, "check", ok)
    return TestClient(app)


def test_get_models_shape(client):
    response = client.get("/models")
    assert response.status_code == 200
    data = response.json()

    assert {"languages", "defaults", "stt", "llm", "tts"} <= data.keys()
    assert [lang["id"] for lang in data["languages"]] == ["es", "en"]
    assert next(lang for lang in data["languages"] if lang["default"])["id"] == "es"

    for category in ("stt", "llm", "tts"):
        assert data[category], f"{category} vacío"
        for option in data[category]:
            assert {"id", "name", "license", "languages", "available", "default_for"} <= option.keys()


def test_get_models_defaults_per_language(client):
    data = client.get("/models").json()
    assert data["defaults"]["es"] == {"stt": "whisper-small", "llm": "qwen3-4b", "tts": "piper-es"}
    assert data["defaults"]["en"]["tts"] == "piper-en"


def test_get_models_reports_unavailable_reason(client, monkeypatch):
    async def down():
        return False, "Ollama no responde"

    for option in OPTIONS:
        if option.category == "llm":
            monkeypatch.setattr(option, "check", down)

    data = client.get("/models").json()
    assert all(not o["available"] and o["reason"] == "Ollama no responde" for o in data["llm"])


NEW_OPTIONS = {
    "stt": [
        "qwen3-asr-0.6b",
        "qwen3-asr-1.7b",
        "parakeet-v3",
        "cohere-nano",
        "orukeet",
        "ribbon-1",
    ],
    "tts": ["kokoro", "supertonic"],
}


def test_get_models_lists_new_speech_models(client):
    data = client.get("/models").json()
    for category, ids in NEW_OPTIONS.items():
        by_id = {o["id"]: o for o in data[category]}
        for option_id in ids:
            option = by_id[option_id]
            assert set(option["languages"]) == {"es", "en"}
            assert option["default_for"] == []
            assert option["license"]
    licenses = {o["id"]: o["license"] for o in data["stt"] + data["tts"]}
    assert "OpenRAIL-M" in licenses["supertonic"] and "restricciones" in licenses["supertonic"]
    assert "CC-BY-4.0" in licenses["parakeet-v3"] and "atribución" in licenses["parakeet-v3"]
    assert "CC-BY-SA-4.0" in licenses["orukeet"] and "atribución" in licenses["orukeet"]
    assert "compartir igual" in licenses["orukeet"]
    assert "AGPL-3.0" in licenses["ribbon-1"] and "publicar el código" in licenses["ribbon-1"]
    assert data["defaults"]["es"] == {"stt": "whisper-small", "llm": "qwen3-4b", "tts": "piper-es"}
    assert data["defaults"]["en"] == {"stt": "whisper-small", "llm": "qwen3-4b", "tts": "piper-en"}


def test_stt_names_say_which_detect_the_language(client):
    names = {o["id"]: o["name"] for o in client.get("/models").json()["stt"]}
    detects = {i for i, name in names.items() if "detecta idioma" in name}
    assert detects == {"parakeet-v3", "orukeet", "ribbon-1"}


def test_get_models_says_which_llm_supports_tasks(client):
    data = client.get("/models").json()
    supports = {o["id"]: o["supports_tasks"] for o in data["llm"]}
    assert supports == {"qwen3-1.7b": False, "qwen3-4b": True}
    assert all(supports[data["defaults"][lang]["llm"]] for lang in ("es", "en"))

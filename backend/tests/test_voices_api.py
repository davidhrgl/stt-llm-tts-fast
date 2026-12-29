"""API de voces y opciones clonadas del catálogo, con la síntesis simulada."""

import asyncio
import json
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import main, registry, tts_qwen3, voices
from app.session import SessionManager


def wav(seconds=6.0, level=0.2):
    t = np.arange(int(seconds * voices.SAMPLE_RATE)) / voices.SAMPLE_RATE
    return voices.wav_bytes(level * np.sin(2 * np.pi * 220 * t))


@pytest.fixture
def sessions(monkeypatch):
    manager = SessionManager()
    monkeypatch.setattr(main.app.state, "sessions", manager, raising=False)
    return manager


@pytest.fixture
def client(sessions):
    return TestClient(main.app)


@pytest.fixture
def ready(monkeypatch):
    """El modelo de clonación parece descargado."""
    monkeypatch.setattr(registry, "is_apple_silicon", lambda: True)
    monkeypatch.setattr(registry, "missing_package", lambda module: None)
    monkeypatch.setattr(registry, "hf_local_path", lambda repo, filename=None: "/modelo")


def create(client, data=None, **fields):
    form = {"name": "Mi voz", "transcript": "Hola a todos.", "consent": "true", **fields}
    return client.post("/voices", data=form, files={"audio": ("voz.wav", data or wav())})


def in_session(voice_id):
    tts = SimpleNamespace(id=registry.voice_option_id(voice_id))
    return SimpleNamespace(session_id="pc-1", selection=SimpleNamespace(tts=tts))


def test_create_list_update_delete(client, voices_dir):
    response = create(client)
    assert response.status_code == 201
    voice = response.json()
    assert voice.keys() == {"id", "name", "transcript", "duration_seconds", "created_at", "model", "clips"}
    assert voice["model"] == voices.DEFAULT_CLONING_MODEL
    assert client.get("/voices").json() == [voice]

    url = f"/voices/{voice['id']}"
    assert client.patch(url, json={"transcript": "Otra cosa."}).json()["transcript"] == "Otra cosa."
    assert client.patch(url, json={"name": " "}).status_code == 422
    assert client.delete(url).status_code == 204
    assert client.get("/voices").json() == []
    assert list(voices_dir.iterdir()) == []


@pytest.mark.parametrize(
    ("kwargs", "status", "message"),
    [
        ({"consent": "false"}, 422, "permiso"),
        ({"name": ""}, 422, "nombre"),
        ({"data": wav(3)}, 422, "mínimo"),
        ({"data": b"x" * (voices.MAX_BYTES + 1)}, 413, "20 MB"),
    ],
)
def test_rejections_say_what_to_fix(client, kwargs, status, message):
    response = create(client, **kwargs)
    assert response.status_code == status
    assert message in response.json()["detail"]["message"]
    assert client.get("/voices").json() == []


def test_several_clips(client, monkeypatch):
    def post(texts, count=2):
        files = [("audio", (f"{i}.wav", wav())) for i in range(count)]
        return client.post(
            "/voices", data={"name": "Mi voz", "consent": "true", "transcript": texts}, files=files
        )

    monkeypatch.setattr(voices, "transcribe", lambda data: "Reconocido.")
    voice = post(["Uno.", "Dos."]).json()
    assert (voice["transcript"], voice["clips"], voice["duration_seconds"]) == ("Uno. Dos.", 2, 12.0)
    assert post(["Uno.", ""]).json()["transcript"] == "Uno. Reconocido."
    assert post([]).json()["transcript"] == "Reconocido. Reconocido."
    assert post(["Uno."]).status_code == 422
    assert post([], count=11).status_code == 422


def test_model_of_each_voice(client, ready, monkeypatch, voices_dir):
    other = replace(registry.CLONING_MODELS[0], id="otro", name="Otro", repo="x/otro")
    monkeypatch.setattr(registry, "CLONING_MODELS", [*registry.CLONING_MODELS, other])
    assert create(client, model="no-existe").status_code == 422
    assert client.get("/voices").json() == []

    voice = create(client, model="otro").json()
    url = f"/voices/{voice['id']}"
    assert voice["model"] == "otro"
    assert client.patch(url, json={"model": "no-existe"}).status_code == 422
    assert client.get("/voices").json() == [voice]

    used = []
    monkeypatch.setattr(registry, "hf_local_path", lambda repo, filename=None: repo)
    monkeypatch.setattr(
        tts_qwen3, "synthesize_once", lambda path, *_: used.append(path) or np.zeros(9)
    )
    assert client.post(f"{url}/speech", json={"text": "Hola"}).status_code == 200
    model = voices.DEFAULT_CLONING_MODEL
    assert client.patch(url, json={"model": model}).json()["model"] == model
    assert client.post(f"{url}/speech", json={"text": "Hola"}).status_code == 200
    assert used == ["x/otro", registry.QWEN3_TTS_REPO]


def test_voice_saved_without_model_or_with_a_removed_one(client, ready, voices_dir):
    path = voices_dir / create(client).json()["id"] / "voice.json"
    data = json.loads(path.read_text())
    del data["model"]
    path.write_text(json.dumps(data))
    assert client.get("/voices").json()[0]["model"] == voices.DEFAULT_CLONING_MODEL
    assert cloned(client)[0]["available"]

    path.write_text(json.dumps({**data, "model": "retirado"}))
    assert "elige otro" in cloned(client)[0]["reason"]
    response = client.post(f"/voices/{data['id']}/speech", json={"text": "Hola"})
    assert response.status_code == 503 and "elige otro" in response.json()["detail"]["message"]


def test_cloning_models_in_the_catalog(client, ready, monkeypatch):
    [model] = client.get("/models").json()["cloning"]
    assert model["default"] and model["available"] and model["license"] == "Apache-2.0"
    monkeypatch.setattr(registry, "hf_local_path", lambda repo, filename=None: None)
    [model] = client.get("/models").json()["cloning"]
    assert not model["available"] and "download_models" in model["reason"]


def test_unknown_voice_is_404(client):
    url = f"/voices/{'0' * 12}"
    assert client.patch(url, json={"name": "x"}).status_code == 404
    assert client.delete(url).status_code == 404
    assert client.get(f"{url}/reference").status_code == 404
    assert client.post(f"{url}/speech", json={"text": "Hola", "language": "es"}).status_code == 404


def test_voice_in_use_cannot_be_deleted(client, sessions):
    voice, other = create(client).json(), create(client).json()
    sessions._active = in_session(voice["id"])
    response = client.delete(f"/voices/{voice['id']}")
    assert response.status_code == 409 and "conversación" in response.json()["detail"]["message"]
    assert client.delete(f"/voices/{other['id']}").status_code == 204
    assert [v["id"] for v in client.get("/voices").json()] == [voice["id"]]


# ---------------------------------------------------------------- generar audio


def test_speech(client, sessions, ready, monkeypatch):
    calls = []

    def fake(model_path, voice, text, language):
        calls.append((voice.transcript, text, language))
        return np.zeros(2400, dtype=np.float32)

    monkeypatch.setattr(tts_qwen3, "synthesize_once", fake)
    url = f"/voices/{create(client).json()['id']}/speech"
    response = client.post(url, json={"text": " Buenos días. ", "language": "es"})
    assert response.status_code == 200 and response.headers["content-type"] == "audio/wav"
    assert response.content.startswith(b"RIFF")
    assert calls == [("Hola a todos.", "Buenos días.", "es")]

    assert client.post(url, json={"text": "a" * 1001}).status_code == 422
    assert client.post(url, json={"text": " … "}).status_code == 422
    assert client.post(url, json={"text": "Hola", "language": "fr"}).status_code == 422
    sessions._active = in_session("otra")
    assert client.post(url, json={"text": "Hola"}).status_code == 409
    assert len(calls) == 1


def test_reference_is_the_saved_fragment(client):
    response = client.get(f"/voices/{create(client).json()['id']}/reference")
    assert response.headers["content-type"] == "audio/wav" and response.content.startswith(b"RIFF")
    assert len(response.content) == len(wav())


def test_speech_without_model(client, ready, monkeypatch):
    monkeypatch.setattr(registry, "hf_local_path", lambda repo, filename=None: None)
    response = client.post(f"/voices/{create(client).json()['id']}/speech", json={"text": "Hola"})
    assert response.status_code == 503
    assert "download_models" in response.json()["detail"]["message"]


# ---------------------------------------------------------------- catálogo


def cloned(client):
    return [o for o in client.get("/models").json()["tts"] if o["id"].startswith("voice-")]


def test_new_voice_appears_without_restart(client, ready):
    before = client.get("/models").json()
    assert cloned(client) == []
    voice = create(client).json()
    [option] = cloned(client)
    assert option["id"] == f"voice-{voice['id']}" and option["name"] == "Mi voz (clonada)"
    assert option["available"] and set(option["languages"]) == {"es", "en"}
    assert option["default_for"] == [] and "permiso" in option["license"]
    assert client.get("/models").json()["defaults"] == before["defaults"]


def test_reason_when_the_voice_cannot_be_used(client, ready, monkeypatch, voices_dir):
    voice = create(client).json()
    (voices_dir / voice["id"] / "reference.wav").unlink()
    [option] = cloned(client)
    assert not option["available"] and "audio de esta voz" in option["reason"]

    body = {"sdp": "o", "type": "offer", "requestData": {"tts": option["id"]}}
    for option_ in registry.OPTIONS:
        monkeypatch.setattr(option_, "check", lambda: asyncio.sleep(0, (True, None)))
    response = client.post("/session", json=body)
    assert response.status_code == 422 and response.json()["detail"]["category"] == "tts"

    monkeypatch.setattr(registry, "hf_local_path", lambda repo, filename=None: None)
    assert "download_models" in cloned(client)[0]["reason"]
    monkeypatch.setattr(registry, "is_apple_silicon", lambda: False)
    assert "Apple Silicon" in cloned(client)[0]["reason"]

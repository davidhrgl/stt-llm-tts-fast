"""Generar audio con los TTS de serie: reglas de la API y, si están descargados, audio real."""

import io
import wave
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import main, registry
from app.session import SessionManager


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main.app.state, "sessions", SessionManager(), raising=False)
    return TestClient(main.app)


def fake_options(monkeypatch, calls, available=(True, None)):
    async def check():
        return available

    def speak(service, text):
        calls.append((service, text))
        return np.full(2205, 0.5, dtype=np.float32), 22050

    piper = registry.get_option("tts", "piper-es")
    option = replace(piper, check=check, create=lambda language: f"tts-{language}", speak=speak)
    monkeypatch.setattr(registry, "OPTIONS", [option])


def test_speech_with_a_catalog_voice(client, monkeypatch):
    calls = []
    fake_options(monkeypatch, calls)
    response = client.post("/speech", json={"tts": "piper-es", "text": " Hola. ", "language": "es"})
    assert response.status_code == 200 and response.headers["content-type"] == "audio/wav"
    with wave.open(io.BytesIO(response.content)) as audio:  # cada motor, a su frecuencia
        assert (audio.getframerate(), audio.getnframes()) == (22050, 2205)
    assert calls == [("tts-es", "Hola.")]


@pytest.mark.parametrize(
    ("body", "status", "message"),
    [
        ({"tts": "no-existe"}, 404, "No existe"),
        ({"tts": "voice-abc"}, 404, "No existe"),
        ({"language": "en"}, 422, "no habla"),
        ({"language": "fr"}, 422, "no está disponible"),
        ({"text": " … "}, 422, "Escribe"),
        ({"text": "a" * 1001}, 422, "1000"),
    ],
)
def test_rejections(client, monkeypatch, body, status, message):
    calls = []
    fake_options(monkeypatch, calls)
    response = client.post("/speech", json={"tts": "piper-es", "text": "Hola", **body})
    assert response.status_code == status and message in response.json()["detail"]["message"]
    assert calls == []


def test_not_downloaded_or_in_session(client, monkeypatch):
    calls = []
    body = {"tts": "piper-es", "text": "Hola"}
    fake_options(monkeypatch, calls, available=(False, "Falta la voz"))
    response = client.post("/speech", json=body)
    assert response.status_code == 503 and "Falta la voz" in response.json()["detail"]["message"]

    fake_options(monkeypatch, calls)
    main.app.state.sessions._active = SimpleNamespace()
    assert client.post("/speech", json=body).status_code == 409
    assert calls == []


def test_a_failed_synthesis_is_explained(client, monkeypatch):
    fake_options(monkeypatch, [])
    broken = replace(registry.OPTIONS[0], speak=lambda service, text: 1 / 0)
    monkeypatch.setattr(registry, "OPTIONS", [broken])
    response = client.post("/speech", json={"tts": "piper-es", "text": "Hola"})
    assert response.status_code == 500 and "otra voz" in response.json()["detail"]["message"]


def test_supertonic_gets_short_pieces():
    said = []
    service = SimpleNamespace(
        synthesize_sync=lambda text: said.append(text) or b"\x01\x00" * 10,
        _tts=SimpleNamespace(sample_rate=44100),
    )
    samples, rate = registry.supertonic_speak(service, ("palabra sin pausas " * 60)[:1000])
    assert rate == 44100 and len(samples) > 10 * len(said) > 10
    assert max(map(len, said)) <= 200


CASES = [(o.id, lang) for o in registry.OPTIONS if o.category == "tts" for lang in o.languages]


@pytest.mark.parametrize(("tts", "language"), CASES)
def test_real_audio(client, tts, language):
    text = {"es": "Hola. Esto es una prueba.", "en": "Hello. This is a test."}[language]
    response = client.post("/speech", json={"tts": tts, "text": text, "language": language})
    if response.status_code == 503:
        pytest.skip(response.json()["detail"]["message"])
    assert response.status_code == 200
    with wave.open(io.BytesIO(response.content)) as audio:
        samples = np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2")
        assert 1 < audio.getnframes() / audio.getframerate() < 10
    assert np.abs(samples).max() > 1000

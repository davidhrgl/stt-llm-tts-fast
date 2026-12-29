"""Síntesis por partes y cancelación, con un modelo falso en el hilo real de MLX."""

import asyncio
import threading

import numpy as np
from pipecat.frames.frames import ErrorFrame, TTSAudioRawFrame

from app import tts_qwen3
from app.stt_mlx import MLX_EXECUTOR
from app.tts_qwen3 import ClonedVoiceTTSService
from app.voices import Voice

VOICE = Voice("a" * 12, "Mi voz", "Hola.", 6.0, "2026-01-01", "2026-01-01")


class FakeCloner:
    """Entrega partes; tras la primera espera a que la prueba le deje seguir."""

    def __init__(self, parts=3, fail=False):
        self.parts, self.fail = parts, fail
        self.go_on = threading.Event()
        self.produced = 0
        self.calls = []

    def stream(self, text, language):
        self.calls.append((text, language))
        if self.fail:
            raise RuntimeError("boom")
        for i in range(self.parts):
            if i == 1:
                self.go_on.wait(5)
            self.produced += 1
            yield np.full(100, 0.5, dtype=np.float32)


def make(monkeypatch, cloner):
    monkeypatch.setattr(ClonedVoiceTTSService, "_load", lambda self, path, voice: cloner)
    return ClonedVoiceTTSService(model_path="/modelo", voice=VOICE, language="es")


async def test_first_audio_arrives_before_the_end(monkeypatch):
    cloner = FakeCloner()
    frames = make(monkeypatch, cloner).run_tts("Hola.", "c1")
    first = await asyncio.wait_for(anext(frames), 2)
    assert isinstance(first, TTSAudioRawFrame) and first.sample_rate == 24000
    assert cloner.produced == 1
    cloner.go_on.set()
    assert len([f async for f in frames]) == 2
    assert cloner.calls == [("Hola.", "es")]


async def test_interruption_frees_the_mlx_thread(monkeypatch):
    cloner = FakeCloner(parts=1000)
    service = make(monkeypatch, cloner)
    started = asyncio.Event()

    async def speak():
        async for _ in service.run_tts("Una frase larga.", "c1"):
            started.set()

    task = asyncio.create_task(speak())
    await asyncio.wait_for(started.wait(), 2)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    cloner.go_on.set()
    # El hilo atiende lo siguiente (p. ej. un STT) sin sintetizar el resto.
    assert await asyncio.wait_for(asyncio.wrap_future(MLX_EXECUTOR.submit(lambda: "libre")), 2)
    assert cloner.produced == 2


async def test_failure_is_reported_without_audio(monkeypatch):
    service = make(monkeypatch, FakeCloner(fail=True))
    frames = [f async for f in service.run_tts("Hola.", "c1")]
    assert len(frames) == 1 and isinstance(frames[0], ErrorFrame) and "boom" in frames[0].error


def test_length_limit_grows_with_the_text():
    assert tts_qwen3.max_tokens("Hola.") < 100 < tts_qwen3.max_tokens("a" * 200) < 4096


def test_split_text_by_sentences():
    assert tts_qwen3.split_text("Hola. ¿Qué tal?\n\nBien.") == ["Hola. ¿Qué tal? Bien."]
    text = " ".join(f"Esta es la frase número {i} del texto." for i in range(20))
    pieces = tts_qwen3.split_text(text)
    assert " ".join(pieces) == text and all(len(p) <= 200 and p.endswith(".") for p in pieces)
    for long in ("palabra " * 60, "uno, dos, " * 50, "a" * 450):
        pieces = tts_qwen3.split_text(long)
        assert all(0 < len(p) <= 200 for p in pieces)
        assert "".join(pieces).replace(" ", "") == long.replace(" ", "")


def test_long_text_says_every_piece(monkeypatch):
    cloner = FakeCloner(parts=1)
    monkeypatch.setattr(tts_qwen3, "VoiceCloner", lambda path, voice: cloner)
    audio = tts_qwen3.synthesize_once("/modelo", VOICE, "Una frase. " * 40, "es")
    assert len(cloner.calls) == 3
    assert len(audio) == 3 * 100 + 2 * 6000

"""Transcripción parcial: qué se emite mientras el usuario habla, con un modelo falso."""

import asyncio
import threading
from types import SimpleNamespace

import pytest
from pipecat.frames.frames import (
    ErrorFrame,
    InputAudioRawFrame,
    InterimTranscriptionFrame,
    TranscriptionFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.tests.utils import SleepFrame, run_test

from app import registry, stt_segmented
from app.metrics import TurnTimer, make_observer
from app.pipeline import use_partials
from app.stt_mlx import MLX_EXECUTOR, MLXSegmentedSTTService
from app.stt_sherpa import RibbonSTTService


class FakeSTT(MLXSegmentedSTTService):
    def _load(self):
        self.calls = 0
        self.fail_partials = False
        self.gate = None  # si está, los parciales esperan aquí
        return "modelo"

    def _transcribe(self, audio, language):
        self.calls += 1
        if self._open_segment is None:
            return "texto definitivo"
        if self.fail_partials:
            raise RuntimeError("boom")
        if self.gate:
            self.gate.wait(2)
        return f"parcial {self.calls}"


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(stt_segmented, "FIRST_PARTIAL_SECS", 0.05)
    monkeypatch.setattr(stt_segmented, "PARTIAL_INTERVAL_SECS", 0.05)


def make(partials=True):
    stt = FakeSTT(model_path="/tmp/modelo", language="es")
    stt.partials = partials
    return stt


AUDIO = InputAudioRawFrame(b"\x01\x00" * 1600, 16000, 1)


async def speak(stt, *, after=0.2, seconds=0.3):
    down, up = await run_test(
        stt,
        frames_to_send=[
            VADUserStartedSpeakingFrame(),
            AUDIO,
            SleepFrame(seconds),
            VADUserStoppedSpeakingFrame(),
            SleepFrame(after),
        ],
    )
    texts = [f for f in down if isinstance(f, (InterimTranscriptionFrame, TranscriptionFrame))]
    return texts, [f for f in (*down, *up) if isinstance(f, ErrorFrame)]


async def test_partials_come_before_the_final():
    texts, errors = await speak(make())
    assert len(texts) >= 3 and not errors
    assert all(isinstance(f, InterimTranscriptionFrame) for f in texts[:-1])
    assert isinstance(texts[-1], TranscriptionFrame) and texts[-1].text == "texto definitivo"
    assert texts[-1].finalized


async def test_a_late_partial_is_dropped():
    stt = make()
    stt.gate = threading.Event()
    threading.Timer(0.4, stt.gate.set).start()  # termina después del fin de voz
    texts, _ = await speak(stt, seconds=0.15, after=0.6)
    assert [type(f) for f in texts] == [TranscriptionFrame]


async def test_a_failed_partial_does_not_break_the_turn():
    stt = make()
    stt.fail_partials = True
    texts, errors = await speak(stt)
    assert [f.text for f in texts] == ["texto definitivo"] and not errors


async def test_off_by_default_and_on_long_segments(monkeypatch):
    stt = make(partials=False)
    assert len((await speak(stt))[0]) == 1 and stt.calls == 1
    monkeypatch.setattr(stt_segmented, "MAX_PARTIAL_SECS", 0.01)
    stt = make()
    assert len((await speak(stt))[0]) == 1 and stt.calls == 1


async def test_partials_do_not_count_in_the_metrics():
    timer = TurnTimer(language="es", models={})
    observer = make_observer(timer, lambda record: asyncio.sleep(0))
    timer.user_stopped_speaking(100.0, 0.2)
    pushed = SimpleNamespace(frame=InterimTranscriptionFrame("hola", "", "0"))
    await observer.on_push_frame(pushed)
    assert timer._turn.transcript is None


def test_when_partials_are_used():
    def selection(stt, tts):
        return SimpleNamespace(
            stt=registry.get_option("stt", stt), tts=SimpleNamespace(id=tts)
        )

    mlx, cpu = SimpleNamespace(executor=MLX_EXECUTOR), SimpleNamespace(executor=RibbonSTTService.executor)
    assert use_partials(selection("cohere-nano", "piper-es"), mlx)
    assert not use_partials(selection("cohere-nano", "voice-abc"), mlx)
    assert use_partials(selection("ribbon-1", "voice-abc"), cpu)
    assert not use_partials(selection("whisper-small", "piper-es"), object())

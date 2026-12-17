import numpy as np
from pipecat.frames.frames import ErrorFrame, TranscriptionFrame
from pipecat.transcriptions.language import Language

from app.stt_mlx import MLXSegmentedSTTService, pcm16_to_float


class FakeSTT(MLXSegmentedSTTService):
    def _load(self):
        return "modelo"

    def _transcribe(self, audio, language):
        self.received = (audio, language)
        if self.fail:
            raise RuntimeError("boom")
        return self.reply


def make(reply=" hola ", fail=False):
    stt = FakeSTT(model_path="/tmp/modelo", language="es")
    stt.reply, stt.fail = reply, fail
    return stt


def pcm(samples):
    return (np.array(samples, dtype=np.float32) * 32767).astype(np.int16).tobytes()


def test_pcm16_to_float():
    out = pcm16_to_float(pcm([0.0, 0.5, -0.5]))
    assert out.dtype == np.float32
    assert np.allclose(out, [0.0, 0.5, -0.5], atol=1e-3)


def test_receives_raw_pcm_at_16khz():
    stt = make()
    assert stt.wants_wav_segments is False
    assert stt.segment_sample_rate == 16000
    assert stt._model == "modelo"


async def collect(stt, audio):
    return [f async for f in stt.run_stt(audio)]


async def test_transcription_frame_with_session_language():
    stt = make()
    frames = await collect(stt, pcm([0.1] * 1600))
    assert len(frames) == 1
    frame = frames[0]
    assert isinstance(frame, TranscriptionFrame)
    assert frame.text == "hola"
    assert frame.language == Language("es")
    assert stt.received[1] == "es"
    assert stt.received[0].dtype == np.float32


async def test_empty_text_yields_nothing():
    assert await collect(make(reply="  "), pcm([0.0] * 1600)) == []


async def test_model_error_yields_error_frame():
    frames = await collect(make(fail=True), pcm([0.0] * 1600))
    assert len(frames) == 1 and isinstance(frames[0], ErrorFrame)


def test_release_mlx_memory_runs_without_error():
    from app.stt_mlx import release_mlx_memory

    release_mlx_memory()
    release_mlx_memory(wait=False)

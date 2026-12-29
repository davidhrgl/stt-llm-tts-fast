import io

import av
import numpy as np
import pytest

from app import voices
from app.voices import SAMPLE_RATE, VoiceError, VoiceNotFound


def tone(seconds, level=0.2):
    t = np.arange(int(seconds * SAMPLE_RATE)) / SAMPLE_RATE
    return (level * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def wav(seconds=6, level=0.2):
    return voices.wav_bytes(tone(seconds, level))


def create(data=None, transcript="Hola a todos.", name="Mi voz", consent=True):
    return voices.create_voice(name, [(data or wav(), transcript)], consent=consent)


def encode(container, codec, rate):
    """El mismo tono en otro formato, como lo graba un navegador."""
    buffer = io.BytesIO()
    with av.open(buffer, "w", format=container) as out:
        stream = out.add_stream(codec, rate=rate, layout="mono")
        frame = av.AudioFrame.from_ndarray(tone(6).reshape(1, -1), format="flt", layout="mono")
        frame.sample_rate = SAMPLE_RATE
        resampler = av.AudioResampler(stream.format, "mono", rate, frame_size=stream.frame_size)
        for part in [*resampler.resample(frame), *resampler.resample(None)]:
            out.mux(stream.encode(part))
        out.mux(stream.encode(None))
    return buffer.getvalue()


def test_create_survives_reload():
    voice = create()
    assert voices.list_voices() == [voice]
    assert voice.duration_seconds == 6.0
    assert "consent_at" not in voice.to_dict() and voice.consent_at
    samples = voices.read_wav(voice.reference)
    assert np.allclose(samples, tone(6), atol=1e-3)


@pytest.mark.parametrize(
    ("container", "codec", "rate"),
    [("webm", "libopus", 48000), ("ipod", "aac", 44100), ("mp3", "libmp3lame", 44100)],
)
def test_browser_and_file_formats(container, codec, rate):
    voice = create(encode(container, codec, rate))
    assert voice.duration_seconds == pytest.approx(6, abs=0.2)


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (wav(3), "mínimo 5"),
        (wav(45), "máximo 30"),
        (wav(level=0.001), "más cerca"),
        (wav(level=3), "saturado"),
        (b"esto no es audio" * 100, "No se pudo leer"),
        (b"#EXTM3U\n#EXTINF:9,\n/etc/hosts\n#EXT-X-ENDLIST\n", "No se pudo leer"),
        (b"", "No se pudo leer"),
    ],
)
def test_bad_audio_is_rejected_and_nothing_is_saved(voices_dir, data, message):
    with pytest.raises(VoiceError, match=message):
        voices.create_voice("Mi voz", [(data, "Hola.")], consent=True)
    assert not voices_dir.exists()


def test_consent_and_name_are_required():
    with pytest.raises(VoiceError, match="permiso"):
        create(consent=False)
    with pytest.raises(VoiceError, match="nombre"):
        create(name="  ")
    assert voices.list_voices() == []


def test_transcribes_only_when_text_is_missing(monkeypatch):
    monkeypatch.setattr(voices, "transcribe", lambda data: "Texto reconocido.")
    assert create().transcript == "Hola a todos."
    assert create(transcript=" ").transcript == "Texto reconocido."
    monkeypatch.setattr(voices, "transcribe", lambda data: "")
    with pytest.raises(VoiceError, match="ninguna palabra"):
        create(transcript="")


def test_several_clips_become_one_voice(monkeypatch):
    monkeypatch.setattr(voices, "transcribe", lambda data: "Dos.")
    clips = [(wav(6, 0.1), "Uno."), (wav(7, 0.3), " "), (wav(8), "Tres.")]
    voice = voices.create_voice("Mi voz", clips, consent=True)
    assert (voice.transcript, voice.duration_seconds, voice.clips) == ("Uno. Dos. Tres.", 21.0, 3)
    samples = voices.read_wav(voice.reference)
    assert len(samples) == int(21.6 * SAMPLE_RATE)  # con una pausa entre audios
    assert np.abs(samples[: 6 * SAMPLE_RATE]).max() == pytest.approx(0.1, abs=0.01)
    assert np.abs(samples[7 * SAMPLE_RATE : 13 * SAMPLE_RATE]).max() == pytest.approx(0.3, abs=0.01)


def test_says_which_clip_is_wrong(voices_dir):
    with pytest.raises(VoiceError, match="Audio 2: .*mínimo 5"):
        voices.create_voice("Mi voz", [(wav(), "a"), (wav(3), "b"), (wav(), "c")], consent=True)
    with pytest.raises(VoiceError, match="suman 56 s: el máximo es 50"):
        voices.create_voice("Mi voz", [(wav(28), "a"), (wav(28), "b")], consent=True)
    assert not voices_dir.exists()


def test_update_and_delete(voices_dir):
    voice = create()
    voices.update_voice(voice.id, transcript="Corregido.")
    assert voices.get_voice(voice.id).transcript == "Corregido."
    assert voices.get_voice(voice.id).name == "Mi voz"
    with pytest.raises(VoiceError):
        voices.update_voice(voice.id, transcript=" ")
    voices.delete_voice(voice.id)
    assert list(voices_dir.iterdir()) == []


@pytest.mark.parametrize("voice_id", ["../otra", "..", "", "ABCDEF123456", "0" * 12])
def test_unknown_or_unsafe_ids(voice_id):
    for action in (voices.get_voice, voices.delete_voice, voices.update_voice):
        with pytest.raises(VoiceNotFound):
            action(voice_id)


def test_failed_write_leaves_nothing(monkeypatch, voices_dir):
    def fail(folder, voice):
        raise OSError("disco lleno")

    monkeypatch.setattr(voices, "_write_json", fail)
    with pytest.raises(OSError):
        create()
    assert list(voices_dir.iterdir()) == []


def test_unreadable_voice_does_not_break_the_list(voices_dir):
    voice = create()
    broken = voices_dir / ("a" * 12)
    broken.mkdir()
    (broken / "voice.json").write_text("{")
    assert voices.list_voices() == [voice]


def test_transcribes_real_speech():
    """Whisper y Piper reales; se omite si no están descargados."""
    from faster_whisper.utils import download_model

    from app.registry import PIPER_DIR

    model = PIPER_DIR / "es_MX-claude-high.onnx"
    try:
        download_model("small", local_files_only=True)
    except Exception:  # noqa: BLE001
        pytest.skip("Whisper small no está descargado")
    if not model.exists():
        pytest.skip("Falta la voz de Piper")
    from piper import PiperVoice

    buffer = io.BytesIO()
    with voices.wave.open(buffer, "wb") as out:
        PiperVoice.load(model).synthesize_wav("La reunión empieza a las nueve de la mañana.", out)
    assert "reunión empieza" in voices.transcribe(buffer.getvalue())

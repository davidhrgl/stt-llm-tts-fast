"""Voces clonadas: cada una es un fragmento de audio y su transcripción en disco.

`voices/<id>/` contiene `reference.wav` (mono, 24 kHz, 16 bits) y `voice.json`. No se
entrena ningún modelo: el TTS usa el fragmento como referencia en cada síntesis
(`app/tts_qwen3.py`). La carpeta está fuera de git porque la voz es un dato biométrico.
"""

from __future__ import annotations

import io
import json
import re
import secrets
import shutil
import wave
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from loguru import logger

VOICES_DIR = Path(__file__).resolve().parent.parent / "voices"
# Vive aquí y no en `registry` porque también es el modelo de las voces guardadas sin él.
DEFAULT_CLONING_MODEL = "qwen3-tts-0.6b"
SAMPLE_RATE = 24000  # la frecuencia de Qwen3-TTS
MIN_SECS, MAX_SECS = 5, 30
# Todos los audios juntos. Con 54 s la síntesis ya no va más rápido que la voz (medido).
MAX_TOTAL_SECS = 50
CLIP_GAP_SECS = 0.3
MAX_BYTES = 20 * 1024 * 1024
MAX_NAME_CHARS = 40
MAX_TRANSCRIPT_CHARS = 1000
MIN_RMS = 0.01
# Una grabación limpia apenas toca el máximo; una saturada se queda pegada a él.
CLIP_LEVEL, MAX_CLIPPED = 0.99, 0.002
# Al parar a los 30 s, el navegador puede entregar unas décimas de más.
DURATION_MARGIN_SECS = 0.5
# Contenedores admitidos: FFmpeg también lee listas que apuntan a otros archivos.
FORMATS = "wav,mp3,mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,ogg,flac,aac"
ID_PATTERN = re.compile(r"[0-9a-f]{12}")


class VoiceError(ValueError):
    """El fragmento o los datos no sirven; el mensaje dice qué corregir."""


class VoiceNotFound(LookupError):
    pass


@dataclass(frozen=True)
class Voice:
    id: str
    name: str
    transcript: str
    duration_seconds: float
    created_at: str
    consent_at: str
    model: str = DEFAULT_CLONING_MODEL  # id en `registry.CLONING_MODELS`
    clips: int = 1  # audios unidos en `reference.wav`

    @property
    def reference(self) -> Path:
        return VOICES_DIR / self.id / "reference.wav"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        del data["consent_at"]
        return data


# ---------------------------------------------------------------- audio


def decode(data: bytes, rate: int = SAMPLE_RATE) -> np.ndarray:
    """Audio en mono y float32. Deja de leer al superar la duración máxima."""
    import av

    limit = int((MAX_SECS + DURATION_MARGIN_SECS) * rate)
    parts, total = [], 0
    try:
        resampler = av.AudioResampler(format="flt", layout="mono", rate=rate)
        with av.open(io.BytesIO(data), options={"format_whitelist": FORMATS}) as container:
            if not container.streams.audio:
                raise VoiceError("El archivo no contiene audio")
            for frame in container.decode(audio=0):
                for out in resampler.resample(frame):
                    parts.append(out.to_ndarray()[0])
                    total += len(parts[-1])
                if total > limit:
                    raise VoiceError(f"El fragmento es demasiado largo: máximo {MAX_SECS} segundos")
            parts += [out.to_ndarray()[0] for out in resampler.resample(None)]
    except (av.FFmpegError, ValueError) as err:
        if isinstance(err, VoiceError):
            raise
        raise VoiceError("No se pudo leer el archivo como audio: usa WAV, MP3, M4A o WebM") from err
    return np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32)


def validate(samples: np.ndarray) -> None:
    duration = len(samples) / SAMPLE_RATE
    if duration < MIN_SECS:
        raise VoiceError(
            f"El fragmento es demasiado corto ({duration:.1f} s): mínimo {MIN_SECS} segundos"
        )
    if duration > MAX_SECS + DURATION_MARGIN_SECS:
        raise VoiceError(f"El fragmento es demasiado largo: máximo {MAX_SECS} segundos")
    if float(np.sqrt(np.mean(samples**2))) < MIN_RMS:
        raise VoiceError("Casi no se oye la voz: graba más cerca del micrófono")
    if float(np.mean(np.abs(samples) >= CLIP_LEVEL)) > MAX_CLIPPED:
        raise VoiceError(
            "El audio está saturado: graba con menos volumen o más lejos del micrófono"
        )


def wav_bytes(samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(sample_rate)
        out.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return buffer.getvalue()


def read_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as source:
        pcm = source.readframes(source.getnframes())
    return np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768


def transcribe(data: bytes) -> str:
    """Lo que se dice en el fragmento, con Whisper small en CPU; detecta el idioma."""
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model

    try:
        path = download_model("small", local_files_only=True)
    except Exception as err:  # noqa: BLE001 - faster-whisper lanza varios tipos
        raise VoiceError(
            "Escribe lo que dice el audio, o descarga Whisper para transcribirlo: "
            "`uv run python -m scripts.download_models --only whisper-small`"
        ) from err
    model = WhisperModel(path, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(decode(data, 16000), vad_filter=True)
    return " ".join(s.text.strip() for s in segments).strip()


# ---------------------------------------------------------------- perfiles


def _clean_name(name: str) -> str:
    name = " ".join(name.split())
    if not name:
        raise VoiceError("Ponle un nombre a la voz")
    if len(name) > MAX_NAME_CHARS:
        raise VoiceError(f"El nombre es demasiado largo: máximo {MAX_NAME_CHARS} caracteres")
    return name


def _clean_transcript(text: str) -> str:
    text = " ".join(text.split())
    if not text:
        raise VoiceError("La transcripción no puede quedar vacía")
    if len(text) > MAX_TRANSCRIPT_CHARS:
        raise VoiceError(
            f"La transcripción es demasiado larga: máximo {MAX_TRANSCRIPT_CHARS} caracteres"
        )
    return text


def _write_json(folder: Path, voice: Voice) -> None:
    partial = folder / "voice.json.part"
    partial.write_text(json.dumps(asdict(voice), ensure_ascii=False, indent=2), encoding="utf-8")
    partial.replace(folder / "voice.json")


def _in_clip(err: VoiceError, position: int, clips: list) -> VoiceError:
    return VoiceError(f"Audio {position}: {err}") if len(clips) > 1 else err


def _join(audios: list[np.ndarray]) -> np.ndarray:
    gap = np.zeros(int(CLIP_GAP_SECS * SAMPLE_RATE), dtype=np.float32)
    parts = [part for audio in audios for part in (gap, audio)]
    return np.concatenate(parts[1:])


def create_voice(
    name: str,
    clips: list[tuple[bytes, str]],
    *,
    consent: bool,
    model: str = DEFAULT_CLONING_MODEL,
) -> Voice:
    """Une los audios, cada uno con su texto (vacío: se transcribe), y guarda la voz. Bloqueante."""
    if not consent:
        raise VoiceError("Confirma que la voz es tuya o que tienes permiso para usarla")
    name = _clean_name(name)
    audios = []
    for position, (data, _) in enumerate(clips, 1):
        try:
            samples = decode(data)
            validate(samples)
        except VoiceError as err:
            raise _in_clip(err, position, clips) from err
        audios.append(samples)
    duration = sum(map(len, audios)) / SAMPLE_RATE
    if duration > MAX_TOTAL_SECS + DURATION_MARGIN_SECS:
        raise VoiceError(f"Los audios suman {duration:.0f} s: el máximo es {MAX_TOTAL_SECS}")
    # Transcribir es lo lento: solo cuando ya se sabe que todos los audios valen.
    texts = []
    for position, (data, text) in enumerate(clips, 1):
        text = text.strip() or transcribe(data)
        if not text:
            raise _in_clip(
                VoiceError("No se reconoció ninguna palabra: usa otro audio o escribe lo que dice"),
                position,
                clips,
            )
        texts.append(text)
    now = datetime.now(UTC).isoformat(timespec="seconds")
    voice = Voice(
        id=secrets.token_hex(6),
        name=name,
        transcript=_clean_transcript(" ".join(texts)),
        duration_seconds=round(duration, 1),
        created_at=now,
        consent_at=now,
        model=model,
        clips=len(clips),
    )
    # Se escribe con otro nombre y se renombra: un fallo no deja una voz a medias.
    partial = VOICES_DIR / f".{voice.id}.part"
    partial.mkdir(parents=True)
    try:
        (partial / "reference.wav").write_bytes(wav_bytes(_join(audios)))
        _write_json(partial, voice)
        partial.rename(VOICES_DIR / voice.id)
    except BaseException:
        shutil.rmtree(partial, ignore_errors=True)
        raise
    return voice


def get_voice(voice_id: str) -> Voice:
    if not ID_PATTERN.fullmatch(voice_id):  # también impide salir de la carpeta
        raise VoiceNotFound(voice_id)
    try:
        data = json.loads((VOICES_DIR / voice_id / "voice.json").read_text(encoding="utf-8"))
        return Voice(**{**data, "id": voice_id})
    except FileNotFoundError as err:
        raise VoiceNotFound(voice_id) from err


def list_voices() -> list[Voice]:
    """Las voces, de la más antigua a la más reciente."""
    if not VOICES_DIR.is_dir():
        return []
    voices = []
    for folder in VOICES_DIR.iterdir():
        if not ID_PATTERN.fullmatch(folder.name):
            continue
        try:
            voices.append(get_voice(folder.name))
        except (VoiceNotFound, ValueError, TypeError) as err:
            logger.warning("Voz {} ilegible: {}", folder.name, err)
    return sorted(voices, key=lambda v: (v.created_at, v.id))


def update_voice(
    voice_id: str,
    name: str | None = None,
    transcript: str | None = None,
    model: str | None = None,
) -> Voice:
    voice = get_voice(voice_id)
    if name is not None:
        voice = replace(voice, name=_clean_name(name))
    if transcript is not None:
        voice = replace(voice, transcript=_clean_transcript(transcript))
    if model is not None:
        voice = replace(voice, model=model)
    _write_json(VOICES_DIR / voice_id, voice)
    return voice


def delete_voice(voice_id: str) -> None:
    get_voice(voice_id)
    shutil.rmtree(VOICES_DIR / voice_id)

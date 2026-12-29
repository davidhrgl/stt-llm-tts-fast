"""TTS con una voz clonada: Qwen3-TTS 0.6B Base con MLX (GPU de Apple Silicon).

El modelo recibe en cada frase el fragmento de la voz y su transcripción, y entrega el
audio por partes, así que empieza a sonar antes de terminar la síntesis. Comparte con
los STT de MLX el hilo único de `app/stt_mlx.py`: por eso una síntesis interrumpida se
detiene entre partes, para no retrasar la transcripción siguiente.
"""

from __future__ import annotations

import asyncio
import re
import threading
from collections.abc import AsyncGenerator, AsyncIterator, Iterator
from pathlib import Path
from typing import Any

import numpy as np
from loguru import logger
from pipecat.frames.frames import ErrorFrame, Frame
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService

from app.stt_mlx import MLX_EXECUTOR
from app.tts_supertonic import float_to_pcm16
from app.voices import SAMPLE_RATE, Voice, read_wav

# Con «es» el modelo no falla: ignora el idioma en silencio.
LANGUAGE_NAMES = {"es": "spanish", "en": "english"}
STREAMING_INTERVAL_SECS = 0.32
# Textos sueltos: trozos cortos, porque con uno largo de una vez pierde estabilidad.
MAX_PIECE_CHARS = 200
PIECE_PAUSE_SECS = 0.25


def max_tokens(text: str) -> int:
    """Límite de duración, por si el modelo no encuentra el final de la frase.

    Genera 12,5 pasos por segundo de audio y hablar gasta ~0,8 por letra: es un
    margen de más del triple. Por defecto serían 4096 pasos (más de 5 minutos).
    """
    return 60 + 3 * len(text)


class VoiceCloner:
    """Modelo cargado con una voz. Crear y usar siempre en `MLX_EXECUTOR`."""

    def __init__(self, model_path: str, voice: Voice):
        import mlx.core as mx
        from mlx_audio.tts.utils import load_model

        self._reference = mx.array(read_wav(voice.reference))
        self._transcript = voice.transcript
        self._model = load_model(Path(model_path))

    def stream(self, text: str, language: str) -> Iterator[np.ndarray]:
        import mlx.core as mx

        try:
            for result in self._model.generate(
                text=text,
                ref_audio=self._reference,
                ref_text=self._transcript,
                lang_code=LANGUAGE_NAMES[language],
                max_tokens=max_tokens(text),
                stream=True,
                streaming_interval=STREAMING_INTERVAL_SECS,
            ):
                yield np.array(result.audio, dtype=np.float32)
        finally:
            # MLX guarda la memoria de trabajo de cada frase; sin esto crece varios GB.
            mx.clear_cache()


def split_text(text: str) -> list[str]:
    """Trozos de hasta `MAX_PIECE_CHARS`, cortados al final de una frase si se puede."""
    pieces: list[str] = []
    for sentence in re.split(r"(?<=[.!?…])\s+|\n+", text):
        sentence = sentence.strip()
        while len(sentence) > MAX_PIECE_CHARS:  # frase larguísima: por una coma o un espacio
            window = sentence[:MAX_PIECE_CHARS]
            cut = window.rfind(", ") + 1 or window.rfind(" ") + 1 or MAX_PIECE_CHARS
            pieces.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if not sentence:
            continue
        if pieces and len(pieces[-1]) + 1 + len(sentence) <= MAX_PIECE_CHARS:
            pieces[-1] += f" {sentence}"
        else:
            pieces.append(sentence)
    return pieces


def synthesize_once(model_path: str, voice: Voice, text: str, language: str) -> np.ndarray:
    """Carga el modelo, dice un texto y lo suelta. Usar en `MLX_EXECUTOR`."""
    cloner = VoiceCloner(model_path, voice)
    pause = np.zeros(int(SAMPLE_RATE * PIECE_PAUSE_SECS), dtype=np.float32)
    parts: list[np.ndarray] = []
    for piece in split_text(text):
        if parts:
            parts.append(pause)
        parts += cloner.stream(piece, language)
    return np.concatenate(parts)


class ClonedVoiceTTSService(TTSService):
    def __init__(self, *, model_path: str, voice: Voice, language: str, **kwargs: Any):
        super().__init__(
            settings=TTSSettings(model="qwen3-tts-0.6b", voice=voice.id, language=None), **kwargs
        )
        self._language = language
        self._cloner = MLX_EXECUTOR.submit(self._load, model_path, voice).result()

    def _load(self, model_path: str, voice: Voice) -> VoiceCloner:
        return VoiceCloner(model_path, voice)

    def can_generate_metrics(self) -> bool:
        return True

    async def stream_pcm(self, text: str, cancel: threading.Event) -> AsyncIterator[bytes]:
        """PCM de 16 bits según sale del hilo de MLX; `cancel` detiene la síntesis."""
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[bytes | None] = asyncio.Queue()

        def work() -> None:
            if cancel.is_set():  # interrumpida mientras esperaba el hilo
                return
            for samples in self._cloner.stream(text, self._language):
                if cancel.is_set():
                    return
                loop.call_soon_threadsafe(queue.put_nowait, float_to_pcm16(samples))

        future = loop.run_in_executor(MLX_EXECUTOR, work)
        future.add_done_callback(lambda _: queue.put_nowait(None))
        while (chunk := await queue.get()) is not None:
            yield chunk
        await future  # si la síntesis falló, lanza aquí su error

    async def warm_up(self) -> None:
        """Compila los kernels y deja codificado el fragmento de la voz."""
        async for _ in self.stream_pcm("Hola.", threading.Event()):
            pass

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        cancel = threading.Event()
        try:
            await self.start_tts_usage_metrics(text)
            async for frame in self._stream_audio_frames_from_iterator(
                self.stream_pcm(text, cancel), in_sample_rate=SAMPLE_RATE, context_id=context_id
            ):
                await self.stop_ttfb_metrics()
                yield frame
        except Exception as e:  # noqa: BLE001 - cualquier fallo del modelo se informa igual
            logger.error(f"{self} exception: {e}")
            yield ErrorFrame(error=f"Error al sintetizar: {e}")
        finally:
            cancel.set()  # al interrumpir, el hilo de MLX queda libre tras la parte en curso
            logger.debug(f"{self}: Finished TTS [{text}]")
            await self.stop_ttfb_metrics()

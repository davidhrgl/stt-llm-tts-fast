"""Base de los servicios de STT locales que transcriben por segmentos.

Pipecat entrega cada segmento de voz detectado por el VAD como PCM de 16 bits a
16 kHz; se transcribe en un hilo y se devuelve un `TranscriptionFrame` con el
idioma de la sesión. Es el mismo patrón que `WhisperSTTServiceMLX`.

Los modelos se cargan desde una ruta local (ver `scripts/download_models.py`):
crear el servicio no descarga nada.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import numpy as np
from loguru import logger
from pipecat.frames.frames import ErrorFrame, Frame, TranscriptionFrame
from pipecat.services.settings import STTSettings
from pipecat.services.stt_service import SegmentedSTTService
from pipecat.transcriptions.language import Language
from pipecat.utils.time import time_now_iso8601
from pipecat.utils.tracing.service_decorators import traced_stt

SAMPLE_RATE = 16000


def pcm16_to_float(audio: bytes) -> np.ndarray:
    """PCM de 16 bits con signo → float32 en [-1, 1]."""
    return np.frombuffer(audio, dtype=np.int16).astype(np.float32) / 32768.0


class LocalSegmentedSTTService(SegmentedSTTService):
    """Carga un modelo local y transcribe cada segmento en el hilo de `executor`.

    Las subclases definen `executor` e implementan `_load()` y
    `_transcribe(audio, language)`.
    """

    executor: ThreadPoolExecutor

    def __init__(self, *, model_path: str, language: str, **kwargs: Any):
        super().__init__(settings=STTSettings(model=model_path, language=None), **kwargs)
        self._model_path = model_path
        self._language = language
        self._model = self.executor.submit(self._load).result()

    @property
    def wants_wav_segments(self) -> bool:
        return False

    @property
    def segment_sample_rate(self) -> int:
        return SAMPLE_RATE

    def can_generate_metrics(self) -> bool:
        return True

    def _load(self) -> Any:
        raise NotImplementedError

    def _transcribe(self, audio: np.ndarray, language: str) -> str:
        raise NotImplementedError

    def transcribe_sync(self, audio: np.ndarray) -> str:
        """Transcripción bloqueante (en el hilo del modelo); la usa también el calentamiento."""
        return self.executor.submit(self._transcribe, audio, self._language).result().strip()

    @traced_stt
    async def _handle_transcription(
        self, transcript: str, is_final: bool, language: Language | None = None
    ):
        """Gancho para el trazado de Pipecat (igual que en WhisperSTTService)."""

    async def run_stt(self, audio: bytes) -> AsyncGenerator[Frame | None, None]:
        try:
            await self.start_processing_metrics()
            text = await asyncio.to_thread(self.transcribe_sync, pcm16_to_float(audio))
            await self.stop_processing_metrics()
        except Exception as e:  # noqa: BLE001 - cualquier fallo del modelo se informa igual
            logger.exception(f"{self}: error al transcribir")
            yield ErrorFrame(error=f"Error al transcribir: {e}")
            return
        if text:
            language = Language(self._language)
            await self._handle_transcription(text, True, language)
            logger.debug(f"Transcription: [{text}]")
            yield TranscriptionFrame(text, self._user_id, time_now_iso8601(), language)

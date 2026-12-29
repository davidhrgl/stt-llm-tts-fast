"""Base de los servicios de STT locales que transcriben por segmentos.

Pipecat entrega cada segmento de voz detectado por el VAD como PCM de 16 bits a
16 kHz; se transcribe en un hilo y se devuelve un `TranscriptionFrame` con el
idioma de la sesión. Es el mismo patrón que `WhisperSTTServiceMLX`.

Los modelos se cargan desde una ruta local (ver `scripts/download_models.py`):
crear el servicio no descarga nada.

Con `partials`, mientras el usuario habla se vuelve a transcribir lo que lleva dicho y se
emite como `InterimTranscriptionFrame`: solo sirve para mostrarlo, el LLM no lo recibe.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import numpy as np
from loguru import logger
from pipecat.audio.utils import create_file_resampler
from pipecat.frames.frames import (
    CancelFrame,
    EndFrame,
    ErrorFrame,
    Frame,
    InterimTranscriptionFrame,
    TranscriptionFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.services.settings import STTSettings
from pipecat.services.stt_service import SegmentedSTTService
from pipecat.transcriptions.language import Language
from pipecat.utils.time import time_now_iso8601
from pipecat.utils.tracing.service_decorators import traced_stt

SAMPLE_RATE = 16000
# Con menos de ~1 s de voz, algunos modelos inventan texto.
FIRST_PARTIAL_SECS = 1.0
PARTIAL_INTERVAL_SECS = 0.7
# Cada parcial transcribe el segmento entero: pasado este largo costaría demasiado.
MAX_PARTIAL_SECS = 12.0


def pcm16_to_float(audio: bytes) -> np.ndarray:
    """PCM de 16 bits con signo → float32 en [-1, 1]."""
    return np.frombuffer(audio, dtype=np.int16).astype(np.float32) / 32768.0


class LocalSegmentedSTTService(SegmentedSTTService):
    """Carga un modelo local y transcribe cada segmento en el hilo de `executor`.

    Las subclases definen `executor` e implementan `_load()` y
    `_transcribe(audio, language)`.
    """

    executor: ThreadPoolExecutor
    partials = False  # lo activa `create_services` según la combinación de modelos

    def __init__(self, *, model_path: str, language: str, **kwargs: Any):
        super().__init__(settings=STTSettings(model=model_path, language=None), **kwargs)
        self._model_path = model_path
        self._language = language
        self._model = self.executor.submit(self._load).result()
        self._open_segment: int | None = None  # el que se está hablando ahora
        self._partial_task: asyncio.Task | None = None
        self._partial_resampler = create_file_resampler()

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

    # ------------------------------------------------------------ parciales

    async def _handle_user_started_speaking(self, frame: VADUserStartedSpeakingFrame):
        await super()._handle_user_started_speaking(frame)
        if self.partials:
            await self._stop_partials()
            self._open_segment = self._segment_count
            self._partial_task = self.create_task(self._partial_loop(self._segment_count))

    async def _handle_user_stopped_speaking(self, frame: VADUserStoppedSpeakingFrame):
        self._open_segment = None  # antes de encolar el definitivo: ya no sale ningún parcial
        await super()._handle_user_stopped_speaking(frame)

    async def stop(self, frame: EndFrame):
        await self._stop_partials()
        await super().stop(frame)

    async def cancel(self, frame: CancelFrame):
        await self._stop_partials()
        await super().cancel(frame)

    async def cleanup(self):
        await self._stop_partials()
        await super().cleanup()

    async def _stop_partials(self) -> None:
        self._open_segment = None
        task, self._partial_task = self._partial_task, None
        if task is not None:
            await self.cancel_task(task)

    async def _partial_loop(self, segment: int) -> None:
        """Un parcial cada `PARTIAL_INTERVAL_SECS`, nunca dos a la vez."""
        loop = asyncio.get_running_loop()
        await asyncio.sleep(FIRST_PARTIAL_SECS)
        while self._open_segment == segment:
            started = loop.time()
            pcm = bytes(self._speech_buffer._buffer)  # Pipecat no ofrece leerlo sin cerrarlo
            if len(pcm) > MAX_PARTIAL_SECS * self.sample_rate * 2:
                return
            try:
                text = await self._transcribe_partial(pcm, segment)
            except Exception as e:  # noqa: BLE001 - el definitivo llegará igual
                logger.warning(f"{self}: falló una transcripción parcial: {e}")
                return
            # Un parcial tras el definitivo haría esperar de más al detector de fin de turno.
            if self._open_segment != segment:
                return
            if text:
                await self.push_frame(
                    InterimTranscriptionFrame(
                        text, self._user_id, time_now_iso8601(), Language(self._language)
                    )
                )
            await asyncio.sleep(max(0.0, PARTIAL_INTERVAL_SECS - (loop.time() - started)))

    async def _transcribe_partial(self, pcm: bytes, segment: int) -> str:
        pcm = await self._partial_resampler.resample(pcm, self.sample_rate, SAMPLE_RATE)

        def work() -> str:
            if self._open_segment != segment:  # dejó de hablar mientras esperaba el hilo
                return ""
            return self._transcribe(pcm16_to_float(pcm), self._language).strip()

        return await asyncio.get_running_loop().run_in_executor(self.executor, work)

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

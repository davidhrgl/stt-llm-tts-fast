"""Servicios de STT por segmento que corren con MLX (GPU de Apple Silicon).

Pipecat 1.18 no trae Qwen3-ASR ni Parakeet locales. Estos servicios siguen el
mismo patrón que `WhisperSTTServiceMLX`: Pipecat les entrega cada segmento de voz
detectado por el VAD como PCM de 16 bits a 16 kHz, se transcribe en un hilo y se
devuelve un `TranscriptionFrame` con el idioma de la sesión.

Los modelos se cargan desde una ruta local (ver `scripts/download_models.py`):
crear el servicio no descarga nada.
"""

from __future__ import annotations

import asyncio
import gc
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

# MLX asocia sus *streams* al hilo que los crea: cargar el modelo en un hilo y
# transcribir en otro falla («There is no Stream(cpu, N) in current thread»).
# Toda la carga e inferencia MLX va por este único hilo.
MLX_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="mlx")


def _clear_mlx_cache() -> None:
    gc.collect()
    try:
        import mlx.core as mx
    except ImportError:  # sin Apple Silicon no hay MLX ni nada que liberar
        return
    mx.clear_cache()


def release_mlx_memory(*, wait: bool = True) -> None:
    """Devuelve al sistema la memoria que MLX guarda en su caché.

    MLX no libera los búferes de un modelo descartado: los guarda para reusarlos
    (con Qwen3-ASR 1.7B, unos 8 GB). Sin esto, cada sesión cerrada deja esa
    memoria ocupada y las siguientes acaban en swap.
    """
    future = MLX_EXECUTOR.submit(_clear_mlx_cache)
    if wait:
        future.result()


def pcm16_to_float(audio: bytes) -> np.ndarray:
    """PCM de 16 bits con signo → float32 en [-1, 1]."""
    return np.frombuffer(audio, dtype=np.int16).astype(np.float32) / 32768.0


class MLXSegmentedSTTService(SegmentedSTTService):
    """Base: carga un modelo local y transcribe cada segmento en un hilo.

    Las subclases implementan `_load()` y `_transcribe(audio, language)`.
    """

    def __init__(self, *, model_path: str, language: str, **kwargs: Any):
        super().__init__(settings=STTSettings(model=model_path, language=None), **kwargs)
        self._model_path = model_path
        self._language = language
        self._model = MLX_EXECUTOR.submit(self._load).result()
        release_mlx_memory()  # la carga deja en caché tanto como pesa el modelo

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
        """Transcripción bloqueante (en el hilo de MLX); la usa también el calentamiento."""
        return MLX_EXECUTOR.submit(self._transcribe, audio, self._language).result().strip()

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


QWEN3_LANGUAGE_NAMES = {"es": "Spanish", "en": "English"}


class Qwen3ASRSTTService(MLXSegmentedSTTService):
    """Qwen3-ASR (0.6B o 1.7B) con `mlx-qwen3-asr`; el idioma de la sesión se fuerza."""

    def _load(self) -> Any:
        from mlx_qwen3_asr import Session

        return Session(model=self._model_path)

    def _transcribe(self, audio: np.ndarray, language: str) -> str:
        result = self._model.transcribe(audio, language=QWEN3_LANGUAGE_NAMES[language])
        return result.text


class ParakeetSTTService(MLXSegmentedSTTService):
    """Parakeet TDT 0.6B v3 con `parakeet-mlx`.

    Parakeet detecta el idioma por sí mismo: el idioma de la sesión solo se usa
    para etiquetar la transcripción.
    """

    def _load(self) -> Any:
        from parakeet_mlx import from_pretrained

        return from_pretrained(self._model_path)

    def _transcribe(self, audio: np.ndarray, language: str) -> str:
        import mlx.core as mx
        from parakeet_mlx.audio import get_logmel

        config = self._model.preprocessor_config
        if len(audio) < config.hop_length:
            return ""
        # En float32: `get_logmel` reinterpreta la STFT compleja con el tipo de la
        # entrada, y con bfloat16 obtiene el doble de valores y falla.
        mel = get_logmel(mx.array(audio, dtype=mx.float32), config)
        return self._model.generate(mel)[0].text

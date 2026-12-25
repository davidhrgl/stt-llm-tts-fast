"""Servicios de STT por segmento que corren con MLX (GPU de Apple Silicon).

Pipecat 1.18 no trae Qwen3-ASR, Parakeet ni Cohere Transcribe locales. La parte
común a todos los modelos por segmentos está en `app/stt_segmented.py`.
"""

from __future__ import annotations

import gc
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import numpy as np

from app.stt_segmented import LocalSegmentedSTTService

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


class MLXSegmentedSTTService(LocalSegmentedSTTService):
    """Base de los modelos MLX: usan su hilo único y vacían la caché tras la carga."""

    executor = MLX_EXECUTOR

    def __init__(self, **kwargs: Any):
        super().__init__(**kwargs)
        release_mlx_memory()  # la carga deja en caché tanto como pesa el modelo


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
    """Parakeet TDT 0.6B v3, u Orukeet (misma arquitectura), con `parakeet-mlx`.

    Detectan el idioma por sí mismos: el de la sesión solo se usa para etiquetar
    la transcripción.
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


class CohereSTTService(MLXSegmentedSTTService):
    """Cohere Transcribe 2 Nano con `mlx-audio`; el idioma de la sesión se fuerza."""

    def _load(self) -> Any:
        from mlx_audio.stt import load

        return load(self._model_path)

    def _transcribe(self, audio: np.ndarray, language: str) -> str:
        if not len(audio):
            return ""
        return self._model.generate(audio, language=language).text

"""TTS con Supertonic 3 (ONNX en CPU), cargado desde `models/supertonic/`.

Pipecat 1.18 no trae Supertonic. El servicio sigue el patrón de `PiperTTSService`:
sintetiza cada frase en un hilo y entrega el audio a Pipecat, que lo remuestrea a
la frecuencia del pipeline. La descarga automática del paquete queda desactivada:
crear el servicio no usa la red.

Licencia de los pesos: OpenRAIL-M (restricciones de uso; ver README del backend).
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, AsyncIterator
from pathlib import Path

import numpy as np
from loguru import logger
from pipecat.frames.frames import ErrorFrame, Frame
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService

# Voz por idioma; `TTS.voice_style_names` lista las disponibles (M1–M5, F1–F5).
SUPERTONIC_VOICES = {"es": "F1", "en": "F2"}


def float_to_pcm16(wav: np.ndarray) -> bytes:
    """Audio float en [-1, 1] (cualquier forma) → PCM de 16 bits."""
    samples = np.clip(np.asarray(wav, dtype=np.float32).reshape(-1), -1.0, 1.0)
    return (samples * 32767).astype(np.int16).tobytes()


class SupertonicTTSService(TTSService):
    def __init__(self, *, model_dir: Path, language: str, **kwargs):
        voice = SUPERTONIC_VOICES[language]
        super().__init__(
            settings=TTSSettings(model=model_dir.name, voice=voice, language=None), **kwargs
        )
        from supertonic import TTS

        self._language = language
        self._tts = TTS(model=model_dir.name, model_dir=model_dir, auto_download=False)
        self._style = self._tts.get_voice_style(voice)

    def can_generate_metrics(self) -> bool:
        return True

    def synthesize_sync(self, text: str) -> bytes:
        """Síntesis bloqueante; la usa también el calentamiento."""
        wav, _duration = self._tts.synthesize(text, voice_style=self._style, lang=self._language)
        return float_to_pcm16(wav)

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        async def audio() -> AsyncIterator[bytes]:
            yield await asyncio.to_thread(self.synthesize_sync, text)

        try:
            await self.start_tts_usage_metrics(text)
            async for frame in self._stream_audio_frames_from_iterator(
                audio(), in_sample_rate=self._tts.sample_rate, context_id=context_id
            ):
                await self.stop_ttfb_metrics()
                yield frame
        except Exception as e:  # noqa: BLE001 - cualquier fallo del modelo se informa igual
            logger.error(f"{self} exception: {e}")
            yield ErrorFrame(error=f"Error al sintetizar: {e}")
        finally:
            logger.debug(f"{self}: Finished TTS [{text}]")
            await self.stop_ttfb_metrics()

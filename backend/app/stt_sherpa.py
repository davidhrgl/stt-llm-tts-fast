"""Ribbon 1 con `sherpa-onnx` (ONNX en CPU; no necesita Apple Silicon)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

from app.stt_segmented import SAMPLE_RATE, LocalSegmentedSTTService

NUM_THREADS = 4


class RibbonSTTService(LocalSegmentedSTTService):
    """Ribbon 1 detecta el idioma por sí mismo: el de la sesión solo etiqueta el texto."""

    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sherpa")

    def _load(self) -> Any:
        import sherpa_onnx

        model = Path(self._model_path)
        return sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=str(model / "encoder.int8.onnx"),
            decoder=str(model / "decoder.int8.onnx"),
            joiner=str(model / "joiner.int8.onnx"),
            tokens=str(model / "tokens.txt"),
            num_threads=NUM_THREADS,
            provider="cpu",
            model_type="nemo_transducer",
        )

    def _transcribe(self, audio: np.ndarray, language: str) -> str:
        if not len(audio):
            return ""
        stream = self._model.create_stream()
        stream.accept_waveform(SAMPLE_RATE, audio)
        self._model.decode_stream(stream)
        return stream.result.text

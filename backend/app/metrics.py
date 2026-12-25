"""Métricas de latencia por turno.

`TurnTimer` es lógica pura: recibe eventos con su marca de tiempo (en segundos)
y devuelve registros de turno. `TurnMetricsObserver` lo conecta a los frames de
Pipecat y entrega cada registro a un callback (RTVI + log).

Marcas de un turno (todas en segundos, reloj de pared):

- t0           fin real de la voz del usuario = momento en que la VAD lo
               confirma menos su `stop_secs` (el silencio que tuvo que esperar).
- turn_end     el detector de fin de turno (Smart Turn) da el turno por cerrado.
- transcript   llega la transcripción final del STT.
- llm_first    primer token de texto del LLM.
- tts_first    primer audio generado por el TTS.
- audio_out    el primer audio sale del backend hacia el navegador.

Medidas (ms):

- turn_detection_ms = turn_end   - t0
- stt_ms            = transcript - t0
- llm_ttft_ms       = llm_first  - max(turn_end, transcript)  (el LLM arranca tras ambos)
- tts_ttfb_ms       = tts_first  - llm_first
- total_ms          = audio_out  - t0

Un turno que delega en un subagente se marca con `delegated`: su primer audio es el aviso
de inicio, así que no tiene medidas del LLM ni del TTS.
"""

from __future__ import annotations

import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from loguru import logger

MEASURES = ("turn_detection_ms", "stt_ms", "llm_ttft_ms", "tts_ttfb_ms", "total_ms")


def _ms(end: float | None, start: float | None) -> int | None:
    if end is None or start is None:
        return None
    return max(0, round((end - start) * 1000))


@dataclass
class _Turn:
    t0: float
    turn_end: float | None = None
    transcript: float | None = None
    llm_first: float | None = None
    tts_first: float | None = None
    audio_out: float | None = None
    delegated: bool = False


@dataclass
class TurnTimer:
    """Calcula los registros de turno a partir de eventos con marca de tiempo."""

    language: str
    models: dict[str, str]
    turn_number: int = 0
    _turn: _Turn | None = field(default=None, init=False)

    # -- eventos -------------------------------------------------------------

    def user_started_speaking(self, now: float) -> dict[str, Any] | None:
        """La VAD detecta voz. Si había un turno cerrado sin audio, queda incompleto."""
        turn = self._turn
        if turn is None:
            return None
        if turn.turn_end is None:
            # Pausa a mitad de frase: el turno sigue abierto, se recalcula t0 al parar.
            return None
        if turn.audio_out is None:
            return self._finish(complete=False)
        self._turn = None
        return None

    def user_stopped_speaking(self, vad_timestamp: float, stop_secs: float) -> None:
        t0 = vad_timestamp - stop_secs
        if self._turn is None or self._turn.turn_end is not None:
            self._turn = _Turn(t0=t0)
        else:
            self._turn.t0 = t0  # el usuario siguió hablando en el mismo turno

    def turn_ended(self, now: float) -> None:
        if self._turn is not None and self._turn.turn_end is None:
            self._turn.turn_end = now

    def transcription(self, now: float) -> None:
        if self._turn is not None and self._turn.audio_out is None:
            self._turn.transcript = now  # la última transcripción antes de responder

    def llm_text(self, now: float) -> None:
        turn = self._turn
        if turn is not None and turn.turn_end is not None and turn.llm_first is None:
            turn.llm_first = now

    def tts_audio(self, now: float) -> None:
        turn = self._turn
        if turn is not None and turn.llm_first is not None and turn.tts_first is None:
            turn.tts_first = now

    def bot_started_speaking(self, now: float) -> dict[str, Any] | None:
        turn = self._turn
        if turn is None or turn.turn_end is None or turn.audio_out is not None:
            return None
        turn.audio_out = now
        return self._finish(complete=True, keep=True)

    def delegated(self) -> None:
        """El turno creó una tarea: contesta con un aviso fijo, sin texto del LLM."""
        if self._turn is not None:
            self._turn.delegated = True

    def notice(self) -> None:
        """El agente va a hablar por iniciativa propia: ese audio no es de ningún turno."""
        self._turn = None

    # -- registro ------------------------------------------------------------

    def _finish(self, *, complete: bool, keep: bool = False) -> dict[str, Any]:
        turn = self._turn
        assert turn is not None
        self.turn_number += 1
        llm_start = max(t for t in (turn.turn_end, turn.transcript) if t is not None)
        record = {
            "type": "turn-metrics",
            "turn": self.turn_number,
            "complete": complete,
            "delegated": turn.delegated,
            "language": self.language,
            "models": dict(self.models),
            "turn_detection_ms": _ms(turn.turn_end, turn.t0),
            "stt_ms": _ms(turn.transcript, turn.t0),
            "llm_ttft_ms": _ms(turn.llm_first, llm_start),
            "tts_ttfb_ms": _ms(turn.tts_first, turn.llm_first),
            "total_ms": _ms(turn.audio_out, turn.t0) if complete else None,
        }
        if not keep:
            self._turn = None
        return record


# ---------------------------------------------------------------- observador de Pipecat

RecordCallback = Callable[[dict[str, Any]], Awaitable[None]]


def log_record(record: dict[str, Any]) -> None:
    logger.info("turn-metrics {}", json.dumps(record, ensure_ascii=False))


def make_observer(timer: TurnTimer, on_record: RecordCallback):
    """Crea el observador de Pipecat. Import diferido para que `TurnTimer` se pruebe sin Pipecat."""
    from pipecat.frames.frames import (
        BotStartedSpeakingFrame,
        LLMTextFrame,
        TranscriptionFrame,
        TTSAudioRawFrame,
        UserStoppedSpeakingFrame,
        VADUserStartedSpeakingFrame,
        VADUserStoppedSpeakingFrame,
    )
    from pipecat.observers.base_observer import BaseObserver, FramePushed

    class TurnMetricsObserver(BaseObserver):
        def __init__(self):
            # Un frame pasa por varios procesadores; solo cuenta su primer empuje.
            super().__init__(observe_every_push=False)
            self._seen: set[int] = set()

        async def on_push_frame(self, data: FramePushed):
            frame = data.frame
            if frame.id in self._seen:
                return
            self._seen.add(frame.id)
            if len(self._seen) > 10_000:
                self._seen.clear()

            now = time.time()
            record = None
            if isinstance(frame, VADUserStartedSpeakingFrame):
                record = timer.user_started_speaking(now)
            elif isinstance(frame, VADUserStoppedSpeakingFrame):
                timer.user_stopped_speaking(frame.timestamp, frame.stop_secs)
            elif isinstance(frame, UserStoppedSpeakingFrame):
                timer.turn_ended(now)
            elif isinstance(frame, TranscriptionFrame):
                timer.transcription(now)
            elif isinstance(frame, LLMTextFrame):
                timer.llm_text(now)
            elif isinstance(frame, TTSAudioRawFrame):
                timer.tts_audio(now)
            elif isinstance(frame, BotStartedSpeakingFrame):
                record = timer.bot_started_speaking(now)

            if record is not None:
                log_record(record)
                await on_record(record)

    return TurnMetricsObserver()

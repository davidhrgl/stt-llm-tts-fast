"""Quita del micrófono la voz del propio agente (eco de los altavoces).

El navegador ya cancela el eco, pero no siempre del todo: Safari deja pasar ráfagas
sueltas que la VAD toma por el usuario, y el agente se interrumpe y se contesta solo.

Aquí se sabe qué está sonando. Mientras el agente habla, y un momento después, se busca
con qué retraso encaja mejor lo que entra con lo que ha sonado y se mide su coherencia:
alta si es la misma onda, casi nula si es otra persona, aunque tenga la misma voz (el
caso de la voz clonada). El eco se cambia por silencio; lo demás pasa y puede interrumpir.

Solo mientras suena el agente, el audio del micrófono se retrasa `DELAY_SECS` para decidir.
"""

from __future__ import annotations

import av
import numpy as np
from loguru import logger
from pipecat.audio.filters.base_audio_filter import BaseAudioFilter
from pipecat.frames.frames import Frame, OutputAudioRawFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

WINDOW_SECS = 0.4  # lo que se compara cada vez
BLOCK_SECS = 0.05  # cada cuánto se decide
DELAY_SECS = 0.25  # espera antes de decidir un bloque: queda en el centro de la ventana
MAX_LAG_SECS = 0.9  # retraso máximo del eco: red, altavoz y micrófono
ANCHOR_SECS = 0.1  # margen al colocar lo que suena en el reloj del micrófono
TAIL_SECS = 1.0  # cuánto se sigue vigilando cuando el agente calla
BAND_HZ = (200, 4000)
FFT_SECS = 0.032

ACTIVE_RMS = 0.003  # -50 dB: por debajo, la VAD no lo toma por voz

# Coherencia (0 a 1) a partir de la cual es eco. Medido con ecos simulados: el eco da
# 0,6 de mediana y otra voz, 0,1. Si el retraso coincide con el de ecos anteriores basta
# menos; si no coincide, se pide más.
ECHO = 0.35
ECHO_SAME_LAG = 0.22
ECHO_OTHER_LAG = 0.6
SAME_LAG_SECS = 0.06
LAG_VOTES = 3  # ecos con el mismo retraso para darlo por conocido


class EchoFilter(BaseAudioFilter):
    """Filtro de entrada del transporte. `played` recibe lo que va sonando."""

    def __init__(self):
        self._rate = 0

    async def start(self, sample_rate: int):
        self._rate = sample_rate
        size = lambda secs: int(sample_rate * secs)  # noqa: E731
        self._window, self._block, self._delay = size(WINDOW_SECS), size(BLOCK_SECS), size(DELAY_SECS)
        self._max_lag, self._same_lag = size(MAX_LAG_SECS), size(SAME_LAG_SECS)
        self._anchor, self._tail = size(ANCHOR_SECS), size(TAIL_SECS)
        self._fft = size(FFT_SECS)
        self._taper = np.hanning(self._fft).astype(np.float32)
        freqs = np.fft.rfftfreq(self._fft, 1 / sample_rate)
        self._bins = (freqs > BAND_HZ[0]) & (freqs < BAND_HZ[1])
        self._long_fft = 1 << int(np.ceil(np.log2(2 * self._window + self._max_lag)))
        freqs = np.fft.rfftfreq(self._long_fft, 1 / sample_rate)
        self._long_bins = (freqs > BAND_HZ[0]) & (freqs < BAND_HZ[1])

        # Posiciones en muestras de micrófono recibidas: es el reloj de los dos lados.
        self._now = 0
        self._last_loud = -self._tail - 1
        self._heard = np.zeros(self._window, np.float32)
        self._held = np.empty(0, np.int16)  # a la espera de decisión
        self._keep = 2 * self._window + self._max_lag + self._tail
        self._played = np.zeros(self._keep, np.float32)
        self._played_end = 0
        self._resampler: av.AudioResampler | None = None
        self._played_rate = 0

        self._lag: int | None = None  # retraso conocido del eco
        self._votes: list[int] = []
        self._echo_run = 0

    async def stop(self):
        pass

    async def process_frame(self, frame):
        pass

    # ------------------------------------------------------------ lo que suena

    def played(self, audio: bytes, sample_rate: int) -> None:
        if not self._rate or not audio:
            return
        if sample_rate != self._played_rate:
            self._resampler = av.AudioResampler("s16", "mono", self._rate)
            self._played_rate = sample_rate
        frame = av.AudioFrame.from_ndarray(np.frombuffer(audio, np.int16)[None], "s16", "mono")
        frame.sample_rate = sample_rate
        pieces = [out.to_ndarray().reshape(-1) for out in self._resampler.resample(frame)]
        if not pieces:
            return
        samples = np.concatenate(pieces).astype(np.float32) / 32768
        gap = self._now - self._anchor - (self._played_end + len(samples))
        if gap > self._anchor:  # hubo un rato sin sonar: se recoloca
            self._append(np.zeros(min(gap, self._keep), np.float32))
            self._played_end += max(0, gap - self._keep)
        self._append(samples)
        if _rms(samples) > ACTIVE_RMS:
            self._last_loud = self._now

    def _append(self, samples: np.ndarray) -> None:
        self._played = np.concatenate([self._played, samples])[-self._keep :]
        self._played_end += len(samples)

    # ------------------------------------------------------------ lo que se oye

    async def filter(self, audio: bytes) -> bytes:
        samples = np.frombuffer(audio, np.int16)
        out = [samples[:0]]
        # De bloque en bloque como mucho, para decidir con la ventana en su sitio.
        for start in range(0, len(samples), self._block):
            piece = samples[start : start + self._block]
            self._now += len(piece)
            self._heard = np.concatenate([self._heard, piece.astype(np.float32) / 32768])
            self._heard = self._heard[-self._window :]
            self._held = np.concatenate([self._held, piece])
            if self._now - self._last_loud > self._tail:  # el agente calla: sin espera
                out.append(self._held)
                self._held = samples[:0]
            while len(self._held) >= self._delay + self._block:
                block, self._held = self._held[: self._block], self._held[self._block :]
                out.append(np.zeros_like(block) if self._is_echo(block) else block)
        return np.concatenate(out).tobytes()

    def _is_echo(self, block: np.ndarray) -> bool:
        if _rms(block / 32768) < ACTIVE_RMS:
            self._echo_run = 0
            return False
        coherence, lag = self._match()
        if self._lag is None:
            limit = ECHO
        else:
            limit = ECHO_SAME_LAG if abs(lag - self._lag) <= self._same_lag else ECHO_OTHER_LAG
        if coherence < limit:
            self._echo_run = 0
            return False
        if coherence >= ECHO:
            self._learn(lag)
        self._echo_run += 1
        if self._echo_run == 4:  # 200 ms seguidos: habría abierto un turno
            logger.info(
                "Eco del agente descartado (coherencia {:.2f}, retraso {:.0f} ms)",
                coherence,
                1000 * lag / self._rate,
            )
        return True

    def _learn(self, lag: int) -> None:
        self._votes = [*self._votes[-7:], lag]
        near = [vote for vote in self._votes if abs(vote - lag) <= self._same_lag]
        if len(near) >= LAG_VOTES:
            self._lag = int(np.median(near))

    def _match(self) -> tuple[float, int]:
        """Coherencia y retraso del tramo de lo que ha sonado que mejor encaja."""
        heard = self._heard
        # `reference[k:]` empieza `max_lag - k` muestras antes que lo oído.
        end = len(self._played) - (self._played_end - self._now)
        begin = end - self._window - self._max_lag
        reference = self._played[max(0, begin) : max(0, end)]
        missing = self._window + self._max_lag - len(reference)
        # Lo último del hueco aún no ha sonado; con el margen de colocación no hace falta.
        reference = np.pad(reference, (max(0, -begin), missing - max(0, -begin)))
        if _rms(reference) < 1e-4:
            return 0.0, 0

        # Correlación con las frecuencias igualadas: el pico marca el retraso.
        cross = np.fft.rfft(reference, self._long_fft) * np.conj(
            np.fft.rfft(heard * np.hanning(self._window), self._long_fft)
        )
        cross[~self._long_bins] = 0
        cross /= np.abs(cross) ** 0.8 + 1e-12
        peaks = np.abs(np.fft.irfft(cross, self._long_fft)[: self._max_lag + 1])

        starts = []
        if self._lag is not None:
            center = self._max_lag - self._lag
            low = max(0, center - self._same_lag)
            starts.append(low + int(np.argmax(peaks[low : center + self._same_lag])))
        for _ in range(2):
            starts.append(int(np.argmax(peaks)))
            peaks[max(0, starts[-1] - 160) : starts[-1] + 160] = 0

        spectrum = self._frames(heard)
        found = [
            (self._coherence(spectrum, reference[k : k + self._window]), self._max_lag - k)
            for k in starts
        ]
        if self._lag is not None and found[0][0] >= ECHO_SAME_LAG:
            return found[0]
        return max(found)

    def _frames(self, samples: np.ndarray) -> np.ndarray:
        frames = np.lib.stride_tricks.sliding_window_view(samples, self._fft)[:: self._fft // 4]
        return np.fft.rfft(frames * self._taper, axis=1)[:, self._bins]

    def _coherence(self, heard: np.ndarray, played: np.ndarray) -> float:
        """Parte de la energía oída que se explica por lo que ha sonado."""
        other = self._frames(played)
        shared = np.abs((heard * other.conj()).sum(axis=0)) ** 2
        explained = shared / ((np.abs(other) ** 2).sum(axis=0) + 1e-9)
        return float(explained.sum() / ((np.abs(heard) ** 2).sum() + 1e-9))


def _rms(samples: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(samples)))) if len(samples) else 0.0


class EchoReference(FrameProcessor):
    """Va detrás de `transport.output()`: ahí el audio llega cuando ya se ha enviado."""

    def __init__(self, echo_filter: EchoFilter):
        super().__init__()
        self._filter = echo_filter

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, OutputAudioRawFrame):
            self._filter.played(frame.audio, frame.sample_rate)
        await self.push_frame(frame, direction)

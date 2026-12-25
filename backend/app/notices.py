"""Cuándo contar un resultado: en una pausa, de uno en uno y sin interrumpir.

Lógica pura: recibe eventos de voz con su hora (segundos) y dice qué toca contar.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any

QUIET_SECS = 0.7  # silencio seguido antes de hablar por iniciativa propia
REPLY_TIMEOUT_SECS = 10.0  # si el agente no contesta en este tiempo, se deja de esperar
START_TIMEOUT_SECS = 10.0  # si el aviso no llega a sonar, se intenta otra vez


@dataclass
class NoticeQueue:
    _ready: deque[Any] = field(default_factory=deque)
    _delivering: Any = None
    _delivered_at: float = 0.0
    _user_speaking: bool = False
    _bot_speaking: bool = False
    _reply_due_since: float | None = None
    _quiet_since: float = 0.0

    def add(self, item: Any) -> None:
        self._ready.append(item)

    def user_started(self, now: float) -> None:
        self._user_speaking = True
        self._reply_due_since = None
        self._requeue()  # se adelantó al aviso: vuelve a esperar

    def user_stopped(self, now: float) -> None:
        self._user_speaking = False
        self._reply_due_since = now
        self._quiet_since = now

    def bot_started(self, now: float) -> Any:
        """Devuelve el aviso que empieza a sonar, si era uno."""
        self._bot_speaking = True
        self._reply_due_since = None
        item, self._delivering = self._delivering, None
        return item

    def bot_stopped(self, now: float) -> None:
        self._bot_speaking = False
        self._quiet_since = now

    def poll(self, now: float) -> Any:
        """El siguiente aviso, si ahora es buen momento."""
        if self._delivering is not None:
            if now - self._delivered_at < START_TIMEOUT_SECS:
                return None
            self._requeue()
        if not self._ready or self._user_speaking or self._bot_speaking:
            return None
        if self._reply_due_since is not None:
            if now - self._reply_due_since < REPLY_TIMEOUT_SECS:
                return None
            self._reply_due_since = None
        if now - self._quiet_since < QUIET_SECS:
            return None
        self._delivering = self._ready.popleft()
        self._delivered_at = now
        return self._delivering

    def _requeue(self) -> None:
        if self._delivering is not None:
            self._ready.appendleft(self._delivering)
            self._delivering = None

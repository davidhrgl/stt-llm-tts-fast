"""Candidatas ICE en loopback, para que la sesión funcione sin red.

aioice (la pila ICE de aiortc) descarta 127.0.0.1 al reunir candidatas. Con Wi-Fi y
cable desconectados la máquina se queda sin ninguna otra dirección, el backend no
ofrece candidatas y la conexión WebRTC con el navegador nunca se completa. Añadir
127.0.0.1 deja siempre una ruta local (navegador y backend están en la misma máquina).
"""

from __future__ import annotations

import aioice.ice

LOOPBACK = "127.0.0.1"

_original = aioice.ice.get_host_addresses


def _with_loopback(use_ipv4: bool, use_ipv6: bool) -> list[str]:
    addresses = _original(use_ipv4, use_ipv6)
    if use_ipv4 and LOOPBACK not in addresses:
        addresses.append(LOOPBACK)
    return addresses


def allow_loopback_candidates() -> None:
    """Hace que aioice ofrezca también 127.0.0.1. Es idempotente."""
    aioice.ice.get_host_addresses = _with_loopback

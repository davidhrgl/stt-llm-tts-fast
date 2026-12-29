"""El filtro de eco: descarta la voz del agente y deja pasar al usuario."""

import asyncio

import numpy as np

from app.echo import EchoFilter

MIC, OUT = 16000, 24000
QUIET = 0.001


def speech(seconds: float, seed: int, rate: int) -> np.ndarray:
    """Algo parecido a la voz: armónicos con tono y volumen que cambian por sílabas."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * rate)) / rate
    knots = np.arange(0, seconds + 0.15, 0.15)
    pitch = np.interp(t, knots, rng.uniform(100, 220, len(knots)))
    phase = 2 * np.pi * np.cumsum(pitch) / rate
    voice = sum(
        np.interp(t, knots, rng.uniform(0, 1, len(knots))) * np.sin(k * phase + rng.uniform(0, 6))
        for k in range(1, 20)
    )
    return 0.1 * voice / np.sqrt(np.mean(voice**2))


def pcm(samples: np.ndarray) -> bytes:
    return (np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes()


def run(agent: np.ndarray | None, mic: np.ndarray) -> np.ndarray:
    async def go():
        echo = EchoFilter()
        await echo.start(MIC)
        out = []
        for i in range(len(mic) // 320):
            if agent is not None and i % 2 == 0:  # el agente envía 40 ms cada vez
                echo.played(pcm(agent[i // 2 * 960 : (i // 2 + 1) * 960]), OUT)
            out.append(await echo.filter(pcm(mic[i * 320 : (i + 1) * 320])))
        return b"".join(out)

    return np.frombuffer(asyncio.run(go()), np.int16) / 32768


def noise(n: int) -> np.ndarray:
    return np.random.default_rng(0).normal(size=n) * QUIET


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x**2)))


def test_drops_the_agents_own_voice():
    delay = int(0.3 * MIC)
    mic = noise(6 * MIC)
    mic[delay:] += 0.3 * speech(6, 1, MIC)[: len(mic) - delay]
    assert rms(run(speech(6, 1, OUT), mic)) < 0.1 * rms(mic)


def test_keeps_the_user_talking_over_the_agent():
    mic = noise(6 * MIC)
    mic[2 * MIC : 5 * MIC] += 0.5 * speech(3, 2, MIC)
    out = run(speech(6, 1, OUT), mic)
    assert rms(out[2 * MIC : 5 * MIC]) > 0.9 * rms(mic[2 * MIC : 5 * MIC])


def test_no_delay_nor_changes_while_the_agent_is_silent():
    mic = speech(2, 3, MIC)
    for agent in (None, np.zeros(2 * OUT)):
        out = run(agent, mic)
        assert len(out) == len(mic) and np.allclose(out, mic, atol=1e-3)


def test_returns_everything_when_the_agent_stops():
    agent = np.concatenate([speech(1, 1, OUT), np.zeros(3 * OUT)])
    assert len(run(agent, noise(4 * MIC))) == 4 * MIC


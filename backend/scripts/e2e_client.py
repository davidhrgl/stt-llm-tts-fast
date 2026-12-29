"""Cliente WebRTC de prueba: habla con el backend usando frases sintetizadas.

Sintetiza cada frase con Piper, la envía como micrófono, espera la respuesta y
muestra los mensajes `turn-metrics`, las tareas y las transcripciones que llegan por RTVI.

Uso (con el backend en marcha):
    uv run python -m scripts.e2e_client --language es "¿Cuál es la capital de Francia?" "Gracias."

En cada frase:
    "parte uno | parte dos"  pausa de --pause s a mitad de frase (debe seguir siendo un turno)
    "!frase"                 interrumpe al agente --interrupt-after s después de la frase
    "en:frase" / "es:frase"  sintetiza esa frase con la voz de otro idioma (p. ej. inglés en
                             una sesión en español)
"""

import argparse
import asyncio
import builtins
import fractions
import json
import time
import statistics
import uuid

import httpx
import numpy as np
from aiortc import MediaStreamTrack, RTCPeerConnection, RTCSessionDescription
from av import AudioFrame, AudioResampler
from piper import PiperVoice

from app.registry import PIPER_DIR

SAMPLE_RATE = 16000
FRAME_SAMPLES = 320  # 20 ms
ECHO_DELAY_SECS = 0.2
VOICES = {"es": "es_MX-claude-high", "en": "en_US-amy-medium"}


STARTED = time.time()


def print(*args):  # noqa: A001 - cada línea con su segundo, para ver qué se solapa
    builtins.print(f"{time.time() - STARTED:6.1f}", *args, flush=True)


def synthesize(text: str, language: str) -> np.ndarray:
    voice = PiperVoice.load(PIPER_DIR / f"{VOICES[language]}.onnx")
    audio = np.concatenate([c.audio_int16_array for c in voice.synthesize(text)])
    # Remuestreo simple a 16 kHz.
    src = voice.config.sample_rate
    idx = np.arange(0, len(audio), src / SAMPLE_RATE)
    return np.interp(idx, np.arange(len(audio)), audio).astype(np.int16)


class Microphone(MediaStreamTrack):
    """Pista de audio que emite silencio o la frase que se le pida."""

    kind = "audio"

    def __init__(self):
        super().__init__()
        self._queue = np.zeros(0, dtype=np.int16)
        self._echo = np.zeros(0, dtype=np.int16)
        self._pts = 0
        self._start = None

    def say(self, samples: np.ndarray):
        self._queue = np.concatenate([self._queue, samples])

    def leak(self, samples: np.ndarray):
        """Eco: lo que suena por los altavoces y vuelve a entrar."""
        if not len(self._echo):
            self._echo = np.zeros(int(SAMPLE_RATE * ECHO_DELAY_SECS), dtype=np.int16)
        self._echo = np.concatenate([self._echo, samples])

    @property
    def speaking(self) -> bool:
        return len(self._queue) > 0

    async def recv(self):
        if self._start is None:
            self._start = time.time()
        wait = self._start + self._pts / SAMPLE_RATE - time.time()
        if wait > 0:
            await asyncio.sleep(wait)
        chunk, self._queue = self._queue[:FRAME_SAMPLES], self._queue[FRAME_SAMPLES:]
        chunk = np.pad(chunk, (0, FRAME_SAMPLES - len(chunk)))
        echo, self._echo = self._echo[:FRAME_SAMPLES], self._echo[FRAME_SAMPLES:]
        chunk[: len(echo)] += echo
        frame = AudioFrame.from_ndarray(chunk.reshape(1, -1), format="s16", layout="mono")
        frame.sample_rate = SAMPLE_RATE
        frame.pts = self._pts
        frame.time_base = fractions.Fraction(1, SAMPLE_RATE)
        self._pts += FRAME_SAMPLES
        return frame


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--language", default="es")
    parser.add_argument("--stt")
    parser.add_argument("--llm")
    parser.add_argument("--tts")
    parser.add_argument("--wait", type=float, default=8.0, help="segundos tras cada frase")
    parser.add_argument(
        "--interrupt-after", type=float, default=1.5,
        help="segundos tras una frase marcada con «!» antes de interrumpir al agente",
    )
    parser.add_argument("--pause", type=float, default=0.8, help="pausa a mitad de frase («|»)")
    parser.add_argument(
        "--loopback-only", action="store_true",
        help="ofrecer solo la candidata 127.0.0.1 (simula una máquina sin red)",
    )
    parser.add_argument(
        "--echo", type=float, metavar="DB",
        help="devolver por el micrófono la voz del agente con esta ganancia (por ejemplo, -12)",
    )
    parser.add_argument("phrases", nargs="+")
    args = parser.parse_args()

    if args.loopback_only:
        import aioice.ice

        aioice.ice.get_host_addresses = lambda use_ipv4, use_ipv6: ["127.0.0.1"] if use_ipv4 else []

    def build(text: str) -> tuple[np.ndarray, bool]:
        interrupt = text.startswith("!")
        text = text.lstrip("!")
        voice_language = args.language
        if text[:3] in ("es:", "en:"):
            voice_language, text = text[:2], text[3:]
        silence = np.zeros(int(SAMPLE_RATE * args.pause), dtype=np.int16)
        parts = [synthesize(part.strip(), voice_language) for part in text.split("|")]
        audio = parts[0]
        for part in parts[1:]:
            audio = np.concatenate([audio, silence, part])
        return audio, interrupt

    phrases = [build(p) for p in args.phrases]

    pc = RTCPeerConnection()
    mic = Microphone()
    pc.addTrack(mic)
    channel = pc.createDataChannel("chat")
    received_audio = {"frames": 0}
    metrics = []
    partials = {"n": 0}

    @pc.on("track")
    def on_track(track):
        async def drain():
            resampler = AudioResampler("s16", "mono", SAMPLE_RATE)
            while True:
                try:
                    frame = await track.recv()
                    received_audio["frames"] += 1
                    if args.echo is not None:
                        for out in resampler.resample(frame):
                            samples = out.to_ndarray().reshape(-1) * 10 ** (args.echo / 20)
                            mic.leak(samples.astype(np.int16))
                except Exception:  # noqa: BLE001
                    return

        asyncio.ensure_future(drain())

    @channel.on("open")
    def on_open():
        channel.send(json.dumps({"label": "rtvi-ai", "type": "client-ready", "id": str(uuid.uuid4()), "data": {"version": "2.0.0"}}))

    @channel.on("message")
    def on_message(message):
        msg = json.loads(message)
        kind = msg.get("type")
        data = msg.get("data") or {}
        if kind == "server-message" and data.get("type") == "turn-metrics":
            metrics.append(data)
            print("MÉTRICAS", json.dumps(data, ensure_ascii=False))
        elif kind == "server-message" and data.get("type") == "task":
            step = data["steps"][-1] if data["steps"] else {}
            print(f"TAREA {data['id']} «{data['title']}» {data['state']}", step.get("label", ""),
                  step.get("state", ""), data["error"] or "", (data["chart"] or {}).get("url", ""))
        elif kind == "user-transcription":
            partials["n"] += not data.get("final")
            print("USUARIO:" if data.get("final") else "  parcial:", data.get("text"))
        elif kind == "bot-output":
            if data.get("spoken_status", "new") == "new" and data.get("text", "").strip():
                print("AGENTE:", data["text"].strip())
            elif data.get("spoken_status") == "completed":
                print("  dicho:", data["text"].strip())
        elif kind in ("bot-started-speaking", "bot-stopped-speaking", "bot-ready"):
            print("·", kind)

    @pc.on("connectionstatechange")
    async def on_state():
        print("conexión:", pc.connectionState)

    offer = await pc.createOffer()
    await pc.setLocalDescription(offer)
    body = {
        "sdp": pc.localDescription.sdp,
        "type": pc.localDescription.type,
        "requestData": {"language": args.language, "stt": args.stt, "llm": args.llm, "tts": args.tts},
    }
    started = time.time()
    async with httpx.AsyncClient(timeout=180) as client:
        response = await client.post(f"{args.url}/session", json=body)
    print(f"POST /session → {response.status_code} en {time.time() - started:.1f} s")
    response.raise_for_status()
    answer = response.json()
    await pc.setRemoteDescription(RTCSessionDescription(sdp=answer["sdp"], type=answer["type"]))
    await asyncio.sleep(2)

    for samples, interrupt in phrases:
        mic.say(samples)
        while mic.speaking:
            await asyncio.sleep(0.05)
        if interrupt:
            await asyncio.sleep(args.interrupt_after)
            print("· (interrumpiendo al agente)")
            mic.say(synthesize("Espera, otra cosa." if args.language == "es" else "Wait, one more thing.", args.language))
            while mic.speaking:
                await asyncio.sleep(0.05)
        await asyncio.sleep(args.wait)

    print(f"Audio recibido: {received_audio['frames']} frames · turnos medidos: {len(metrics)} · parciales: {partials['n']}")
    complete = [m for m in metrics if m.get("complete")]
    if complete:
        medians = {
            key: statistics.median(v for m in complete if (v := m.get(key)) is not None)
            for key in ("turn_detection_ms", "stt_ms", "llm_ttft_ms", "tts_ttfb_ms", "total_ms")
            if any(m.get(key) is not None for m in complete)
        }
        print(f"MEDIANAS ({len(complete)} completos de {len(metrics)}):", json.dumps(medians))
    await pc.close()


if __name__ == "__main__":
    asyncio.run(main())

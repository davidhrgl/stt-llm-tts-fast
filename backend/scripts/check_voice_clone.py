"""Mide Qwen3-TTS clonando una voz, con el LLM cargado en Ollama.

Sintetiza 5 frases en español y 2 en inglés, guarda los WAV e imprime el tiempo
hasta el primer audio, la velocidad (síntesis / duración) y la memoria. Los
criterios están en `openspec/changes/archive/2026-12-29-add-voice-cloning/design.md`, decisión 2.

Uso:
    uv run python -m scripts.check_voice_clone voz.m4a --text "Lo que dice el audio" --out voices/prueba
    ... --busy   # con el LLM generando a la vez, como en una conversación
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"

import mlx.core as mx
import numpy as np

from app.registry import OLLAMA_URL, QWEN3_TTS_REPO, hf_local_path
from app.tts_qwen3 import max_tokens
from app.voices import SAMPLE_RATE, decode, wav_bytes

PHRASES = [
    ("spanish", "Hola, ¿cómo estás? Me alegra mucho escucharte."),
    ("spanish", "Claro, puedo ayudarte con eso ahora mismo."),
    ("spanish", "Mañana por la tarde va a llover, así que lleva un paraguas."),
    ("spanish", "La reunión empieza a las nueve y media, en la sala del segundo piso."),
    ("spanish", "No estoy seguro, pero lo reviso y te aviso en cuanto lo sepa."),
    ("english", "Hello! It is great to hear from you again."),
    ("english", "The meeting starts at nine thirty, on the second floor."),
]


def swap_mb() -> float:
    output = subprocess.check_output(["sysctl", "-n", "vm.swapusage"], text=True)
    return float(re.search(r"used = ([\d.]+)M", output)[1])


def ollama(model: str, prompt: str, tokens: int) -> None:
    body = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "keep_alive": "10m",
        "options": {"num_predict": tokens},
    }
    request = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    urllib.request.urlopen(request, timeout=300).read()


def synthesize(model, reference, ref_text: str, text: str, language: str, interval: float):
    """Devuelve (audio, segundos al primer audio, segundos totales, si llegó al límite)."""
    limit = max_tokens(text)
    start = time.perf_counter()
    first, parts, tokens = None, [], 0
    for result in model.generate(
        text=text,
        ref_audio=reference,
        ref_text=ref_text,
        lang_code=language,
        max_tokens=limit,
        stream=True,
        streaming_interval=interval,
    ):
        parts.append(np.array(result.audio, dtype=np.float32))
        first = first or time.perf_counter() - start
        tokens += result.token_count
    return np.concatenate(parts), first, time.perf_counter() - start, tokens >= limit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("audio", type=Path)
    parser.add_argument("--text", required=True, help="transcripción exacta del audio")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--interval", type=float, default=0.32)
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--llm", default="qwen3:4b-instruct")
    parser.add_argument("--busy", action="store_true", help="LLM generando a la vez")
    args = parser.parse_args()

    from mlx_audio.tts.utils import load_model

    path = hf_local_path(QWEN3_TTS_REPO)
    if path is None:
        raise SystemExit("Falta el modelo: uv run python -m scripts.download_models --only qwen3-tts")
    samples = decode(args.audio.read_bytes())
    print(f"Fragmento: {len(samples) / SAMPLE_RATE:.1f} s, RMS {np.sqrt(np.mean(samples**2)):.3f}")
    reference = mx.array(samples)
    args.out.mkdir(parents=True, exist_ok=True)

    ollama(args.llm, "hola", 1)
    start = time.perf_counter()
    model = load_model(Path(path))
    print(f"Carga: {time.perf_counter() - start:.1f} s")
    _, first, _, _ = synthesize(model, reference, args.text, "Hola.", "spanish", args.interval)
    print(f"Primera síntesis, en frío: primer audio {first * 1000:.0f} ms")

    stop = threading.Event()

    def keep_busy():
        while not stop.is_set():
            ollama(args.llm, "Cuenta una historia larga sobre un faro.", 100)

    worker = threading.Thread(target=keep_busy, daemon=True)
    if args.busy:
        worker.start()

    mx.reset_peak_memory()
    swap_start = swap_mb()
    firsts, speeds = [], []
    for round_ in range(1, args.rounds + 1):
        for i, (language, text) in enumerate(PHRASES, 1):
            audio, first, total, capped = synthesize(
                model, reference, args.text, text, language, args.interval
            )
            duration = len(audio) / SAMPLE_RATE
            loud = np.flatnonzero(np.abs(audio) > 0.02)
            silence = loud[0] / SAMPLE_RATE if len(loud) else duration
            firsts.append(first * 1000)
            speeds.append(total / duration)
            (args.out / f"{language[:2]}-{i}-r{round_}.wav").write_bytes(wav_bytes(audio))
            print(
                f"r{round_} {language[:2]}-{i}: primer audio {first * 1000:4.0f} ms · "
                f"silencio inicial {silence * 1000:3.0f} ms · duración {duration:.1f} s · "
                f"velocidad {speeds[-1]:.2f} · swap {swap_mb():.0f} MB"
                + (" · LLEGÓ AL LÍMITE" if capped else "")
            )
    stop.set()
    print(
        f"Medianas: primer audio {statistics.median(firsts):.0f} ms (máx. {max(firsts):.0f}) · "
        f"velocidad {statistics.median(speeds):.2f} (máx. {max(speeds):.2f})\n"
        f"Memoria: pico de MLX {mx.get_peak_memory() / 1e9:.1f} GB · "
        f"swap {swap_mb() - swap_start:+.0f} MB\nMuestras en {args.out}"
    )


if __name__ == "__main__":
    main()

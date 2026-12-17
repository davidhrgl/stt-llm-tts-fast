"""Descarga los modelos del catálogo para usarlos sin internet.

- Whisper, Qwen3-ASR y Parakeet van a la caché de Hugging Face.
- Kokoro va a `models/kokoro/` y Supertonic a `models/supertonic/`.
- Los modelos de Ollama se descargan con `ollama pull` y las voces de Piper
  se guardan en `models/piper/` (ver README).

Uso:
    uv run python -m scripts.download_models              # todo (~11 GB)
    uv run python -m scripts.download_models --only kokoro qwen3-asr-0.6b
"""

from __future__ import annotations

import argparse
import shutil
import urllib.request

from app.registry import (
    KOKORO_DIR,
    KOKORO_FILES,
    PARAKEET_REPO,
    QWEN3_ASR_REPOS,
    SUPERTONIC_DIR,
    SUPERTONIC_MODEL,
)

KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"


def whisper(name: str):
    def run():
        from faster_whisper.utils import download_model

        print(f"  {download_model(name)}")

    return run


def hf_snapshot(repo: str):
    def run():
        from huggingface_hub import snapshot_download

        print(f"  {snapshot_download(repo)}")

    return run


def parakeet():
    from huggingface_hub import hf_hub_download

    for name in ("config.json", "model.safetensors"):
        print(f"  {hf_hub_download(PARAKEET_REPO, name)}")


def kokoro():
    KOKORO_DIR.mkdir(parents=True, exist_ok=True)
    for name in KOKORO_FILES:
        target = KOKORO_DIR / name
        if target.exists():
            print(f"  ya existe {target}")
            continue
        partial = target.with_suffix(target.suffix + ".part")
        with urllib.request.urlopen(KOKORO_URL + name) as response, open(partial, "wb") as out:
            shutil.copyfileobj(response, out)
        partial.rename(target)
        print(f"  {target}")


def supertonic():
    from supertonic.loader import download_model

    target = SUPERTONIC_DIR / SUPERTONIC_MODEL
    if (target / "onnx").exists():
        print(f"  ya existe {target}")
        return
    download_model(target, SUPERTONIC_MODEL)
    print(f"  {target}")


MODELS = {
    "whisper-small": whisper("small"),
    "whisper-turbo": whisper("deepdml/faster-whisper-large-v3-turbo-ct2"),
    "qwen3-asr-0.6b": hf_snapshot(QWEN3_ASR_REPOS["0.6b"]),
    "qwen3-asr-1.7b": hf_snapshot(QWEN3_ASR_REPOS["1.7b"]),
    "parakeet-v3": parakeet,
    "kokoro": kokoro,
    "supertonic": supertonic,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", nargs="+", choices=sorted(MODELS), help="descargar solo estos")
    args = parser.parse_args()
    for name in args.only or MODELS:
        print(f"Descargando {name}...")
        MODELS[name]()


if __name__ == "__main__":
    main()

"""Descarga los modelos del catálogo para usarlos sin internet.

- Whisper, Qwen3-ASR, Parakeet, Orukeet, Cohere y Qwen3-TTS van a la caché de Hugging Face.
- Kokoro va a `models/kokoro/`, Supertonic a `models/supertonic/` y Ribbon 1 a
  `models/ribbon/`.
- Los modelos de Ollama se descargan con `ollama pull` y las voces de Piper
  se guardan en `models/piper/` (ver README).

Uso:
    uv run python -m scripts.download_models              # todo (~16 GB)
    uv run python -m scripts.download_models --only kokoro qwen3-asr-0.6b
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import tarfile
import tempfile
import urllib.request
from pathlib import Path

from app.registry import (
    COHERE_REPO,
    HF_REVISIONS,
    KOKORO_DIR,
    KOKORO_FILES,
    ORUKEET_REPO,
    PARAKEET_REPO,
    QWEN3_ASR_REPOS,
    QWEN3_TTS_REPO,
    RIBBON_DIR,
    RIBBON_FILES,
    RIBBON_REPO,
    SUPERTONIC_DIR,
    SUPERTONIC_MODEL,
)

KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
RIBBON_ARCHIVE = "onnx/sherpa-onnx-ribbon-1-int8.tar.bz2"
RIBBON_SHA256 = "fddc7856f0d0bba14ce162963c0cb56001d0f1358c6fb56eb475161bf5e1c39c"


def whisper(name: str):
    def run():
        from faster_whisper.utils import download_model

        print(f"  {download_model(name)}")

    return run


def hf_snapshot(repo: str):
    def run():
        from huggingface_hub import snapshot_download

        print(f"  {snapshot_download(repo, revision=HF_REVISIONS.get(repo))}")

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


def extract_verified(archive: Path, sha256: str, files: tuple[str, ...], target: Path) -> None:
    """Extrae `files` del `.tar.bz2` en `target`, solo si su SHA-256 es el esperado."""
    with open(archive, "rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    if actual != sha256:
        raise SystemExit(f"{archive.name}: el SHA-256 no coincide ({actual}); no se extrae")
    target.parent.mkdir(parents=True, exist_ok=True)
    # Carpeta temporal al lado y renombrado final: si se corta, no queda a medias.
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp, tarfile.open(archive) as tar:
        partial = Path(tmp) / target.name
        partial.mkdir()
        for member in tar:
            name = Path(member.name).name
            if member.isfile() and name in files:
                with tar.extractfile(member) as source, open(partial / name, "wb") as out:
                    shutil.copyfileobj(source, out)
        if missing := [f for f in files if not (partial / f).exists()]:
            raise SystemExit(f"{archive.name}: faltan archivos: {', '.join(missing)}")
        partial.rename(target)


def ribbon():
    from huggingface_hub import hf_hub_download

    if RIBBON_DIR.exists():
        print(f"  ya existe {RIBBON_DIR}")
        return
    with tempfile.TemporaryDirectory() as tmp:  # el archivo comprimido no se conserva
        archive = hf_hub_download(
            RIBBON_REPO, RIBBON_ARCHIVE, revision=HF_REVISIONS[RIBBON_REPO], local_dir=tmp
        )
        extract_verified(Path(archive), RIBBON_SHA256, RIBBON_FILES, RIBBON_DIR)
    print(f"  {RIBBON_DIR}")


MODELS = {
    "whisper-small": whisper("small"),
    "whisper-turbo": whisper("deepdml/faster-whisper-large-v3-turbo-ct2"),
    "qwen3-asr-0.6b": hf_snapshot(QWEN3_ASR_REPOS["0.6b"]),
    "qwen3-asr-1.7b": hf_snapshot(QWEN3_ASR_REPOS["1.7b"]),
    "parakeet-v3": parakeet,
    "cohere-nano": hf_snapshot(COHERE_REPO),
    "orukeet": hf_snapshot(ORUKEET_REPO),
    "ribbon-1": ribbon,
    "kokoro": kokoro,
    "supertonic": supertonic,
    "qwen3-tts": hf_snapshot(QWEN3_TTS_REPO),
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

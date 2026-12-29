"""Descarga los modelos del catálogo para usarlos sin internet.

- Whisper, Qwen3-ASR, Parakeet, Orukeet, Cohere y Qwen3-TTS van a la caché de Hugging Face.
- Piper va a `models/piper/`, Kokoro a `models/kokoro/`, Supertonic a `models/supertonic/`
  y Ribbon 1 a `models/ribbon/`.
- Los modelos de lenguaje los descarga Ollama, que tiene que estar en marcha.

Uso:
    uv run python -m scripts.download_models              # muestra la lista y pregunta
    uv run python -m scripts.download_models --only kokoro qwen3-asr-0.6b
    uv run python -m scripts.download_models --all        # todo (~20 GB)
    uv run python -m scripts.download_models --list       # qué hay y qué falta
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.registry import (
    CLONING_MODELS,
    COHERE_REPO,
    HF_REVISIONS,
    KOKORO_DIR,
    KOKORO_FILES,
    OLLAMA_URL,
    OPTIONS,
    ORUKEET_REPO,
    PARAKEET_REPO,
    PIPER_DIR,
    QWEN3_ASR_REPOS,
    QWEN3_TTS_REPO,
    RIBBON_DIR,
    RIBBON_FILES,
    RIBBON_REPO,
    SUPERTONIC_DIR,
    SUPERTONIC_MODEL,
    is_apple_silicon,
    ollama_models,
)

PIPER_REVISION = "b35e8d70c72a6e090b48d2886a80bce91d8a9593"
PIPER_URL = f"https://huggingface.co/rhasspy/piper-voices/resolve/{PIPER_REVISION}/"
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


def fetch(url: str, target: Path):
    """Descarga `url` en `target`. Si se corta, no deja un archivo a medias con ese nombre."""
    if target.exists():
        print(f"  ya existe {target}")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    with urllib.request.urlopen(url) as response, open(partial, "wb") as out:
        shutil.copyfileobj(response, out)
    partial.rename(target)
    print(f"  {target}")


def piper(path: str):
    def run():
        for ext in (".onnx", ".onnx.json"):
            fetch(PIPER_URL + path + ext, PIPER_DIR / (Path(path).name + ext))

    return run


def ollama(model: str):
    def run():
        if asyncio.run(ollama_models()) is None:
            raise RuntimeError(f"Ollama no responde en {OLLAMA_URL}: ábrelo o usa `ollama serve`")
        subprocess.run(["ollama", "pull", model], check=True)

    return run


def kokoro():
    for name in KOKORO_FILES:
        fetch(KOKORO_URL + name, KOKORO_DIR / name)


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


@dataclass(frozen=True)
class Download:
    group: str
    note: str  # para qué conviene; la licencia y el nombre salen del catálogo
    size_gb: float
    run: Callable[[], None]
    catalog_id: str = ""  # si no coincide con el nombre de la descarga
    essential: bool = False  # lo mínimo para conversar en español e inglés
    apple_silicon: bool = False


STT, LLM, TTS, CLONING = (
    "Voz a texto (STT)",
    "Modelo de lenguaje (LLM)",
    "Texto a voz (TTS)",
    "Clonación de voz",
)

MODELS = {
    "whisper-small": Download(
        STT, "el predeterminado; funciona en cualquier equipo", 0.5, whisper("small"),
        essential=True,
    ),
    "whisper-turbo": Download(
        STT, "más grande que small y bastante más lento en CPU", 1.5,
        whisper("deepdml/faster-whisper-large-v3-turbo-ct2"),
    ),
    "qwen3-asr-0.6b": Download(
        STT, "rápido, escribe mientras hablas", 1.8, hf_snapshot(QWEN3_ASR_REPOS["0.6b"]),
        apple_silicon=True,
    ),
    "qwen3-asr-1.7b": Download(
        STT, "usa mucha memoria", 4.4, hf_snapshot(QWEN3_ASR_REPOS["1.7b"]), apple_silicon=True
    ),
    "parakeet-v3": Download(
        STT, "rápido, escribe mientras hablas", 2.3, parakeet, apple_silicon=True
    ),
    "cohere-nano": Download(
        STT, "rápido y el que menos falló en español", 0.9, hf_snapshot(COHERE_REPO),
        apple_silicon=True,
    ),
    "orukeet": Download(
        STT, "rápido, escribe mientras hablas", 1.2, hf_snapshot(ORUKEET_REPO), apple_silicon=True
    ),
    "ribbon-1": Download(STT, "rápido en CPU", 0.6, ribbon),
    "qwen3-4b": Download(
        LLM, "el predeterminado; el único con tareas en segundo plano", 2.5,
        ollama("qwen3:4b-instruct"), essential=True,
    ),
    "qwen3-1.7b": Download(LLM, "más ligero, sin tareas", 1.4, ollama("qwen3:1.7b")),
    "piper-es": Download(
        TTS, "la voz predeterminada en español", 0.1,
        piper("es/es_MX/claude/high/es_MX-claude-high"), essential=True,
    ),
    "piper-en": Download(
        TTS, "la voz predeterminada en inglés", 0.1,
        piper("en/en_US/amy/medium/en_US-amy-medium"), essential=True,
    ),
    "kokoro": Download(TTS, "español e inglés", 0.3, kokoro),
    "supertonic": Download(TTS, "español e inglés", 0.4, supertonic),
    "qwen3-tts": Download(
        CLONING, "para usar tu propia voz", 1.9, hf_snapshot(QWEN3_TTS_REPO),
        catalog_id="qwen3-tts-0.6b", apple_silicon=True,
    ),
}


def catalog_entry(name: str):
    wanted = MODELS[name].catalog_id or name
    return next(o for o in [*OPTIONS, *CLONING_MODELS] if o.id == wanted)


async def installed() -> set[str]:
    """Descargas que ya están, según las mismas comprobaciones que usa la aplicación."""
    checks = await asyncio.gather(*(catalog_entry(name).check() for name in MODELS))
    return {name for name, (available, _) in zip(MODELS, checks, strict=True) if available}


def show_list(present: set[str]):
    group = None
    for number, (name, model) in enumerate(MODELS.items(), 1):
        if model.group != group:
            group = model.group
            print(f"\n{group}")
        if name in present:
            state = "ya está"
        elif model.apple_silicon and not is_apple_silicon():
            state = "necesita Apple Silicon"
        else:
            state = "esencial" if model.essential else ""
        state = f" [{state}]" if state else ""
        print(f" {number:>2}. {name:<15} {model.size_gb:>4.1f} GB  {model.note}{state}")
        print(f"{'':28}Licencia: {catalog_entry(name).license}")


def parse_choice(text: str, present: set[str]) -> list[str]:
    """Convierte la respuesta en nombres de MODELS. ValueError si algo no está en la lista."""
    names = list(MODELS)
    words = text.lower().replace(",", " ").split()
    if not words:
        return [n for n in names if MODELS[n].essential and n not in present]
    if words == ["todo"]:
        usable = [n for n in names if is_apple_silicon() or not MODELS[n].apple_silicon]
        return [n for n in usable if n not in present]
    chosen = set()
    for word in words:
        if word.isdecimal() and 1 <= int(word) <= len(names):
            chosen.add(names[int(word) - 1])
        elif word in MODELS:
            chosen.add(word)
        else:
            raise ValueError(f"«{word}» no está en la lista")
    return [n for n in names if n in chosen and n not in present]


def ask() -> list[str]:
    """Muestra los modelos, deja elegir y pide confirmación antes de descargar."""
    print("Comprobando qué modelos ya tienes...")
    present = asyncio.run(installed())
    show_list(present)
    print("\nEscribe los números o nombres que quieras, separados por espacios.")
    print("Enter: solo los esenciales que falten · todo: todos · salir: no descargar nada")
    while True:
        answer = input("> ").strip()
        if answer.lower() == "salir":
            return []
        try:
            chosen = parse_choice(answer, present)
            break
        except ValueError as error:
            print(f"{error}. Prueba otra vez.")
    if not chosen:
        print("No falta nada de lo que elegiste.")
        return []
    total = sum(MODELS[n].size_gb for n in chosen)
    free = shutil.disk_usage(Path.home()).free / 1e9
    print(f"\nSe descargará: {', '.join(chosen)}")
    print(f"Unos {total:.1f} GB; tienes {free:.0f} GB libres.")
    return chosen if input("¿Continuar? [s/N] ").strip().lower() in ("s", "si", "sí") else []


def download(names: list[str]) -> None:
    """Descarga todos los que pueda; si alguno falla, lo dice al final y termina con error."""
    failed = []
    for name in names:
        print(f"Descargando {name}...")
        try:
            MODELS[name].run()
        except (Exception, SystemExit) as error:  # noqa: BLE001 - cada descarga lanza los suyos
            print(f"  No se pudo: {error}")
            failed.append(name)
    if failed:
        raise SystemExit(
            f"Faltaron: {', '.join(failed)}. Para reintentar:\n"
            f"  uv run python -m scripts.download_models --only {' '.join(failed)}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--only", nargs="+", choices=sorted(MODELS), help="descargar solo estos")
    group.add_argument("--all", action="store_true", help="descargar todo (~20 GB)")
    group.add_argument("--list", action="store_true", help="mostrar qué hay y qué falta")
    args = parser.parse_args()
    if args.list:
        show_list(asyncio.run(installed()))
    elif args.only or args.all:
        download(args.only or parse_choice("todo", set()))
    elif not sys.stdin.isatty():
        parser.error("sin una terminal no se puede preguntar: usa --only o --all")
    elif names := ask():
        download(names)
    else:
        print("No se descargó nada.")


if __name__ == "__main__":
    main()

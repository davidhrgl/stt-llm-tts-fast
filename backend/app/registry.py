"""Catálogo de idiomas y de modelos de STT, LLM y TTS.

Cada opción sabe comprobar si está lista (`check`) y crear su servicio de Pipecat
para un idioma (`create`). Para agregar un modelo basta con añadir una entrada a
`OPTIONS`: la API y la interfaz lo muestran sin más cambios. Las voces clonadas
(`app/voices.py`) se suman en cada consulta, porque se crean con el backend en marcha.
"""

from __future__ import annotations

import asyncio
import importlib.util
import os
import platform
import sys
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

from app import voices

BACKEND_DIR = Path(__file__).resolve().parent.parent
PIPER_DIR = BACKEND_DIR / "models" / "piper"
KOKORO_DIR = BACKEND_DIR / "models" / "kokoro"
KOKORO_FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")
SUPERTONIC_DIR = BACKEND_DIR / "models" / "supertonic"
SUPERTONIC_MODEL = "supertonic-3"
QWEN3_ASR_REPOS = {"0.6b": "Qwen/Qwen3-ASR-0.6B", "1.7b": "Qwen/Qwen3-ASR-1.7B"}
PARAKEET_REPO = "mlx-community/parakeet-tdt-0.6b-v3"
ORUKEET_REPO = "itsreidar/orukeet-mlx"
COHERE_REPO = "mlx-community/cohere-transcribe-2.0-nano-bf16"
RIBBON_REPO = "OpenWhispr/ribbon-1"
QWEN3_TTS_REPO = "mlx-community/Qwen3-TTS-12Hz-0.6B-Base-8bit"
# Revisiones fijadas: son conversiones de terceros que podrían cambiar.
HF_REVISIONS = {
    ORUKEET_REPO: "17894066e1d148997bfc93a4d41c605ca1b0475d",
    COHERE_REPO: "c1deba980735741aa1bbfc82dd915a97aeb04154",
    RIBBON_REPO: "54e728bc1eaa755c71c825240fd751088f534d08",
    QWEN3_TTS_REPO: "50f45ef0047cde7e84c2ef04326acb8ada2436a7",
}
# La carpeta lleva la revisión: si cambia la fijada, la anterior no cuenta como descargada.
RIBBON_DIR = BACKEND_DIR / "models" / "ribbon" / HF_REVISIONS[RIBBON_REPO][:12]
RIBBON_FILES = ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt")
DOWNLOAD_HINT = "ejecuta `uv run python -m scripts.download_models`"
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")

CATEGORIES = ("stt", "llm", "tts")


# ---------------------------------------------------------------- idiomas


@dataclass(frozen=True)
class LanguageOption:
    id: str
    name: str
    default: bool = False


LANGUAGES: list[LanguageOption] = [
    LanguageOption("es", "Español", default=True),
    LanguageOption("en", "English"),
]
DEFAULT_LANGUAGE = next(lang.id for lang in LANGUAGES if lang.default)


# ---------------------------------------------------------------- opciones

CheckResult = tuple[bool, str | None]
# Inferencia mínima con el servicio ya creado, para que el primer turno no pague
# la carga perezosa ni la compilación de la primera llamada.
WarmUp = Callable[[Any, str], Awaitable[None]]
Speak = Callable[[Any, str], tuple[Any, int]]

WARMUP_TEXT = {"es": "Hola.", "en": "Hello."}
WARMUP_SILENCE_SECS = 0.5


@dataclass
class ModelOption:
    id: str
    category: str  # "stt" | "llm" | "tts"
    name: str
    license: str
    languages: tuple[str, ...]
    default_for: tuple[str, ...]
    check: Callable[[], Awaitable[CheckResult]]
    create: Callable[[str], Any] = field(repr=False)  # idioma -> servicio de Pipecat
    warm_up: WarmUp | None = field(default=None, repr=False)
    # Solo TTS de serie: (servicio, texto) -> muestras en [-1, 1] y su frecuencia. Bloqueante.
    speak: Speak | None = field(default=None, repr=False)
    # Solo LLM: delega de forma fiable en subagentes (medido, ver README del backend).
    supports_tasks: bool = False
    # Solo STT: transcribe tan rápido que puede mostrar el texto mientras se habla.
    supports_partials: bool = False

    def to_dict(self, available: bool, reason: str | None) -> dict[str, Any]:
        data = {
            "id": self.id,
            "name": self.name,
            "license": self.license,
            "languages": list(self.languages),
            "default_for": list(self.default_for),
            "available": available,
            "reason": reason,
        }
        if self.category == "llm":
            data["supports_tasks"] = self.supports_tasks
        if self.category == "stt":
            data["supports_partials"] = self.supports_partials
        return data


# ---------------------------------------------------------------- comprobaciones


def whisper_check(model_name: str) -> Callable[[], Awaitable[CheckResult]]:
    async def check() -> CheckResult:
        from faster_whisper.utils import download_model

        try:
            await asyncio.to_thread(download_model, model_name, local_files_only=True)
        except Exception:  # noqa: BLE001 - faster-whisper lanza varios tipos
            return False, (
                f"Falta descargar el modelo Whisper '{model_name}': "
                "ejecuta `uv run python -m scripts.download_models`"
            )
        return True, None

    return check


async def ollama_models(timeout: float = 1.5) -> list[str] | None:
    """Modelos instalados en Ollama, o None si Ollama no responde."""
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(f"{OLLAMA_URL}/api/tags")
            response.raise_for_status()
    except httpx.HTTPError:
        return None
    return [m["name"] for m in response.json().get("models", [])]


def ollama_check(model_name: str) -> Callable[[], Awaitable[CheckResult]]:
    async def check() -> CheckResult:
        installed = await ollama_models()
        if installed is None:
            return False, f"Ollama no responde en {OLLAMA_URL}: arráncalo con `ollama serve`"
        if model_name not in installed:
            return False, f"Falta el modelo en Ollama: ejecuta `ollama pull {model_name}`"
        return True, None

    return check


def piper_check(voice: str) -> Callable[[], Awaitable[CheckResult]]:
    async def check() -> CheckResult:
        missing = [
            p.name
            for p in (PIPER_DIR / f"{voice}.onnx", PIPER_DIR / f"{voice}.onnx.json")
            if not p.exists()
        ]
        if missing:
            return False, f"Falta la voz de Piper en models/piper/: {', '.join(missing)}"
        return True, None

    return check


def is_apple_silicon() -> bool:
    return sys.platform == "darwin" and platform.machine() == "arm64"


def missing_package(module: str) -> str | None:
    """Motivo si el paquete de Python no se puede importar; None si está."""
    if importlib.util.find_spec(module) is None:
        return f"Falta el paquete de Python `{module}`: ejecuta `uv sync`"
    return None


def hf_local_path(repo: str, filename: str | None = None) -> str | None:
    """Ruta en la caché local de Hugging Face, sin usar la red; None si falta.

    Si el repositorio tiene una revisión fijada, solo vale esa.
    """
    from huggingface_hub import hf_hub_download, snapshot_download

    revision = HF_REVISIONS.get(repo)
    try:
        if filename:
            return hf_hub_download(
                repo, filename, revision=revision, local_files_only=True
            )
        path = snapshot_download(repo, revision=revision, local_files_only=True)
    except Exception:  # noqa: BLE001 - huggingface_hub lanza varios tipos
        return None
    return path if has_complete_weights(Path(path)) else None


def has_complete_weights(snapshot: Path) -> bool:
    """Una descarga a medias deja el snapshot sin todos sus `.safetensors`."""
    index = snapshot / "model.safetensors.index.json"
    if index.exists():
        import json

        shards = set(json.loads(index.read_text())["weight_map"].values())
        return all((snapshot / shard).exists() for shard in shards)
    return (snapshot / "model.safetensors").exists()


def mlx_check(module: str, repo: str, filename: str | None = None):
    async def check() -> CheckResult:
        if not is_apple_silicon():
            return False, "Requiere un Mac con Apple Silicon (MLX)"
        if reason := missing_package(module):
            return False, reason
        if await asyncio.to_thread(hf_local_path, repo, filename) is None:
            return False, f"Falta descargar el modelo '{repo}': {DOWNLOAD_HINT}"
        return True, None

    return check


def local_files_check(module: str, name: str, paths: list[Path]):
    async def check() -> CheckResult:
        if reason := missing_package(module):
            return False, reason
        if not all(p.exists() for p in paths):
            return False, f"Falta descargar el modelo {name}: {DOWNLOAD_HINT}"
        return True, None

    return check


# ---------------------------------------------------------------- fábricas
# Los imports de Pipecat van dentro de cada fábrica: cargar el catálogo
# (GET /models, pruebas) no debe pagar el costo de importar los servicios.


def whisper_factory(model_name: str) -> Callable[[str], Any]:
    def create(language: str):
        from faster_whisper.utils import download_model
        from pipecat.services.whisper.stt import WhisperSTTService
        from pipecat.transcriptions.language import Language

        # Con el nombre, faster-whisper consulta Hugging Face en cada carga para ver si
        # hay versión nueva. Con la ruta de la caché local no toca la red (funciona sin
        # internet). `check()` ya confirmó que el modelo está descargado.
        local_path = download_model(model_name, local_files_only=True)
        return WhisperSTTService(
            device="cpu",
            compute_type="int8",
            settings=WhisperSTTService.Settings(model=local_path, language=Language(language)),
        )

    return create


def ollama_factory(model_name: str) -> Callable[[str], Any]:
    def create(language: str):
        from pipecat.services.ollama.llm import OLLamaLLMService

        return OLLamaLLMService(
            base_url=f"{OLLAMA_URL}/v1",
            settings=OLLamaLLMService.Settings(
                model=model_name,
                # Qwen3 razona por defecto; sin esto el primer token tarda segundos.
                extra={"reasoning_effort": "none"},
            ),
        )

    return create


def piper_factory(voice: str) -> Callable[[str], Any]:
    def create(language: str):
        from pipecat.services.piper.tts import PiperTTSService

        return PiperTTSService(
            download_dir=PIPER_DIR,
            settings=PiperTTSService.Settings(voice=voice),
        )

    return create


def qwen3_asr_factory(repo: str) -> Callable[[str], Any]:
    def create(language: str):
        from app.stt_mlx import Qwen3ASRSTTService

        return Qwen3ASRSTTService(model_path=hf_local_path(repo), language=language)

    return create


def parakeet_factory(repo: str) -> Callable[[str], Any]:
    """Parakeet y los modelos con su misma arquitectura (Orukeet)."""

    def create(language: str):
        from app.stt_mlx import ParakeetSTTService

        model_dir = Path(hf_local_path(repo, "config.json")).parent
        return ParakeetSTTService(model_path=str(model_dir), language=language)

    return create


def cohere_factory(language: str):
    from app.stt_mlx import CohereSTTService

    return CohereSTTService(model_path=hf_local_path(COHERE_REPO), language=language)


def ribbon_factory(language: str):
    from app.stt_sherpa import RibbonSTTService

    return RibbonSTTService(model_path=str(RIBBON_DIR), language=language)


KOKORO_VOICES = {"es": "ef_dora", "en": "af_heart"}


def kokoro_factory(language: str):
    from pipecat.services.kokoro.tts import KokoroTTSService
    from pipecat.transcriptions.language import Language

    model, voices = (KOKORO_DIR / name for name in KOKORO_FILES)
    return KokoroTTSService(
        model_path=str(model),
        voices_path=str(voices),
        settings=KokoroTTSService.Settings(
            voice=KOKORO_VOICES[language], language=Language(language)
        ),
    )


def supertonic_factory(language: str):
    from app.tts_supertonic import SupertonicTTSService

    return SupertonicTTSService(model_dir=SUPERTONIC_DIR / SUPERTONIC_MODEL, language=language)


# ---------------------------------------------------------------- calentamiento


async def segmented_stt_warm_up(service: Any, language: str) -> None:
    # Con MLX, la primera inferencia compila los kernels (~2 s); después tarda ~0,3 s.
    import numpy as np

    silence = np.zeros(int(16000 * WARMUP_SILENCE_SECS), dtype=np.float32)
    await asyncio.to_thread(service.transcribe_sync, silence)


async def kokoro_warm_up(service: Any, language: str) -> None:
    await asyncio.to_thread(
        service._kokoro.create,
        WARMUP_TEXT[language],
        voice=service._settings.voice,
        lang=service._settings.language,
    )


async def supertonic_warm_up(service: Any, language: str) -> None:
    await asyncio.to_thread(service.synthesize_sync, WARMUP_TEXT[language])


# ---------------------------------------------------------------- audio suelto
# Para «Generar audio»: se usa el modelo que el servicio ya cargó, sin montar un pipeline.


def piper_speak(service: Any, text: str):
    import numpy as np

    chunks = [c.audio_float_array for c in service._voice.synthesize(text)]
    return np.concatenate(chunks), service._voice.config.sample_rate


def kokoro_speak(service: Any, text: str):
    return service._kokoro.create(
        text, voice=service._settings.voice, lang=service._settings.language
    )


def supertonic_speak(service: Any, text: str):
    import numpy as np

    from app.tts_qwen3 import PIECE_PAUSE_SECS, split_text

    rate = service._tts.sample_rate
    parts = []
    for piece in split_text(text):  # falla con ~1000 letras seguidas sin puntuación
        pcm = np.frombuffer(service.synthesize_sync(piece), dtype="<i2")
        parts += [pcm.astype(np.float32) / 32768, np.zeros(int(rate * PIECE_PAUSE_SECS))]
    return np.concatenate(parts[:-1]), rate


async def cloned_voice_warm_up(service: Any, language: str) -> None:
    await service.warm_up()


# ---------------------------------------------------------------- calentamiento


async def whisper_warm_up(service: Any, language: str) -> None:
    import numpy as np

    def run():
        # `_model` es el WhisperModel de faster-whisper que el servicio ya cargó.
        silence = np.zeros(int(16000 * WARMUP_SILENCE_SECS), dtype=np.float32)
        segments, _ = service._model.transcribe(silence, language=language)
        list(segments)

    await asyncio.to_thread(run)


async def piper_warm_up(service: Any, language: str) -> None:
    def run():
        # `_voice` es el PiperVoice que el servicio ya cargó.
        for _ in service._voice.synthesize(WARMUP_TEXT[language]):
            pass

    await asyncio.to_thread(run)


async def ollama_warm_up(service: Any, language: str) -> None:
    # Carga el modelo en Ollama y lo mantiene en memoria 30 minutos.
    async with httpx.AsyncClient(timeout=120) as client:
        response = await client.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": service._settings.model,
                "prompt": WARMUP_TEXT[language],
                "stream": False,
                "think": False,
                "keep_alive": "30m",
                "options": {"num_predict": 1},
            },
        )
        response.raise_for_status()


# ---------------------------------------------------------------- catálogo

WHISPER_TURBO = "deepdml/faster-whisper-large-v3-turbo-ct2"
PIPER_GPL = "motor Piper GPL-3.0"

OPTIONS: list[ModelOption] = [
    ModelOption(
        id="whisper-small",
        category="stt",
        name="Whisper small (faster-whisper, int8)",
        license="MIT",
        languages=("es", "en"),
        default_for=("es", "en"),
        check=whisper_check("small"),
        create=whisper_factory("small"),
        warm_up=whisper_warm_up,
    ),
    ModelOption(
        id="whisper-turbo",
        category="stt",
        name="Whisper large-v3-turbo (faster-whisper, int8)",
        license="MIT",
        languages=("es", "en"),
        default_for=(),
        check=whisper_check(WHISPER_TURBO),
        create=whisper_factory(WHISPER_TURBO),
        warm_up=whisper_warm_up,
    ),
    ModelOption(
        id="qwen3-1.7b",
        category="llm",
        name="Qwen3 1.7B (Ollama)",
        license="Apache-2.0",
        languages=("es", "en"),
        default_for=(),
        check=ollama_check("qwen3:1.7b"),
        create=ollama_factory("qwen3:1.7b"),
        warm_up=ollama_warm_up,
    ),
    ModelOption(
        # `qwen3:4b` en Ollama es la variante Thinking-2507, que siempre razona:
        # para voz se usa la variante Instruct-2507, sin razonamiento.
        id="qwen3-4b",
        category="llm",
        name="Qwen3 4B Instruct 2507 (Ollama)",
        license="Apache-2.0",
        languages=("es", "en"),
        default_for=("es", "en"),
        check=ollama_check("qwen3:4b-instruct"),
        create=ollama_factory("qwen3:4b-instruct"),
        warm_up=ollama_warm_up,
        supports_tasks=True,
    ),
    ModelOption(
        id="piper-es",
        category="tts",
        name="Piper es_MX claude (high)",
        license=f"Voz Apache-2.0 · {PIPER_GPL}",
        languages=("es",),
        default_for=("es",),
        check=piper_check("es_MX-claude-high"),
        create=piper_factory("es_MX-claude-high"),
        warm_up=piper_warm_up,
        speak=piper_speak,
    ),
    ModelOption(
        id="piper-en",
        category="tts",
        name="Piper en_US amy (medium)",
        license=f"Voz: mimic3-voices (Hi-Fi TTS), revisar · {PIPER_GPL}",
        languages=("en",),
        default_for=("en",),
        check=piper_check("en_US-amy-medium"),
        create=piper_factory("en_US-amy-medium"),
        warm_up=piper_warm_up,
        speak=piper_speak,
    ),
]


# Opciones añadidas en `add-more-speech-models`. Los STT usan MLX (Apple Silicon);
# los TTS, ONNX en CPU. Ninguna es valor por defecto hasta tener mediciones.
OPTIONS += [
    ModelOption(
        id="qwen3-asr-0.6b",
        category="stt",
        name="Qwen3-ASR 0.6B (MLX)",
        license="Apache-2.0",
        languages=("es", "en"),
        default_for=(),
        check=mlx_check("mlx_qwen3_asr", QWEN3_ASR_REPOS["0.6b"]),
        create=qwen3_asr_factory(QWEN3_ASR_REPOS["0.6b"]),
        warm_up=segmented_stt_warm_up,
        supports_partials=True,
    ),
    ModelOption(
        id="qwen3-asr-1.7b",
        category="stt",
        name="Qwen3-ASR 1.7B (MLX)",
        license="Apache-2.0",
        languages=("es", "en"),
        default_for=(),
        check=mlx_check("mlx_qwen3_asr", QWEN3_ASR_REPOS["1.7b"]),
        create=qwen3_asr_factory(QWEN3_ASR_REPOS["1.7b"]),
        warm_up=segmented_stt_warm_up,
        supports_partials=True,
    ),
    ModelOption(
        id="parakeet-v3",
        category="stt",
        name="Parakeet v3 (detecta idioma)",
        license="CC-BY-4.0 (requiere atribución a NVIDIA)",
        languages=("es", "en"),
        default_for=(),
        check=mlx_check("parakeet_mlx", PARAKEET_REPO, "model.safetensors"),
        create=parakeet_factory(PARAKEET_REPO),
        warm_up=segmented_stt_warm_up,
        supports_partials=True,
    ),
    ModelOption(
        id="kokoro",
        category="tts",
        name="Kokoro 82M v1.0 (ONNX)",
        license="Apache-2.0 · fonemizador espeak-ng GPL-3.0",
        languages=("es", "en"),
        default_for=(),
        check=local_files_check("kokoro_onnx", "Kokoro", [KOKORO_DIR / f for f in KOKORO_FILES]),
        create=kokoro_factory,
        warm_up=kokoro_warm_up,
        speak=kokoro_speak,
    ),
    ModelOption(
        id="supertonic",
        category="tts",
        name="Supertonic 3 (ONNX)",
        license="OpenRAIL-M (restricciones de uso) · código MIT",
        languages=("es", "en"),
        default_for=(),
        check=local_files_check(
            "supertonic", "Supertonic", [SUPERTONIC_DIR / SUPERTONIC_MODEL / "onnx"]
        ),
        create=supertonic_factory,
        warm_up=supertonic_warm_up,
        speak=supertonic_speak,
    ),
]

# Opciones añadidas en `add-cohere-orukeet-ribbon-stt`. Ribbon 1 corre en CPU.
# «detecta idioma» va en el nombre, que es corto para que no se corte a 390 px.
OPTIONS += [
    ModelOption(
        id="cohere-nano",
        category="stt",
        name="Cohere Transcribe 2 Nano",
        license="Apache-2.0",
        languages=("es", "en"),
        default_for=(),
        check=mlx_check("mlx_audio", COHERE_REPO),
        create=cohere_factory,
        warm_up=segmented_stt_warm_up,
        supports_partials=True,
    ),
    ModelOption(
        id="orukeet",
        category="stt",
        name="Orukeet (detecta idioma)",
        license="CC-BY-SA-4.0 (requiere atribución y compartir igual)",
        languages=("es", "en"),
        default_for=(),
        check=mlx_check("parakeet_mlx", ORUKEET_REPO, "model.safetensors"),
        create=parakeet_factory(ORUKEET_REPO),
        warm_up=segmented_stt_warm_up,
        supports_partials=True,
    ),
    ModelOption(
        id="ribbon-1",
        category="stt",
        name="Ribbon 1 (detecta idioma)",
        license="AGPL-3.0 (puede obligar a publicar el código)",
        languages=("es", "en"),
        default_for=(),
        check=local_files_check("sherpa_onnx", "Ribbon 1", [RIBBON_DIR / f for f in RIBBON_FILES]),
        create=ribbon_factory,
        warm_up=segmented_stt_warm_up,
        supports_partials=True,
    ),
]


# ---------------------------------------------------------------- voces clonadas


def voice_option_id(voice_id: str) -> str:
    return f"voice-{voice_id}"


@dataclass(frozen=True)
class CloningModel:
    """Modelo que clona voces. Todos usan el motor de `app/tts_qwen3.py`."""

    id: str
    name: str
    license: str
    languages: tuple[str, ...]
    repo: str

    async def check(self) -> CheckResult:
        available, reason = await mlx_check("mlx_audio", self.repo)()
        if not available:
            return available, reason
        # Sin esta carpeta el modelo carga, pero no puede usar el fragmento.
        if hf_local_path(self.repo, "speech_tokenizer/model.safetensors") is None:
            return False, f"Descarga incompleta de '{self.repo}': {DOWNLOAD_HINT}"
        return True, None

    def to_dict(self, available: bool, reason: str | None) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "license": self.license,
            "languages": list(self.languages),
            "default": self.id == voices.DEFAULT_CLONING_MODEL,
            "available": available,
            "reason": reason,
        }


# Para añadir otro: su entrada aquí, su revisión en `HF_REVISIONS` y su descarga en
# `scripts/download_models.py`. La interfaz lo muestra sin más cambios.
CLONING_MODELS: list[CloningModel] = [
    CloningModel(
        id=voices.DEFAULT_CLONING_MODEL,
        name="Qwen3-TTS 0.6B Base (MLX, 8 bits)",
        license="Apache-2.0",
        languages=("es", "en"),
        repo=QWEN3_TTS_REPO,
    ),
]


def get_cloning_model(model_id: str) -> CloningModel | None:
    return next((m for m in CLONING_MODELS if m.id == model_id), None)


def cloned_voice_check(voice: voices.Voice) -> Callable[[], Awaitable[CheckResult]]:
    async def check() -> CheckResult:
        model = get_cloning_model(voice.model)
        if model is None:
            return False, "El modelo de esta voz ya no está en el catálogo: edítala y elige otro"
        available, reason = await model.check()
        if not available:
            return available, reason
        if not voice.reference.exists():
            return False, "Falta el audio de esta voz: bórrala y créala de nuevo"
        return True, None

    return check


def cloned_voice_model_path(voice: voices.Voice) -> str:
    """Carpeta del modelo de la voz. Llamar solo si `cloned_voice_check` lo dio por bueno."""
    return hf_local_path(get_cloning_model(voice.model).repo)


def cloned_voice_option(voice: voices.Voice) -> ModelOption:
    def create(language: str):
        from app.tts_qwen3 import ClonedVoiceTTSService

        return ClonedVoiceTTSService(
            model_path=cloned_voice_model_path(voice), voice=voice, language=language
        )

    model = get_cloning_model(voice.model)
    return ModelOption(
        id=voice_option_id(voice.id),
        category="tts",
        name=f"{voice.name} (clonada)",
        license=f"{model.license if model else 'Modelo retirado'} · usar solo con tu voz o con permiso de su dueño",
        languages=model.languages if model else ("es", "en"),
        default_for=(),
        check=cloned_voice_check(voice),
        create=create,
        warm_up=cloned_voice_warm_up,
    )


def options() -> list[ModelOption]:
    """El catálogo completo: las opciones fijas y una por cada voz clonada."""
    return OPTIONS + [cloned_voice_option(v) for v in voices.list_voices()]


def get_option(category: str, option_id: str) -> ModelOption | None:
    return next((o for o in options() if o.category == category and o.id == option_id), None)


def default_option(category: str, language: str) -> ModelOption:
    return next(o for o in OPTIONS if o.category == category and language in o.default_for)


def defaults() -> dict[str, dict[str, str]]:
    return {
        lang.id: {cat: default_option(cat, lang.id).id for cat in CATEGORIES} for lang in LANGUAGES
    }


async def catalog() -> dict[str, Any]:
    """Respuesta de GET /models: idiomas, opciones por categoría y valores por defecto."""
    current = options()
    results = await asyncio.gather(*(o.check() for o in current))
    data: dict[str, Any] = {
        "languages": [
            {"id": lang.id, "name": lang.name, "default": lang.default} for lang in LANGUAGES
        ],
        "defaults": defaults(),
    }
    for cat in CATEGORIES:
        data[cat] = [
            o.to_dict(available, reason)
            for o, (available, reason) in zip(current, results, strict=True)
            if o.category == cat
        ]
    checks = await asyncio.gather(*(m.check() for m in CLONING_MODELS))
    data["cloning"] = [m.to_dict(*c) for m, c in zip(CLONING_MODELS, checks, strict=True)]
    return data


# ---------------------------------------------------------------- validación


class SelectionError(ValueError):
    """Selección inválida; `category` es "language", "stt", "llm" o "tts"."""

    def __init__(self, category: str, message: str):
        super().__init__(message)
        self.category = category
        self.message = message


@dataclass(frozen=True)
class Selection:
    language: str
    stt: ModelOption
    llm: ModelOption
    tts: ModelOption

    def ids(self) -> dict[str, str]:
        return {"stt": self.stt.id, "llm": self.llm.id, "tts": self.tts.id}


async def resolve_selection(
    language: str | None = None,
    stt: str | None = None,
    llm: str | None = None,
    tts: str | None = None,
) -> Selection:
    """Completa valores por defecto y valida la combinación. Lanza SelectionError."""
    language = language or DEFAULT_LANGUAGE
    if language not in {lang.id for lang in LANGUAGES}:
        raise SelectionError("language", f"El idioma '{language}' no está disponible")

    chosen: dict[str, ModelOption] = {}
    for cat, option_id in (("stt", stt), ("llm", llm), ("tts", tts)):
        option = get_option(cat, option_id) if option_id else default_option(cat, language)
        if option is None:
            raise SelectionError(cat, f"No existe la opción '{option_id}' en {cat}")
        if language not in option.languages:
            raise SelectionError(cat, f"La opción '{option.id}' no admite el idioma '{language}'")
        available, reason = await option.check()
        if not available:
            raise SelectionError(cat, f"La opción '{option.id}' no está disponible: {reason}")
        chosen[cat] = option
    return Selection(language=language, **chosen)

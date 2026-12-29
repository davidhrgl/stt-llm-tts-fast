"""Arma el pipeline de Pipecat para un idioma y una combinación de modelos.

transport.input() → STT → agregador de usuario (VAD + Smart Turn) → LLM → TTS
                 → transport.output() → agregador de asistente
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from loguru import logger
from pipecat.audio.turn.smart_turn.base_smart_turn import SmartTurnParams
from pipecat.audio.turn.smart_turn.local_smart_turn_v3 import LocalSmartTurnAnalyzerV3
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.frames.frames import LLMTextFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.turns.user_start import VADUserTurnStartStrategy
from pipecat.turns.user_stop import TurnAnalyzerUserTurnStopStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from pipecat.utils.text.base_text_aggregator import Aggregation, TextType
from pipecat.utils.text.simple_text_aggregator import SimpleTextAggregator

from app import charts
from app.echo import EchoFilter, EchoReference
from app.registry import Selection, voice_option_id
from app.stt_mlx import MLX_EXECUTOR
from app.tasks import INSTRUCTIONS, TaskManager, warm_up_prompts

SYSTEM_PROMPTS = {
    "es": (
        "Eres un asistente de voz amable. Responde siempre en español, con una o dos "
        "frases cortas y naturales para ser leídas en voz alta. No uses markdown, listas, "
        "emojis ni símbolos especiales."
    ),
    "en": (
        "You are a friendly voice assistant. Always answer in English, with one or two "
        "short, natural sentences meant to be spoken aloud. Do not use markdown, lists, "
        "emojis or special symbols."
    ),
}


@dataclass
class Services:
    stt: Any
    llm: Any
    tts: Any


def create_services(selection: Selection) -> Services:
    """Crea los servicios (Whisper y Piper cargan su modelo aquí)."""
    tts = selection.tts.create(selection.language)
    use_first_clause_aggregator(tts)
    stt = selection.stt.create(selection.language)
    if use_partials(selection, stt):
        stt.partials = True
    return Services(
        stt=stt,
        llm=selection.llm.create(selection.language),
        tts=tts,
    )


def use_partials(selection: Selection, stt: Any) -> bool:
    """Si se transcribe mientras el usuario habla.

    Una voz clonada usa el mismo hilo que los STT de MLX y esa combinación ya pierde
    turnos: ahí no se añade más trabajo.
    """
    if not selection.stt.supports_partials:
        return False
    cloned = selection.tts.id.startswith(voice_option_id(""))
    return not (cloned and stt.executor is MLX_EXECUTOR)


# ---------------------------------------------------------------- calentamiento


async def warm_up(services: Services, selection: Selection) -> None:
    """Deja los modelos listos para que el primer turno no pague su carga."""
    loop = asyncio.get_running_loop()
    started = loop.time()
    pending = []
    for option, service in (
        (selection.stt, services.stt),
        (selection.llm, services.llm),
        (selection.tts, services.tts),
    ):
        if option.warm_up is None:
            logger.warning("La opción {} no define calentamiento", option.id)
            continue
        pending.append(option.warm_up(service, selection.language))
    await asyncio.gather(*pending)
    if selection.llm.supports_tasks:
        language = selection.language
        prompt = system_prompt(language, with_tasks=True)
        await asyncio.gather(
            warm_up_prompts(services.llm._settings.model, prompt, language),
            asyncio.to_thread(charts.preload),
        )
    logger.info(
        "Calentamiento terminado en {:.1f} s ({})",
        loop.time() - started,
        selection.ids(),
    )


def system_prompt(language: str, with_tasks: bool) -> str:
    return SYSTEM_PROMPTS[language] + (INSTRUCTIONS[language] if with_tasks else "")


def build_context(language: str, tasks: TaskManager | None = None) -> LLMContext:
    messages = [{"role": "system", "content": system_prompt(language, tasks is not None)}]
    return LLMContext(messages=messages, tools=tasks.tools()) if tasks else LLMContext(messages=messages)


def build_pipeline(
    transport,
    services: Services,
    language: str,
    tasks: TaskManager | None = None,
    echo_filter: EchoFilter | None = None,
):
    """Devuelve el `Pipeline` para un transporte ya creado. Con `tasks`, el LLM puede delegar.

    `echo_filter` es el filtro de entrada del transporte: aquí se le da lo que va sonando.
    """
    context = build_context(language, tasks)
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            vad_analyzer=SileroVADAnalyzer(),
            user_turn_strategies=user_turn_strategies(),
        ),
    )
    return Pipeline(
        [
            transport.input(),
            services.stt,
            user_aggregator,
            services.llm,
            ThinkFilter(),
            services.tts,
            transport.output(),
            *([EchoReference(echo_filter)] if echo_filter else []),
            assistant_aggregator,
        ]
    )


# ---------------------------------------------------------------- turnos del usuario

# Silencio máximo antes de cerrar el turno cuando Smart Turn cree que la frase quedó
# incompleta (Pipecat usa 3 s). Con 3 s, frases cortas como «¡Adiós!» tardaban 3,7 s.
SMART_TURN_STOP_SECS = 1.5


def user_turn_strategies() -> UserTurnStrategies:
    """Turno: empieza solo con voz (VAD) y termina con Smart Turn v3.

    Pipecat también abre un turno cuando llega una transcripción sin turno activo
    (`TranscriptionUserTurnStartStrategy`). Con un STT lento como whisper-turbo, la
    transcripción tardía de la frase anterior abría un turno nuevo e interrumpía al
    agente, así que aquí solo cuenta la voz.
    """
    return UserTurnStrategies(
        start=[VADUserTurnStartStrategy()],
        stop=[
            TurnAnalyzerUserTurnStopStrategy(
                turn_analyzer=LocalSmartTurnAnalyzerV3(
                    params=SmartTurnParams(stop_secs=SMART_TURN_STOP_SECS)
                )
            )
        ],
    )


# ---------------------------------------------------------------- texto hacia el TTS

# Largo mínimo del primer fragmento cortado en coma: más corto suena entrecortado.
MIN_FIRST_CLAUSE_CHARS = 20
CLAUSE_PUNCTUATION = ",;:"


class FirstClauseTextAggregator(SimpleTextAggregator):
    """Como el agregador por frases de Pipecat, pero el primer fragmento de cada
    respuesta puede cortarse en una coma (o `;`, `:`).

    Piper solo empieza a sintetizar cuando recibe un fragmento completo; con frases
    largas eso añadía ~0,7 s antes del primer audio. Cortar solo el primer fragmento
    adelanta el audio sin trocear el resto de la respuesta, que conserva la entonación
    de frase completa.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._first_sent = False

    async def aggregate(self, text: str):
        if self._aggregation_type == TextType.TOKEN or self._first_sent:
            async for aggregation in super().aggregate(text):
                self._first_sent = True
                yield aggregation
            return
        for i, char in enumerate(text):
            self._text += char
            result = await self._check_sentence_with_lookahead(char)
            # Se corta en el espacio que sigue a la coma, no en la coma misma: así
            # «02:00» o «1,5» no se parten.
            clause = self._text[:-1]
            if (
                result is None
                and char.isspace()
                and clause[-1:] in tuple(CLAUSE_PUNCTUATION)
                and len(clause.strip()) >= MIN_FIRST_CLAUSE_CHARS
            ):
                result = Aggregation(text=clause.strip(" "), type=TextType.SENTENCE)
                await super().reset()
            if result is not None:
                self._first_sent = True
                yield result
                # El resto del texto de este token sigue el camino normal por frases.
                async for aggregation in super().aggregate(text[i + 1 :]):
                    yield aggregation
                return

    async def flush(self):
        # Fin de la respuesta: la siguiente vuelve a poder cortar su primer fragmento,
        # aunque el búfer ya esté vacío (en ese caso el `flush` base no llama a `reset`).
        result = await super().flush()
        self._first_sent = False
        return result

    async def handle_interruption(self):
        await super().handle_interruption()
        self._first_sent = False

    async def reset(self):
        await super().reset()
        self._first_sent = False


def use_first_clause_aggregator(tts) -> None:
    """Cambia el agregador de texto del TTS (Pipecat 1.18 no lo acepta como parámetro)."""
    current = tts._text_aggregator
    tts._text_aggregator = FirstClauseTextAggregator(
        aggregation_type=current._aggregation_type, language=current.language
    )


class ThinkFilter(FrameProcessor):
    """Quita bloques <think>…</think> del texto del LLM antes del TTS.

    Con `reasoning_effort: "none"` Qwen3 no debería emitirlos; esto es una red
    de seguridad. El texto llega en trozos, así que se recuerda si estamos dentro.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._inside = False

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        if isinstance(frame, LLMTextFrame):
            text = self.filter_text(frame.text)
            if not text:
                return
            frame.text = text
        await self.push_frame(frame, direction)

    def filter_text(self, chunk: str) -> str:
        out = []
        while chunk:
            if self._inside:
                end = chunk.find("</think>")
                if end < 0:
                    break
                chunk = chunk[end + len("</think>") :]
                self._inside = False
            else:
                start = chunk.find("<think>")
                if start < 0:
                    out.append(chunk)
                    break
                out.append(chunk[:start])
                chunk = chunk[start + len("<think>") :]
                self._inside = True
        return "".join(out)

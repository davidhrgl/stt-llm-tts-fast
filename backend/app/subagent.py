"""El subagente: pide herramientas al LLM hasta tener la respuesta y la comprueba.

No conoce Pipecat ni la sesión: recibe una petición y avisa de cada paso.
"""

from __future__ import annotations

import asyncio
import json
import random
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

import httpx
from loguru import logger

from app import charts, hr
from app.registry import OLLAMA_URL

MAX_ROUNDS = 6
TOOL_SECS = (1.0, 4.0)  # espera simulada de cada herramienta
CHART_TOOL = "create_chart"

# Si contesta sin consultar nada se le insiste una vez: suele ser una petición mal oída.
NUDGE = {
    "es": "No has consultado ningún dato. La petición viene de voz y puede tener palabras mal oídas: elige la herramienta más parecida y llámala.",
    "en": "You have not looked anything up. The request comes from speech and may contain misheard words: pick the closest tool and call it.",
}

PROMPTS = {
    "es": (
        "Eres analista de Recursos Humanos. Obtén los datos con las herramientas; nunca inventes "
        "cifras. Usa solo las consultas que hagan falta. Si piden un gráfico, consulta primero los "
        "datos y después llama a create_chart. Al terminar responde en español con una o dos frases "
        "cortas para leer en voz alta, sin markdown, con el hallazgo principal. Copia las cifras de "
        "los hechos tal como aparecen y no calcules otras."
    ),
    "en": (
        "You are a Human Resources analyst. Get the data with the tools; never make up figures. Use "
        "only the queries you need. If a chart is requested, query the data first and then call "
        "create_chart. When done, answer in English with one or two short sentences to be read "
        "aloud, no markdown, giving the main finding. Copy the figures from the facts exactly as "
        "written and do not compute others."
    ),
}
CHART_WORDS = re.compile(r"gr[aá]fic|\bchart|\bgraph|\bplot", re.IGNORECASE)

StepCallback = Callable[[str, str], Awaitable[None]]  # (etiqueta, "running" | "done")
ChatCallback = Callable[[list[dict], list[dict]], Awaitable[dict[str, Any]]]


@dataclass
class Chart:
    png: bytes
    title: str
    interpretation: str


class NoData(Exception):
    """El subagente terminó sin consultar nada."""


@dataclass
class Outcome:
    summary: str  # lo que se cuenta en voz y se lee en la tarjeta
    facts: list[str]
    data: dict[str, Any] = field(default_factory=dict)
    chart: Chart | None = None


def ollama_chat(model: str, slot: asyncio.Semaphore, max_tokens: int = 400) -> ChatCallback:
    """Una petición al LLM. `slot` deja siempre un hueco de Ollama libre para la voz."""

    async def chat(messages: list[dict], tools: list[dict]) -> dict[str, Any]:
        async with slot, httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                f"{OLLAMA_URL}/v1/chat/completions",
                json={"model": model, "messages": messages, "tools": tools,
                      "reasoning_effort": "none", "temperature": 0.2, "max_tokens": max_tokens},
            )
            response.raise_for_status()
        return response.json()["choices"][0]["message"]

    return chat


def tool_schemas(language: str) -> list[dict]:
    def schema(name: str, description: str, properties: dict) -> dict:
        parameters = {"type": "object", "properties": properties, "required": []}
        return {"type": "function", "function": {"name": name, "description": description, "parameters": parameters}}

    def prop(name: str) -> dict:
        extra = {"enum": hr.DEPARTMENTS[language]} if name == "department" else {}
        return {"type": "string", "description": hr.PARAMS[name][language], **extra}

    chart = {
        "es": "Crea un gráfico con los últimos datos consultados.",
        "en": "Creates a chart from the most recently queried data.",
    }[language]
    title = {"type": "string", "description": "Título corto" if language == "es" else "Short title"}
    return [
        *(schema(t.name, t.description[language], {p: prop(p) for p in t.params}) for t in hr.TOOLS),
        schema(CHART_TOOL, chart, {"title": title}),
    ]


class Subagent:
    def __init__(
        self,
        language: str,
        chat: ChatCallback,
        on_step: StepCallback,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._language = language
        self._chat = chat
        self._on_step = on_step
        self._sleep = sleep
        self._facts: list[str] = []
        self._data: dict[str, Any] = {}
        self._dataset: hr.Dataset | None = None
        self._chart: Chart | None = None
        self._missing: list[str] = []
        self._calls: list[tuple[str, dict[str, str]]] = []

    async def run(self, request: str) -> Outcome:
        messages: list[dict] = [
            {"role": "system", "content": PROMPTS[self._language]},
            {"role": "user", "content": request},
        ]
        schemas = tool_schemas(self._language)
        text = ""
        for round_number in range(MAX_ROUNDS):
            if round_number == 0:
                message = await self._chat(messages, schemas)
            else:
                async with self._step("Analizando los datos" if self._chart is None else "Redactando el resumen"):
                    message = await self._chat(messages, schemas)
            calls = message.get("tool_calls") or []
            if not calls and round_number == 0:
                messages += [message, {"role": "user", "content": NUDGE[self._language]}]
                continue
            if not calls:
                text = message.get("content") or ""
                break
            messages.append(message)
            for call in calls:
                output = await self._call(call["function"])
                messages.append({
                    "role": "tool", "tool_call_id": call["id"],
                    "content": json.dumps(output, ensure_ascii=False),
                })

        if self._chart is None and self._dataset is not None and CHART_WORDS.search(request):
            await self._make_chart("")  # lo pidieron y el modelo lo olvidó
        if not self._facts and not self._missing:
            raise NoData
        return Outcome(self._summary(text), self._facts, self._data, self._chart)

    # ------------------------------------------------------------ herramientas

    def _step(self, label: str) -> _Step:
        return _Step(self._on_step, label)

    async def _call(self, function: dict) -> dict[str, Any]:
        name = function.get("name", "")
        try:
            args = json.loads(function.get("arguments") or "{}")
        except json.JSONDecodeError:
            args = {}
        if name == CHART_TOOL:
            return await self._make_chart(str(args.get("title") or ""))
        tool = next((t for t in hr.TOOLS if t.name == name), None)
        if tool is None:
            return {"error": f"No existe la herramienta {name}"}
        args = {k: v.strip() for k, v in args.items() if k in tool.params and isinstance(v, str) and v.strip()}
        # El modelo a veces recorre los departamentos uno a uno: la segunda vez se le da la
        # comparación completa, que además es lo que hay que dibujar.
        others = [a.get("department") for n, a in self._calls if n == name]
        if args.get("department") and any(d != args["department"] for d in others):
            args.pop("department")
        if (name, args) in self._calls:
            return {"hechos": self._facts, "nota": "Consulta repetida: ya tienes estos datos."}
        self._calls.append((name, args))
        async with self._step(tool.label):
            await self._sleep(random.uniform(*TOOL_SECS))
            try:
                result = tool.run(self._language, **args)
            except hr.NotFound as err:
                self._missing.append(str(err))
                return {"error": str(err)}
        self._facts += [f for f in result.facts if f not in self._facts]
        self._data[name] = result.data
        self._dataset = result.dataset or self._dataset
        return {"datos": result.data, "hechos": result.facts}

    async def _make_chart(self, title: str) -> dict[str, Any]:
        if self._dataset is None:
            return {"error": "No hay datos para dibujar: consulta primero" if self._language == "es"
                    else "There is no data to draw: run a query first"}
        dataset = self._dataset
        async with self._step("Creando el gráfico"):
            await self._sleep(random.uniform(*TOOL_SECS))
            title = title or dataset.title
            png = await asyncio.to_thread(charts.render, dataset, title, self._language)
        interpretation = " ".join(hr.interpret(dataset, self._language))
        self._chart = Chart(png, title, interpretation)
        return {"ok": True, "hechos": [interpretation]}

    # ------------------------------------------------------------ resumen

    def _summary(self, text: str) -> str:
        """El texto del modelo si sus cifras salen de los datos; si no, los hechos tal cual."""
        if not self._facts:
            return self._missing[-1]
        text = " ".join(re.sub(r"[*_#`]", "", text).split())
        known = figures(" ".join(self._facts) + " " + json.dumps(self._data, ensure_ascii=False))
        unknown = figures(text) - known
        if text and not unknown and len(text) <= 400:
            return text
        logger.info("Resumen descartado (cifras ajenas: {}): {}", unknown or "ninguna", text)
        return " ".join(self._facts[:3])


class _Step:
    """Avisa al empezar y al terminar un paso."""

    def __init__(self, notify: StepCallback, label: str) -> None:
        self._notify, self._label = notify, label

    async def __aenter__(self) -> None:
        await self._notify(self._label, "running")

    async def __aexit__(self, *_exc) -> None:
        await self._notify(self._label, "done")


# Cifras escritas con letras que un resumen podría colar. «Uno» y «dos» se usan para
# contar cosas («los dos departamentos»), así que no se vigilan.
NUMBER_WORDS = {
    word: value
    for words in (
        "tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis "
        "diecisiete dieciocho diecinueve veinte",
        "three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
        "seventeen eighteen nineteen twenty",
    )
    for value, word in enumerate(words.split(), start=3)
} | {w: v for v, ws in ((30, "treinta thirty"), (40, "cuarenta forty"), (50, "cincuenta fifty"),
                        (60, "sesenta sixty"), (70, "setenta seventy"), (80, "ochenta eighty"),
                        (90, "noventa ninety"), (100, "cien hundred")) for w in ws.split()}


def figures(text: str) -> set[float]:
    """Cifras de un texto, en notación española o inglesa: «1.430», «1,430» y «5,4»."""
    found = set()
    for token in re.findall(r"\d+(?:[.,]\d+)*", text):
        if re.fullmatch(r"\d{1,3}([.,]\d{3})+", token):
            found.add(float(re.sub(r"[.,]", "", token)))
        else:
            found.add(float(token.replace(",", ".")) if token.count(",") + token.count(".") == 1
                      else float(re.sub(r"[.,]", "", token)))
    for word in re.findall(r"[a-záéíóúñ]+", text.lower()):
        if word in NUMBER_WORDS:
            found.add(float(NUMBER_WORDS[word]))
    return found

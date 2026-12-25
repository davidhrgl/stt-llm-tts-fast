"""Tareas en segundo plano: un subagente (worker de Pipecat) por cada petición delegada.

petición → `start_task` → TaskManager → TaskWorker (bus) → Subagent
                              ├→ interfaz: un mensaje `task` en cada cambio
                              └→ voz: aviso al empezar y resultado en una pausa
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from loguru import logger
from pipecat.adapters.llm.schemas.function_schema import FunctionSchema
from pipecat.adapters.llm.schemas.tools_schema import ToolsSchema
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    FunctionCallResultProperties,
    LLMMessagesAppendFrame,
    TTSSpeakFrame,
    UserStartedSpeakingFrame,
    UserStoppedSpeakingFrame,
)
from pipecat.observers.base_observer import BaseObserver, FramePushed
from pipecat.pipeline.job_context import JobParams
from pipecat.pipeline.job_decorator import job
from pipecat.processors.frame_processor import FrameDirection
from pipecat.workers.base_worker import BaseWorker

from app.charts import ChartStore
from app.notices import NoticeQueue
from app.subagent import PROMPTS, ChatCallback, NoData, Outcome, Subagent, ollama_chat, tool_schemas

MAX_TASKS = 3
TASK_TIMEOUT_SECS = 60
POLL_SECS = 0.1

# ---------------------------------------------------------------- textos

INSTRUCTIONS = {
    "es": (
        " Además tienes acceso a los datos de Recursos Humanos de la empresa con la herramienta "
        "start_task: plantilla, ausentismo, rotación y motivos de salida, vacaciones de cada "
        "empleado, vacantes, candidatos por etapa y nómina. Ante cualquier pregunta, análisis, "
        "reporte o gráfico sobre la empresa o su gente, tu única respuesta es llamar a start_task; "
        "el usuario está autorizado a ver esos datos. No anuncies que lo vas a consultar ni pidas "
        "permiso: llama a la herramienta. El resultado llega solo, más tarde: mientras tanto no "
        "digas que ya está ni hables de él. No inventes datos. Si lo que preguntan ya está en la "
        "conversación, contesta con eso. Para saludos, charla, definiciones o cultura general, "
        "contesta tú sin herramientas.\n"
        "Llamas a start_task con: «¿Cuánta gente trabaja en ventas?», «Hazme una gráfica del "
        "ausentismo», «¿Cuántos días libres tiene Ana Torres?», «¿Por qué renuncian los "
        "empleados?», «Y también revisa la nómina».\n"
        "Contestas tú: «¿Cuál es la capital de Italia?», «¿Qué es la rotación de personal?», "
        "«Gracias, muy bien»."
    ),
    "en": (
        " You also have access to the company's Human Resources data through the start_task tool: "
        "headcount, absenteeism, turnover and reasons for leaving, each employee's vacation days, "
        "open positions, candidates by stage, and payroll. For any question, analysis, report or "
        "chart about the company or its people, your only response is to call start_task; the user "
        "is authorized to see that data. Do not announce that you will check or ask permission: "
        "call the tool. The result arrives by itself later: until then do not say it is ready or "
        "talk about it. Never make up data. If the answer is already in the conversation, use it. "
        "For greetings, small talk, definitions or general knowledge, answer yourself without "
        "tools.\n"
        "You call start_task for: “How many people work in sales?”, “Make me a chart of "
        "absenteeism”, “How many days off does Ana Torres have?”, “Why do employees quit?”, “And "
        "check payroll too”.\n"
        "You answer yourself: “What is the capital of Italy?”, “What does staff turnover mean?”, "
        "“Thanks, great”."
    ),
}
TOOL_TEXT = {
    "es": {
        "description": (
            "Consulta, analiza o dibuja datos de Recursos Humanos: plantilla, ausentismo, rotación "
            "y motivos de salida, vacaciones de un empleado, vacantes, candidatos y nómina."
        ),
        "title": "Qué hay que averiguar, de dos a seis palabras, con nombres y departamentos. Ejemplo: «Ausentismo en ventas».",
        "request": "{title}. Haz solo esto. Palabras del usuario: «{words}»",
    },
    "en": {
        "description": (
            "Looks up, analyzes or charts Human Resources data: headcount, absenteeism, turnover "
            "and reasons for leaving, an employee's vacation days, open positions, candidates and "
            "payroll."
        ),
        "title": "What to find out, in two to six words, with names and departments. Example: “Absenteeism in sales”.",
        "request": "{title}. Do only this. The user's words: “{words}”",
    },
}
SPEECH = {
    "es": {
        "started": "Voy a revisarlo: {title}. Te aviso en cuanto lo tenga.",
        "full": "Ya tengo tres tareas en marcha. Espera a que termine alguna y me lo vuelves a pedir.",
        "done": "Ya tengo el resultado de {title}. {summary}",
        "chart": "Ya tengo el resultado de {title}, con un gráfico en pantalla. {summary}",
        "error": "No pude terminar la tarea {title}. Si quieres, lo intento de nuevo.",
        "context": "Datos de la tarea «{title}», ya contada al usuario. Úsalos si pregunta más: {data}",
    },
    "en": {
        "started": "I'm on it: {title}. I'll let you know as soon as it's ready.",
        "full": "I already have three tasks running. Wait for one to finish and ask me again.",
        "done": "I have the result for {title}. {summary}",
        "chart": "I have the result for {title}, with a chart on screen. {summary}",
        "error": "I couldn't finish the task {title}. I can try again if you like.",
        "context": "Data from the task “{title}”, already told to the user. Use it if they ask more: {data}",
    },
}


def last_user_words(messages: list[Any]) -> str:
    """Lo último que dijo el usuario; una pausa puede haberlo partido en varios mensajes."""
    words: list[str] = []
    for message in reversed(messages):
        role, content = message.get("role"), message.get("content")
        if role == "user" and isinstance(content, str):
            words.insert(0, content.strip())
        elif words:
            break
    return " ".join(words)


def tools_schema(language: str, handler=None) -> ToolsSchema:
    text = TOOL_TEXT[language]
    schema = FunctionSchema(
        name="start_task",
        description=text["description"],
        properties={"title": {"type": "string", "description": text["title"]}},
        required=["title"],
        handler=handler,
    )
    return ToolsSchema(standard_tools=[schema])


async def warm_up_prompts(model: str, system_prompt: str, language: str) -> None:
    """Ollama guarda procesadas las instrucciones del agente y las del subagente.

    Son largas: sin esto, el primer turno y la primera tarea pagan su lectura.
    """
    chat = ollama_chat(model, asyncio.Semaphore(1), max_tokens=1)
    schemas = tools_schema(language).standard_tools
    tools = [{"type": "function", "function": t.to_default_dict()} for t in schemas]
    for prompt, prompt_tools in ((PROMPTS[language], tool_schemas(language)), (system_prompt, tools)):
        messages = [{"role": "system", "content": prompt}, {"role": "user", "content": "."}]
        await chat(messages, prompt_tools)


# ---------------------------------------------------------------- tarea


@dataclass
class Task:
    id: str
    title: str
    request: str
    state: str = "queued"  # queued | working | ready | presented | error
    steps: list[dict[str, Any]] = field(default_factory=list)
    summary: str | None = None
    error: str | None = None
    chart: dict[str, str] | None = None
    context: str = ""

    @property
    def running(self) -> bool:
        return self.state in ("queued", "working")

    def to_message(self) -> dict[str, Any]:
        return {
            "type": "task", "id": self.id, "title": self.title, "state": self.state,
            "steps": [{k: s[k] for k in ("label", "state", "ms")} for s in self.steps],
            "summary": self.summary, "error": self.error, "chart": self.chart,
        }


class TaskWorker(BaseWorker):
    """Un subagente. Vive lo que dura su tarea."""

    def __init__(self, name: str, language: str, chat: ChatCallback, outcomes: dict[str, Outcome]) -> None:
        super().__init__(name)
        self._language = language
        self._chat = chat
        self._outcomes = outcomes  # la imagen no viaja por el bus

    @job(name="run")
    async def run_task(self, message) -> None:
        async def on_step(label: str, state: str) -> None:
            await self.send_job_update(message.job_id, {"label": label, "state": state})

        # Pipecat no comunica las excepciones de un worker a quien espera: solo vencería
        # el tiempo. Por eso se responde siempre, también si falla o tarda demasiado.
        try:
            subagent = Subagent(self._language, self._chat, on_step)
            async with asyncio.timeout(TASK_TIMEOUT_SECS):
                self._outcomes[self.name] = await subagent.run(message.payload["request"])
            response = {"ok": True}
        except TimeoutError:
            response = {"ok": False, "error": f"Superó el límite de {TASK_TIMEOUT_SECS} segundos."}
        except NoData:
            response = {"ok": False, "error": "No encontró una consulta para esa petición. Prueba a decirla de otra forma."}
        except Exception as err:  # noqa: BLE001 - cualquier fallo deja la tarea con error
            logger.exception("Falló el subagente {}", self.name)
            response = {"ok": False, "error": f"Falló el subagente: {err or type(err).__name__}"}
        await self.send_job_response(message.job_id, response)


# ---------------------------------------------------------------- gestor

Send = Callable[[dict[str, Any]], Awaitable[None]]


class TaskManager:
    """Tareas de una sesión: las crea, las sigue y elige cuándo contarlas."""

    def __init__(self, language: str, chat: ChatCallback, charts: ChartStore, send: Send, timer=None) -> None:
        self._language = language
        self._speech = SPEECH[language]
        self._chat = chat
        self._charts = charts
        self._send = send
        self._timer = timer  # métricas de latencia
        self._tasks: list[Task] = []
        self._outcomes: dict[str, Outcome] = {}
        self._notices = NoticeQueue()
        self._running: set[asyncio.Task] = set()
        self._worker = None
        self._runner = None

    def attach(self, worker, runner) -> None:
        """Conecta el pipeline ya creado y empieza a buscar pausas."""
        self._worker = worker
        self._runner = runner
        self._spawn(self._deliver_loop())

    async def close(self) -> None:
        running = list(self._running)
        for task in running:
            task.cancel()
        await asyncio.gather(*running, return_exceptions=True)

    def _spawn(self, coroutine) -> None:
        task = asyncio.create_task(coroutine)
        self._running.add(task)
        task.add_done_callback(self._running.discard)

    # ------------------------------------------------------------ herramienta del LLM

    def tools(self) -> ToolsSchema:
        return tools_schema(self._language, self._on_start_task)

    async def _on_start_task(self, params) -> None:
        # El modelo solo escribe el título: cada palabra de más retrasa el aviso. El resto
        # de la petición son las palabras del usuario, que ya están en el contexto.
        words = last_user_words(params.context.get_messages())
        title = str(params.arguments.get("title") or words).strip().rstrip(".")[:60]
        task = self.start(title, TOOL_TEXT[self._language]["request"].format(title=title, words=words))
        speech = self._speech["started"].format(title=title) if task else self._speech["full"]
        if self._timer is not None:
            self._timer.delegated()
        # El aviso lo dice el código: el modelo no siempre avisa por su cuenta.
        await params.llm.push_frame(TTSSpeakFrame(speech))
        await params.result_callback(
            {"status": "in progress, no result yet" if task else "rejected: too many tasks", "title": title},
            properties=FunctionCallResultProperties(run_llm=False),
        )

    def start(self, title: str, request: str) -> Task | None:
        if sum(t.running for t in self._tasks) >= MAX_TASKS:
            return None
        task = Task(id=f"task-{len(self._tasks) + 1}", title=title, request=request)
        self._tasks.append(task)
        self._spawn(self._run(task))
        return task

    # ------------------------------------------------------------ ejecución

    async def _run(self, task: Task) -> None:
        await self._send(task.to_message())
        worker_done = False
        worker = TaskWorker(task.id, self._language, self._chat, self._outcomes)
        try:
            await self._runner.add_workers(worker)
            task.state = "working"
            await self._send(task.to_message())
            params = JobParams(name="run", payload={"request": task.request})
            async with self._worker.job(task.id, params=params) as running:
                async for event in running:
                    self._on_step(task, event.data)
                    await self._send(task.to_message())
            worker_done = True
            response = running.response or {}  # vacío si el worker se detuvo a medias
            if not response.get("ok"):
                raise RuntimeError(response.get("error") or "La tarea se detuvo.")
            self._complete(task, self._outcomes.pop(task.id))
        except Exception as err:  # noqa: BLE001
            logger.warning("Tarea {} con error: {}", task.id, err)
            task.state, task.error = "error", str(err)
        finally:
            if not worker_done:
                await asyncio.sleep(0.05)  # deja que el worker reciba la cancelación antes de pararlo
            await worker.stop()
        self._notices.add(task)
        await self._send(task.to_message())

    @staticmethod
    def _on_step(task: Task, step: dict[str, str]) -> None:
        now = time.monotonic()
        if step["state"] == "running":
            task.steps.append({"label": step["label"], "state": "running", "ms": None, "started": now})
            return
        for current in reversed(task.steps):
            if current["label"] == step["label"] and current["state"] == "running":
                current["state"], current["ms"] = "done", round((now - current["started"]) * 1000)
                return

    def _complete(self, task: Task, outcome: Outcome) -> None:
        task.state, task.summary = "ready", outcome.summary
        data = json.dumps(outcome.data, ensure_ascii=False)
        task.context = self._speech["context"].format(title=task.title, data=f"{' '.join(outcome.facts)} {data}")
        if outcome.chart is not None:
            chart = outcome.chart
            task.chart = {
                "url": f"/charts/{self._charts.add(chart.png)}.png",
                "title": chart.title,
                "alt": f"{chart.title}. {chart.interpretation}",
                "interpretation": chart.interpretation,
            }

    # ------------------------------------------------------------ avisos

    def _spoken_result(self, task: Task) -> str:
        if task.state == "error":
            return self._speech["error"].format(title=task.title)
        if task.chart is None:
            return self._speech["done"].format(title=task.title, summary=task.summary)
        # Con gráfico siempre se explica lo dibujado; el resumen añade lo demás.
        summary = task.chart["interpretation"]
        if task.summary and task.summary not in summary and len(self._sources(task)) > 1:
            summary = f"{task.summary} {summary}"
        return self._speech["chart"].format(title=task.title, summary=summary)

    @staticmethod
    def _sources(task: Task) -> set[str]:
        return {s["label"] for s in task.steps if s["label"].startswith("Consultando")}

    async def _deliver_loop(self) -> None:
        while True:
            await asyncio.sleep(POLL_SECS)
            task = self._notices.poll(time.monotonic())
            if task is None:
                continue
            if self._timer is not None:
                self._timer.notice()
            # La interfaz abre un mensaje nuevo: esto no continúa la respuesta anterior.
            await self._send({"type": "task-notice", "id": task.id})
            await self._worker.queue_frame(TTSSpeakFrame(self._spoken_result(task)))

    async def _on_presented(self, task: Task) -> None:
        if task.state != "error":
            task.state = "presented"
            messages = [{"role": "developer", "content": task.context}]
            await self._worker.queue_frame(LLMMessagesAppendFrame(messages=messages, run_llm=False))
        await self._send(task.to_message())

    def observer(self) -> BaseObserver:
        notices, manager = self._notices, self

        class SpeechObserver(BaseObserver):
            def __init__(self) -> None:
                super().__init__(observe_every_push=False)

            async def on_push_frame(self, data: FramePushed) -> None:
                # Estos frames se emiten en los dos sentidos: basta con uno.
                if data.direction != FrameDirection.DOWNSTREAM:
                    return
                frame, now = data.frame, time.monotonic()
                if isinstance(frame, UserStartedSpeakingFrame):
                    notices.user_started(now)
                elif isinstance(frame, UserStoppedSpeakingFrame):
                    notices.user_stopped(now)
                elif isinstance(frame, BotStartedSpeakingFrame):
                    if (task := notices.bot_started(now)) is not None:
                        manager._spawn(manager._on_presented(task))
                elif isinstance(frame, BotStoppedSpeakingFrame):
                    notices.bot_stopped(now)

        return SpeechObserver()

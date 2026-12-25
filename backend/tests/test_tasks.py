"""Tareas con workers de Pipecat reales y un LLM simulado."""

import asyncio

import pytest
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    TTSSpeakFrame,
    UserStartedSpeakingFrame,
    UserStoppedSpeakingFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineWorker
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.workers.runner import WorkerRunner

from app import subagent, tasks
from app.charts import ChartStore
from app.tasks import TaskManager
from tests.test_subagent import call, says


class Speaker(FrameProcessor):
    """Hace de TTS y transporte: apunta lo que se diría."""

    def __init__(self):
        super().__init__()
        self.spoken = []

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        if isinstance(frame, TTSSpeakFrame):
            self.spoken.append(frame.text)
            await self.push_frame(BotStartedSpeakingFrame())
            await asyncio.sleep(0.05)
            await self.push_frame(BotStoppedSpeakingFrame())
            return
        await self.push_frame(frame, direction)


class Bench:
    def __init__(self):
        self.messages, self.speaker, self.gate = [], Speaker(), asyncio.Event()
        self.charts = ChartStore()

    async def send(self, message):
        self.messages.append(message)

    async def chat(self, messages, _tools):
        await self.gate.wait()
        request = messages[1]["content"]
        if "falla" in request:
            raise ValueError("sin conexión")
        if len(messages) > 2:
            return says("")
        return call("openings" if "vacantes" in request else "absence")

    def states(self, task_id):
        found = [m["state"] for m in self.messages if m.get("id") == task_id and m["type"] == "task"]
        return [s for i, s in enumerate(found) if i == 0 or found[i - 1] != s]

    async def until(self, condition):
        async with asyncio.timeout(8):
            while not condition():
                await asyncio.sleep(0.02)


@pytest.fixture
async def bench(monkeypatch):
    monkeypatch.setattr(subagent, "TOOL_SECS", (0, 0))
    b = Bench()
    b.manager = TaskManager("es", b.chat, b.charts, b.send)
    b.worker = PipelineWorker(Pipeline([b.speaker]), observers=[b.manager.observer()], idle_timeout_secs=None)
    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(b.worker)
    running = asyncio.create_task(runner.run())
    await asyncio.sleep(0.2)
    b.manager.attach(b.worker, runner)
    yield b
    await b.manager.close()
    await runner.cancel()
    await asyncio.wait_for(running, 5)


async def test_full_cycle_with_a_chart(bench):
    bench.gate.set()
    bench.manager.start("Ausentismo", "gráfico de ausentismo")
    await bench.until(lambda: "presented" in bench.states("task-1"))
    assert bench.states("task-1") == ["queued", "working", "ready", "presented"]
    assert "con un gráfico en pantalla" in bench.speaker.spoken[0] and "5,4 %" in bench.speaker.spoken[0]
    last = bench.messages[-1]
    assert bench.charts.get(last["chart"]["url"].split("/")[-1].removesuffix(".png")).startswith(b"\x89PNG")
    assert all(s["state"] == "done" and s["ms"] is not None for s in last["steps"])


async def test_three_at_once_and_the_fourth_is_refused(bench):
    titles = ["ausentismo", "vacantes", "falla"]
    assert all(bench.manager.start(t, t) for t in titles)
    assert bench.manager.start("otra", "otra") is None
    bench.gate.set()
    await bench.until(lambda: len(bench.speaker.spoken) == 3)
    said = " ".join(bench.speaker.spoken)
    assert "Operaciones" in said and "4 vacantes" in said and "No pude terminar la tarea falla" in said
    assert bench.states("task-3")[-1] == "error"
    assert "sin conexión" in next(m for m in bench.messages if m.get("state") == "error")["error"]


async def test_result_waits_while_the_user_speaks(bench):
    await bench.worker.queue_frame(UserStartedSpeakingFrame())
    bench.gate.set()
    bench.manager.start("Vacantes", "vacantes")
    await bench.until(lambda: "ready" in bench.states("task-1"))
    await asyncio.sleep(1)
    assert bench.speaker.spoken == []
    await bench.worker.queue_frame(UserStoppedSpeakingFrame())
    await bench.worker.queue_frame(TTSSpeakFrame("respuesta"))
    await bench.until(lambda: len(bench.speaker.spoken) == 2)
    assert bench.speaker.spoken[0] == "respuesta"


async def test_timeout_is_an_error(bench, monkeypatch):
    monkeypatch.setattr(tasks, "TASK_TIMEOUT_SECS", 0.1)
    bench.manager.start("Lenta", "lenta")  # el LLM nunca contesta
    await bench.until(lambda: "error" in bench.states("task-1"))
    assert "límite" in next(m for m in bench.messages if m.get("state") == "error")["error"]


async def test_close_stops_running_tasks(bench):
    bench.manager.start("Ausentismo", "ausentismo")
    await bench.until(lambda: "working" in bench.states("task-1"))
    await bench.manager.close()
    bench.gate.set()
    await asyncio.sleep(0.3)
    assert bench.states("task-1") == ["queued", "working"] and bench.speaker.spoken == []


def test_last_user_words_joins_a_split_sentence():
    messages = [
        {"role": "user", "content": "hola"}, {"role": "assistant", "content": "hola"},
        {"role": "user", "content": "analiza el ausentismo y"}, {"role": "user", "content": "hazme un gráfico"},
        {"role": "assistant", "content": None, "tool_calls": []},
    ]
    assert tasks.last_user_words(messages) == "analiza el ausentismo y hazme un gráfico"

"""Sesión de voz activa única: crear, reemplazar y cerrar.

Este es el único módulo que conoce el transporte WebRTC. Para telefonía se
cambiaría aquí el transporte; registro, pipeline y métricas quedan igual.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

from loguru import logger
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.request_handler import (
    SmallWebRTCPatchRequest,
    SmallWebRTCRequest,
    SmallWebRTCRequestHandler,
)
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pipecat.workers.runner import WorkerRunner

from app.charts import ChartStore
from app.echo import EchoFilter
from app.ice import allow_loopback_candidates
from app.metrics import TurnTimer, make_observer
from app.pipeline import Services, build_pipeline, create_services, warm_up
from app.registry import ModelOption, Selection, cloned_voice_model_path, voice_option_id
from app.stt_mlx import MLX_EXECUTOR, release_mlx_memory
from app.subagent import ollama_chat
from app.tasks import TaskManager
from app.voices import Voice, delete_voice, wav_bytes

allow_loopback_candidates()


@dataclass
class ActiveSession:
    session_id: str
    selection: Selection
    connection: SmallWebRTCConnection
    worker: PipelineWorker
    run_task: asyncio.Task = field(repr=False)
    tasks: TaskManager | None = field(default=None, repr=False)


class SessionActiveError(RuntimeError):
    """La sesión activa impide la operación; el mensaje dice por qué."""


class SessionManager:
    """Mantiene como máximo una sesión de voz activa."""

    def __init__(self) -> None:
        self._handler = SmallWebRTCRequestHandler()
        self._active: ActiveSession | None = None
        self._lock = asyncio.Lock()
        self.charts = ChartStore()

    @property
    def active(self) -> ActiveSession | None:
        return self._active

    async def start(self, request: SmallWebRTCRequest, selection: Selection) -> dict[str, Any]:
        """Cierra la sesión anterior, prepara los modelos y responde a la oferta WebRTC."""
        async with self._lock:
            await self._close_active("reemplazada por una sesión nueva")
            self.charts.clear()  # los gráficos se pueden ver hasta que empieza otra sesión

            services = await asyncio.to_thread(create_services, selection)
            await warm_up(services, selection)

            async def on_connection(connection: SmallWebRTCConnection) -> None:
                self._active = self._launch(connection, services, selection)

            answer = await self._handler.handle_web_request(request, on_connection)
            if self._active is None:
                raise RuntimeError("No se pudo arrancar el pipeline de la sesión")
            logger.info(
                "Sesión {} lista: idioma={} modelos={}",
                self._active.session_id,
                selection.language,
                selection.ids(),
            )
            return {"session_id": answer["pc_id"], **answer}

    async def renegotiate(self, request: SmallWebRTCRequest) -> dict[str, Any]:
        """Renegociación de la conexión ya abierta (mismo `pc_id`): no cambia los modelos."""

        async def no_new_connection(_connection):
            raise RuntimeError("La renegociación no debe crear una conexión nueva")

        answer = await self._handler.handle_web_request(request, no_new_connection)
        return {"session_id": answer["pc_id"], **answer}

    async def add_ice_candidates(self, request: SmallWebRTCPatchRequest) -> None:
        # Ayuda a diagnosticar sesiones que no conectan (por ejemplo, sin red): si el
        # navegador no manda ninguna dirección, el problema está de su lado.
        logger.info(
            "Candidatas ICE del navegador: {}",
            ", ".join(" ".join(c.candidate.split()[4:6]) for c in request.candidates) or "ninguna",
        )
        await self._handler.handle_patch_request(request)

    async def close(self) -> None:
        async with self._lock:
            await self._close_active("cierre del servidor")

    async def speak_with_voice(self, voice: Voice, text: str, language: str) -> bytes:
        """WAV con el texto dicho por una voz clonada. Nunca a la vez que una sesión."""
        from app.tts_qwen3 import synthesize_once

        async with self._lock:
            if self._active is not None:
                raise SessionActiveError("Termina la conversación para generar audio")
            try:
                samples = await asyncio.get_running_loop().run_in_executor(
                    MLX_EXECUTOR,
                    synthesize_once,
                    cloned_voice_model_path(voice),
                    voice,
                    text,
                    language,
                )
            finally:
                await asyncio.to_thread(release_mlx_memory)
            return await asyncio.to_thread(wav_bytes, samples)

    async def speak_with_option(self, option: ModelOption, text: str, language: str) -> bytes:
        """Como `speak_with_voice`, con un TTS de serie (Piper, Kokoro, Supertonic)."""

        def work() -> bytes:  # carga el modelo, dice el texto y lo suelta
            return wav_bytes(*option.speak(option.create(language), text))

        async with self._lock:
            if self._active is not None:
                raise SessionActiveError("Termina la conversación para generar audio")
            return await asyncio.to_thread(work)

    async def delete_voice(self, voice_id: str) -> None:
        async with self._lock:
            if self._active and self._active.selection.tts.id == voice_option_id(voice_id):
                raise SessionActiveError("La conversación actual usa esta voz: termínala primero")
            await asyncio.to_thread(delete_voice, voice_id)

    # ------------------------------------------------------------------ interno

    def _launch(
        self, connection: SmallWebRTCConnection, services: Services, selection: Selection
    ) -> ActiveSession:
        echo_filter = EchoFilter()
        transport = SmallWebRTCTransport(
            webrtc_connection=connection,
            params=TransportParams(
                audio_in_enabled=True, audio_out_enabled=True, audio_in_filter=echo_filter
            ),
        )
        timer = TurnTimer(language=selection.language, models=selection.ids())
        worker: PipelineWorker | None = None

        async def send_record(record: dict[str, Any]) -> None:
            if worker is not None:
                await worker.rtvi.send_server_message(record)

        tasks: TaskManager | None = None
        if selection.llm.supports_tasks:
            # Un solo hueco para todos los subagentes; el otro de Ollama queda para la voz.
            chat = ollama_chat(services.llm._settings.model, asyncio.Semaphore(1))
            tasks = TaskManager(selection.language, chat, self.charts, send_record, timer)

        pipeline = build_pipeline(transport, services, selection.language, tasks, echo_filter)
        worker = PipelineWorker(
            pipeline,
            params=PipelineParams(enable_metrics=True),
            observers=[make_observer(timer, send_record), *([tasks.observer()] if tasks else [])],
            idle_timeout_secs=None,
        )

        session_id = connection.pc_id

        # También salta si WebRTC no llega a conectar: Pipecat cierra la conexión
        # tras `connection_timeout_secs` (60 s por defecto) y emite la desconexión.
        @transport.event_handler("on_client_disconnected")
        async def on_client_disconnected(_transport, _client):
            logger.info("Cliente desconectado de la sesión {}", session_id)
            if tasks is not None:
                await tasks.close()
            await worker.cancel(reason="cliente desconectado")

        async def run() -> None:
            runner = WorkerRunner(handle_sigint=False)
            await runner.add_workers(worker)
            if tasks is not None:
                tasks.attach(worker, runner)
            try:
                await runner.run()
            finally:
                if tasks is not None:
                    await tasks.close()

        run_task = asyncio.create_task(run(), name=f"session-{session_id}")

        def on_done(_task: asyncio.Task) -> None:
            if self._active is not None and self._active.session_id == session_id:
                self._active = None
                logger.info("Sesión {} liberada", session_id)
            release_mlx_memory(wait=False)  # sin bloquear el bucle de eventos

        run_task.add_done_callback(on_done)
        return ActiveSession(session_id, selection, connection, worker, run_task, tasks)

    async def _close_active(self, reason: str) -> None:
        session = self._active
        if session is None:
            return
        logger.info("Cerrando sesión {} ({})", session.session_id, reason)
        self._active = None
        if session.tasks is not None:
            await session.tasks.close()
        await session.worker.cancel(reason=reason)
        try:
            await asyncio.wait_for(session.run_task, timeout=5)
        except (TimeoutError, asyncio.CancelledError):
            session.run_task.cancel()
        await session.connection.disconnect()
        await asyncio.to_thread(release_mlx_memory)

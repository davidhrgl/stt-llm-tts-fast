"""API HTTP del banco de pruebas: catálogo de modelos y sesiones de voz.

- GET   /models   idiomas, opciones por categoría y valores por defecto.
- POST  /session  oferta WebRTC + idioma y modelos → respuesta WebRTC y session_id.
- PATCH /session  candidatas ICE de la sesión (las envía el cliente JS de Pipecat).
- GET   /charts/{id}.png  gráfico creado por un subagente en la última sesión.
- GET, POST /voices y PATCH, DELETE /voices/{id}  voces clonadas.
- GET   /voices/{id}/reference  WAV con el fragmento original.
- POST  /voices/{id}/speech  WAV con un texto dicho por esa voz.
- POST  /speech  lo mismo con un TTS de serie del catálogo.
"""

import asyncio
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Body, FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app import registry, voices


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    manager = getattr(app.state, "sessions", None)
    if manager is not None:
        await manager.close()


app = FastAPI(title="stt-llm-tts-fast", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_sessions():
    """El gestor de sesiones importa Pipecat completo; se crea al primer uso."""
    if getattr(app.state, "sessions", None) is None:
        from app.session import SessionManager

        app.state.sessions = SessionManager()
    return app.state.sessions


@app.get("/models")
async def get_models():
    """Idiomas, opciones por categoría (con disponibilidad) y valores por defecto."""
    return await registry.catalog()


def _selection_fields(body: dict[str, Any]) -> dict[str, str | None]:
    """La selección puede venir en `requestData` (cliente JS de Pipecat) o en la raíz."""
    data = body.get("requestData") or body.get("request_data") or {}
    return {key: data.get(key, body.get(key)) for key in ("language", "stt", "llm", "tts")}


@app.post("/session")
async def post_session(body: dict[str, Any] = Body(...)):
    """Inicia una sesión con el idioma y los modelos elegidos (cierra la anterior)."""
    from pipecat.transports.smallwebrtc.request_handler import SmallWebRTCRequest

    if not body.get("sdp") or not body.get("type"):
        raise HTTPException(status_code=400, detail={"message": "Faltan `sdp` y `type`"})

    request = SmallWebRTCRequest(
        sdp=body["sdp"],
        type=body["type"],
        pc_id=body.get("pc_id"),
        restart_pc=body.get("restart_pc"),
        request_data=body.get("requestData") or body.get("request_data"),
    )
    sessions = get_sessions()

    # Mismo pc_id que la sesión activa: es una renegociación, no una sesión nueva.
    active = sessions.active
    if request.pc_id and active is not None and request.pc_id == active.session_id:
        return await sessions.renegotiate(request)

    try:
        selection = await registry.resolve_selection(**_selection_fields(body))
    except registry.SelectionError as err:
        raise HTTPException(
            status_code=422, detail={"category": err.category, "message": err.message}
        ) from err

    return await sessions.start(request, selection)


@app.get("/charts/{chart_id}.png")
async def get_chart(chart_id: str):
    png = get_sessions().charts.get(chart_id)
    if png is None:
        raise HTTPException(status_code=404, detail={"message": "Ese gráfico ya no está disponible"})
    return Response(png, media_type="image/png", headers={"Cache-Control": "no-store"})


@app.patch("/session")
async def patch_session(body: dict[str, Any] = Body(...)):
    from pipecat.transports.smallwebrtc.request_handler import (
        IceCandidate,
        SmallWebRTCPatchRequest,
    )

    candidates = [
        IceCandidate(
            candidate=c.get("candidate", ""),
            sdp_mid=c.get("sdp_mid", c.get("sdpMid", "")),
            sdp_mline_index=c.get("sdp_mline_index", c.get("sdpMLineIndex", 0)),
        )
        for c in body.get("candidates", [])
    ]
    await get_sessions().add_ice_candidates(
        SmallWebRTCPatchRequest(pc_id=body["pc_id"], candidates=candidates)
    )
    return {"status": "ok"}


# ---------------------------------------------------------------- voces clonadas

MAX_SPEECH_CHARS = 1000
WAV_HEADERS = {"Cache-Control": "no-store"}


def _error(status_code: int, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"message": message})


def _check_cloning_model(model: str | None) -> None:
    if model is not None and registry.get_cloning_model(model) is None:
        raise _error(422, f"No existe el modelo de clonación '{model}'")


def _find_voice(voice_id: str) -> voices.Voice:
    try:
        return voices.get_voice(voice_id)
    except voices.VoiceNotFound as err:
        raise _error(404, "Esa voz no existe") from err


@app.get("/voices")
async def get_voices():
    return [voice.to_dict() for voice in voices.list_voices()]


@app.post("/voices", status_code=201)
async def post_voice(
    audio: list[UploadFile] = File(...),
    name: str = Form(""),
    transcript: list[str] = Form([]),
    consent: bool = Form(False),
    model: str = Form(voices.DEFAULT_CLONING_MODEL),
):
    """Crea una voz con uno o varios audios; el texto que falte se obtiene con Whisper."""
    _check_cloning_model(model)
    if len(audio) * voices.MIN_SECS > voices.MAX_TOTAL_SECS:
        raise _error(422, "Son demasiados audios")
    if transcript and len(transcript) != len(audio):
        raise _error(422, "Cada audio necesita su transcripción, aunque esté vacía")
    clips = []
    for file, text in zip(audio, transcript or [""] * len(audio), strict=True):
        data = await file.read(voices.MAX_BYTES + 1)
        if len(data) > voices.MAX_BYTES:
            raise _error(413, f"El archivo es demasiado grande: máximo {voices.MAX_BYTES >> 20} MB")
        clips.append((data, text))
    try:
        voice = await asyncio.to_thread(
            voices.create_voice, name, clips, consent=consent, model=model
        )
    except voices.VoiceError as err:
        raise _error(422, str(err)) from err
    return voice.to_dict()


@app.patch("/voices/{voice_id}")
async def patch_voice(
    voice_id: str,
    name: str | None = Body(None),
    transcript: str | None = Body(None),
    model: str | None = Body(None),
):
    """Corrige el nombre, la transcripción o el modelo; se aplica en la siguiente sesión o prueba."""
    _find_voice(voice_id)
    _check_cloning_model(model)
    try:
        return voices.update_voice(voice_id, name, transcript, model).to_dict()
    except voices.VoiceError as err:
        raise _error(422, str(err)) from err


@app.delete("/voices/{voice_id}", status_code=204)
async def delete_voice(voice_id: str):
    from app.session import SessionActiveError

    _find_voice(voice_id)
    try:
        await get_sessions().delete_voice(voice_id)
    except SessionActiveError as err:
        raise _error(409, str(err)) from err


@app.get("/voices/{voice_id}/reference")
async def get_voice_reference(voice_id: str):
    reference = _find_voice(voice_id).reference
    if not reference.exists():
        raise _error(404, "Falta el audio de esta voz: bórrala y créala de nuevo")
    return Response(reference.read_bytes(), media_type="audio/wav", headers=WAV_HEADERS)


@app.post("/voices/{voice_id}/speech")
async def post_voice_speech(
    voice_id: str, text: str = Body(...), language: str = Body(registry.DEFAULT_LANGUAGE)
):
    from app.session import SessionActiveError

    voice = _find_voice(voice_id)
    text = _check_speech(text, language)
    available, reason = await registry.cloned_voice_check(voice)()
    if not available:
        raise _error(503, reason)
    try:
        wav = await get_sessions().speak_with_voice(voice, text, language)
    except SessionActiveError as err:
        raise _error(409, str(err)) from err
    return Response(wav, media_type="audio/wav", headers=WAV_HEADERS)


@app.post("/speech")
async def post_speech(
    tts: str = Body(...), text: str = Body(...), language: str = Body(registry.DEFAULT_LANGUAGE)
):
    """Audio con un TTS de serie. Las voces clonadas usan `/voices/{id}/speech`."""
    from app.session import SessionActiveError

    option = next((o for o in registry.OPTIONS if o.category == "tts" and o.id == tts), None)
    if option is None:
        raise _error(404, f"No existe la voz '{tts}'")
    text = _check_speech(text, language)
    if language not in option.languages:
        raise _error(422, f"La voz '{option.name}' no habla el idioma '{language}'")
    available, reason = await option.check()
    if not available:
        raise _error(503, reason)
    try:
        wav = await get_sessions().speak_with_option(option, text, language)
    except SessionActiveError as err:
        raise _error(409, str(err)) from err
    except Exception as err:
        logger.exception(f"Falló la síntesis con {option.id}")
        raise _error(500, "Esta voz no pudo decir el texto: cámbialo o elige otra voz") from err
    return Response(wav, media_type="audio/wav", headers=WAV_HEADERS)


def _check_speech(text: str, language: str) -> str:
    """El texto limpio, o un 422 que dice qué corregir."""
    if language not in {lang.id for lang in registry.LANGUAGES}:
        raise _error(422, f"El idioma '{language}' no está disponible")
    text = text.strip()
    if not any(char.isalnum() for char in text):
        raise _error(422, "Escribe el texto que quieres escuchar")
    if len(text) > MAX_SPEECH_CHARS:
        raise _error(422, f"El texto es demasiado largo: máximo {MAX_SPEECH_CHARS} caracteres")
    return text

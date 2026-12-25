"""API HTTP del banco de pruebas: catálogo de modelos y sesiones de voz.

- GET   /models   idiomas, opciones por categoría y valores por defecto.
- POST  /session  oferta WebRTC + idioma y modelos → respuesta WebRTC y session_id.
- PATCH /session  candidatas ICE de la sesión (las envía el cliente JS de Pipecat).
- GET   /charts/{id}.png  gráfico creado por un subagente en la última sesión.
"""

from contextlib import asynccontextmanager
from typing import Any

from fastapi import Body, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware

from app import registry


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

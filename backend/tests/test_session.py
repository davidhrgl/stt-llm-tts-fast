"""Ciclo de vida de la sesión sin WebRTC real: conexión, worker y modelos simulados."""

import asyncio
import itertools

import pytest
from fastapi.testclient import TestClient
from pipecat.transports.smallwebrtc.request_handler import SmallWebRTCRequest

from app import main, session
from app.registry import OPTIONS, resolve_selection
from app.session import ActiveSession, SessionManager


class FakeConnection:
    def __init__(self, pc_id):
        self.pc_id = pc_id
        self.disconnected = False

    async def disconnect(self):
        self.disconnected = True


class FakeWorker:
    def __init__(self):
        self.cancelled = False
        self.task: asyncio.Task | None = None

    async def cancel(self, *, reason=None):
        self.cancelled = True
        if self.task is not None:
            self.task.cancel()


class FakeHandler:
    def __init__(self):
        self.ids = itertools.count(1)

    async def handle_web_request(self, request, callback):
        connection = FakeConnection(f"pc-{next(self.ids)}")
        await callback(connection)
        return {"sdp": "answer-sdp", "type": "answer", "pc_id": connection.pc_id}


@pytest.fixture
def all_available(monkeypatch):
    async def ok():
        return True, None

    for option in OPTIONS:
        monkeypatch.setattr(option, "check", ok)


@pytest.fixture
def manager(monkeypatch, all_available):
    async def no_warm_up(services, selection):
        return None

    monkeypatch.setattr(session, "create_services", lambda selection: object())
    monkeypatch.setattr(session, "warm_up", no_warm_up)

    def fake_launch(self, connection, services, selection):
        worker = FakeWorker()
        worker.task = asyncio.create_task(asyncio.sleep(3600))
        return ActiveSession(connection.pc_id, selection, connection, worker, worker.task)

    monkeypatch.setattr(SessionManager, "_launch", fake_launch)
    m = SessionManager()
    m._handler = FakeHandler()
    return m


def offer():
    return SmallWebRTCRequest(sdp="offer-sdp", type="offer")


async def test_start_returns_answer_and_session_id(manager):
    answer = await manager.start(offer(), await resolve_selection())
    assert answer["session_id"] == "pc-1"
    assert answer["sdp"] == "answer-sdp"
    assert manager.active.session_id == "pc-1"


async def test_second_session_closes_the_first(manager):
    await manager.start(offer(), await resolve_selection())
    first = manager.active
    await manager.start(offer(), await resolve_selection(language="en"))

    assert first.worker.cancelled
    assert first.connection.disconnected
    assert manager.active.session_id == "pc-2"
    assert manager.active.selection.language == "en"


async def test_close_releases_the_session(manager):
    await manager.start(offer(), await resolve_selection())
    first = manager.active
    await manager.close()
    assert manager.active is None
    assert first.worker.cancelled


# ---------------------------------------------------------------- API


class RecordingSessions:
    """Gestor falso para probar cómo la API arma la selección."""

    def __init__(self):
        self.active = None
        self.started = []

    async def start(self, request, selection):
        self.started.append(selection)
        return {"session_id": "pc-x", "sdp": "answer", "type": "answer", "pc_id": "pc-x"}


@pytest.fixture
def api(monkeypatch, all_available):
    sessions = RecordingSessions()
    monkeypatch.setattr(main.app.state, "sessions", sessions, raising=False)
    return TestClient(main.app), sessions


def test_post_session_without_language_uses_spanish_defaults(api):
    client, sessions = api
    response = client.post("/session", json={"sdp": "o", "type": "offer"})
    assert response.status_code == 200
    assert response.json()["session_id"] == "pc-x"
    selection = sessions.started[0]
    assert selection.language == "es"
    assert selection.ids() == {"stt": "whisper-small", "llm": "qwen3-4b", "tts": "piper-es"}


def test_post_session_partial_selection_in_request_data(api):
    client, sessions = api
    body = {"sdp": "o", "type": "offer", "requestData": {"language": "en", "llm": "qwen3-1.7b"}}
    assert client.post("/session", json=body).status_code == 200
    assert sessions.started[0].ids() == {"stt": "whisper-small", "llm": "qwen3-1.7b", "tts": "piper-en"}


def test_post_session_invalid_selection_is_422(api):
    client, sessions = api
    body = {"sdp": "o", "type": "offer", "requestData": {"language": "en", "tts": "piper-es"}}
    response = client.post("/session", json=body)
    assert response.status_code == 422
    assert response.json()["detail"]["category"] == "tts"
    assert sessions.started == []


def test_post_session_requires_offer(api):
    client, _ = api
    assert client.post("/session", json={"language": "es"}).status_code == 400



def test_get_chart(monkeypatch):
    sessions = SessionManager()
    monkeypatch.setattr(main.app.state, "sessions", sessions, raising=False)
    client = TestClient(main.app)
    response = client.get(f"/charts/{sessions.charts.add(b'png')}.png")
    assert (response.status_code, response.content) == (200, b"png")
    assert response.headers["content-type"] == "image/png"
    assert client.get("/charts/otro.png").status_code == 404


async def test_new_session_discards_old_charts(manager):
    chart_id = manager.charts.add(b"png")
    await manager.start(offer(), await resolve_selection())
    assert manager.charts.get(chart_id) is None

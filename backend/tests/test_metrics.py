from app.metrics import MEASURES, TurnTimer

MODELS = {"stt": "whisper-small", "llm": "qwen3-1.7b", "tts": "piper-es"}


def new_timer():
    return TurnTimer(language="es", models=MODELS)


def full_turn(timer, base=100.0):
    """Turno típico: la voz termina en base; la VAD lo confirma 0.2 s después."""
    timer.user_started_speaking(base - 2)
    timer.user_stopped_speaking(vad_timestamp=base + 0.2, stop_secs=0.2)
    timer.transcription(base + 0.35)
    timer.turn_ended(base + 0.40)
    timer.llm_text(base + 0.60)
    timer.llm_text(base + 0.65)  # solo cuenta el primer token
    timer.tts_audio(base + 0.70)
    return timer.bot_started_speaking(base + 0.75)


def test_complete_turn_measures():
    record = full_turn(new_timer())
    assert record == {
        "type": "turn-metrics",
        "turn": 1,
        "complete": True,
        "delegated": False,
        "language": "es",
        "models": MODELS,
        "turn_detection_ms": 400,
        "stt_ms": 350,
        "llm_ttft_ms": 200,
        "tts_ttfb_ms": 100,
        "total_ms": 750,
    }


def test_total_is_at_least_every_component():
    record = full_turn(new_timer())
    for name in MEASURES:
        assert record["total_ms"] >= record[name]


def test_llm_waits_for_late_transcription():
    timer = new_timer()
    timer.user_stopped_speaking(vad_timestamp=10.2, stop_secs=0.2)
    timer.turn_ended(10.3)
    timer.transcription(10.5)  # STT más lento que el fin de turno
    timer.llm_text(10.8)
    timer.tts_audio(10.9)
    record = timer.bot_started_speaking(11.0)
    assert record["llm_ttft_ms"] == 300  # desde la transcripción, no desde el fin de turno
    assert record["total_ms"] == 1000


def test_pause_mid_sentence_moves_t0():
    timer = new_timer()
    timer.user_stopped_speaking(vad_timestamp=5.2, stop_secs=0.2)  # pausa
    assert timer.user_started_speaking(5.5) is None  # sigue el mismo turno
    timer.user_stopped_speaking(vad_timestamp=8.2, stop_secs=0.2)  # fin real en 8.0
    timer.turn_ended(8.3)
    timer.transcription(8.3)
    timer.llm_text(8.5)
    timer.tts_audio(8.6)
    record = timer.bot_started_speaking(8.7)
    assert record["turn"] == 1
    assert record["total_ms"] == 700


def test_interruption_before_first_audio_is_incomplete():
    timer = new_timer()
    timer.user_stopped_speaking(vad_timestamp=1.2, stop_secs=0.2)
    timer.turn_ended(1.3)
    timer.transcription(1.3)
    timer.llm_text(1.5)
    record = timer.user_started_speaking(1.6)  # el usuario vuelve a hablar
    assert record["complete"] is False
    assert record["total_ms"] is None
    assert record["tts_ttfb_ms"] is None
    assert record["llm_ttft_ms"] == 200


def test_interruption_after_audio_does_not_emit_again():
    timer = new_timer()
    assert full_turn(timer)["complete"] is True
    assert timer.user_started_speaking(200.0) is None


def test_turns_are_numbered():
    timer = new_timer()
    full_turn(timer, base=100)
    record = full_turn(timer, base=200)
    assert record["turn"] == 2


def test_bot_speaking_without_user_turn_is_ignored():
    assert new_timer().bot_started_speaking(1.0) is None


def test_delegated_turn_measures_up_to_the_notice():
    timer = new_timer()
    timer.user_stopped_speaking(vad_timestamp=10.2, stop_secs=0.2)
    timer.transcription(10.4)
    timer.turn_ended(10.5)
    timer.delegated()
    timer.tts_audio(10.9)
    record = timer.bot_started_speaking(11.0)
    assert record["complete"] and record["delegated"]
    assert record["total_ms"] == 1000
    assert record["llm_ttft_ms"] is None and record["tts_ttfb_ms"] is None


def test_spontaneous_notice_is_not_a_turn():
    timer = new_timer()
    full_turn(timer)
    timer.notice()
    timer.tts_audio(200.0)
    assert timer.bot_started_speaking(200.1) is None
    assert timer.turn_number == 1
    assert full_turn(timer, base=300.0)["turn"] == 2


def test_notice_after_an_unanswered_turn_is_not_its_reply():
    timer = new_timer()
    timer.user_stopped_speaking(vad_timestamp=10.2, stop_secs=0.2)
    timer.turn_ended(10.5)
    timer.notice()
    assert timer.bot_started_speaking(40.0) is None

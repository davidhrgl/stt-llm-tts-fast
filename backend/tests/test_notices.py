from app.notices import QUIET_SECS, REPLY_TIMEOUT_SECS, START_TIMEOUT_SECS, NoticeQueue


def test_delivers_in_silence_after_a_short_pause():
    q = NoticeQueue()
    q.bot_started(9.0)
    q.bot_stopped(10.0)
    q.add("a")
    assert q.poll(10.0 + QUIET_SECS / 2) is None
    assert q.poll(10.01 + QUIET_SECS) == "a"
    assert q.bot_started(11.0) == "a"


def test_waits_for_the_user_and_for_the_reply():
    q = NoticeQueue()
    q.user_started(10.0)
    q.add("a")
    assert q.poll(20.0) is None  # el usuario habla
    q.user_stopped(20.0)
    assert q.poll(22.0) is None  # falta la respuesta del agente
    assert q.bot_started(22.0) is None  # esa respuesta no es el aviso
    assert q.poll(24.0) is None  # el agente habla
    q.bot_stopped(25.0)
    assert q.poll(25.01 + QUIET_SECS) == "a"


def test_two_results_one_at_a_time_in_order():
    q = NoticeQueue()
    q.bot_started(1.0)
    q.add("a")
    q.add("b")
    q.bot_stopped(5.0)
    assert q.poll(6.0) == "a"
    assert q.poll(6.1) is None  # «a» todavía no suena
    q.bot_started(6.2)
    assert q.poll(8.0) is None
    q.bot_stopped(9.0)
    assert q.poll(10.0) == "b"


def test_user_who_speaks_first_sends_it_back_to_the_front():
    q = NoticeQueue()
    q.add("a")
    q.add("b")
    assert q.poll(10.0) == "a"
    q.user_started(10.1)
    q.user_stopped(11.0)
    assert q.bot_started(12.0) is None
    q.bot_stopped(13.0)
    assert q.poll(14.0) == "a"


def test_does_not_wait_forever():
    q = NoticeQueue()
    q.user_started(1.0)
    q.user_stopped(2.0)
    q.add("a")
    assert q.poll(2.0 + REPLY_TIMEOUT_SECS) == "a"  # el agente no contestó
    later = 2.0 + REPLY_TIMEOUT_SECS + START_TIMEOUT_SECS
    assert q.poll(later) == "a"  # el aviso no llegó a sonar

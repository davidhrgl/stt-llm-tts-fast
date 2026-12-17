"""Ajustes de latencia del pipeline: turnos solo por voz y primer fragmento en coma."""

from pipecat.turns.user_start import (
    TranscriptionUserTurnStartStrategy,
    VADUserTurnStartStrategy,
)
from pipecat.turns.user_stop import TurnAnalyzerUserTurnStopStrategy

from app.pipeline import (
    SMART_TURN_STOP_SECS,
    FirstClauseTextAggregator,
    user_turn_strategies,
)


async def chunks(aggregator, tokens):
    out = []
    for token in tokens:
        async for aggregation in aggregator.aggregate(token):
            out.append(aggregation.text)
    final = await aggregator.flush()
    if final:
        out.append(final.text)
    return out


def tokens(text, size=4):
    return [text[i : i + size] for i in range(0, len(text), size)]


def test_turns_start_only_with_voice():
    strategies = user_turn_strategies()
    assert len(strategies.start) == 1
    assert isinstance(strategies.start[0], VADUserTurnStartStrategy)
    assert not any(isinstance(s, TranscriptionUserTurnStartStrategy) for s in strategies.start)
    (stop,) = strategies.stop
    assert isinstance(stop, TurnAnalyzerUserTurnStopStrategy)
    assert stop._turn_analyzer.params.stop_secs == SMART_TURN_STOP_SECS == 1.5


async def test_first_chunk_is_cut_at_a_comma_and_the_rest_by_sentence():
    text = (
        "Primero desconecta la licuadora de la corriente, luego quita la jarra con cuidado, "
        "y revisa las cuchillas. Si siguen trabadas, llévala a un técnico."
    )
    out = await chunks(FirstClauseTextAggregator(), tokens(text))
    assert out[0] == "Primero desconecta la licuadora de la corriente,"
    # Después del primer fragmento ya no se corta en comas.
    assert out[1] == "luego quita la jarra con cuidado, y revisa las cuchillas."
    assert out[2] == "Si siguen trabadas, llévala a un técnico."
    assert "".join(out).replace(" ", "") == text.replace(" ", "")


async def test_short_clause_is_not_cut():
    out = await chunks(FirstClauseTextAggregator(), tokens("Sí, claro. Te ayudo con eso."))
    assert out == ["Sí, claro.", "Te ayudo con eso."]


async def test_each_response_gets_its_own_first_cut():
    aggregator = FirstClauseTextAggregator()
    first = await chunks(aggregator, tokens("Hola, ¿en qué te puedo ayudar hoy, amigo? Dime."))
    second = await chunks(aggregator, tokens("La capital de Francia es París, una ciudad preciosa."))
    assert first[0] == "Hola, ¿en qué te puedo ayudar hoy,"
    assert second[0] == "La capital de Francia es París,"


async def test_new_response_after_empty_flush_can_cut_again():
    aggregator = FirstClauseTextAggregator()
    async for _ in aggregator.aggregate("Claro que sí, con mucho gusto lo hago. "):
        pass
    async for _ in aggregator.aggregate("X"):  # cierra la frase anterior
        pass
    await aggregator.reset()
    assert await aggregator.flush() is None  # búfer vacío
    out = await chunks(aggregator, tokens("Para empezar con la licuadora, revisa el cable. Listo."))
    assert out[0] == "Para empezar con la licuadora,"


async def test_numbers_with_colon_or_comma_are_not_cut():
    out = await chunks(
        FirstClauseTextAggregator(),
        tokens("La hora en Londres es aproximadamente 02:00 horas, más o menos. Dime."),
    )
    assert out[0] == "La hora en Londres es aproximadamente 02:00 horas,"
    out = await chunks(
        FirstClauseTextAggregator(), tokens("La temperatura media es de 1,5 grados, más o menos.")
    )
    assert out[0] == "La temperatura media es de 1,5 grados,"

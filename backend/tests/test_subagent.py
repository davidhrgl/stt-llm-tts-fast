import json

import pytest

from app.subagent import NoData, Subagent, figures


def call(name, **args):
    return {"role": "assistant", "content": "", "tool_calls": [
        {"id": "1", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


def says(text):
    return {"role": "assistant", "content": text}


async def run(replies, request="ausentismo", language="es"):
    steps, seen, replies = [], [], iter(replies)

    async def chat(messages, tools):
        seen.append([*messages])
        return next(replies)

    async def on_step(label, state):
        steps.append((label, state))

    async def no_sleep(_secs):
        return None

    outcome = await Subagent(language, chat, on_step, no_sleep).run(request)
    return outcome, steps, seen


async def test_query_analyse_chart():
    outcome, steps, _ = await run([
        call("absence"), call("create_chart", title="Ausentismo"),
        says("Operaciones tiene el ausentismo más alto, con 5,4 %."),
    ])
    assert outcome.summary == "Operaciones tiene el ausentismo más alto, con 5,4 %."
    assert outcome.chart.png.startswith(b"\x89PNG") and "Operaciones" in outcome.chart.interpretation
    assert [label for label, state in steps if state == "done"] == [
        "Consultando ausentismo", "Analizando los datos", "Creando el gráfico", "Redactando el resumen",
    ]
    assert [state for _, state in steps] == ["running", "done"] * 4


async def test_foreign_figure_is_replaced_by_the_facts():
    outcome, _, _ = await run([call("vacations", employee="Laura Méndez"), says("Le quedan 4 días.")])
    assert outcome.summary == "A Laura Méndez le quedan 9 días de vacaciones; ya usó 5 de 14."
    outcome, _, _ = await run([call("vacations", employee="Laura Méndez"), says("Le quedan cuatro días.")])
    assert "9 días" in outcome.summary


async def test_chart_without_data_is_refused():
    outcome, steps, seen = await run([call("create_chart"), call("headcount"), says("Hay 146 empleados.")])
    assert "error" in seen[1][-1]["content"]
    assert outcome.chart is None and ("Creando el gráfico", "running") not in steps


async def test_forgotten_chart_is_made_anyway():
    outcome, _, _ = await run([call("turnover"), says("La rotación subió a 3,6 %.")], "gráfico de rotación")
    assert outcome.chart is not None


async def test_unknown_employee_says_so_without_figures():
    outcome, _, _ = await run([call("vacations", employee="Pedro"), says("Le quedan 7 días.")])
    assert "No hay datos" in outcome.summary and not figures(outcome.summary)


async def test_no_data_at_all_is_an_error():
    with pytest.raises(NoData):
        await run([says("El ausentismo es alto.")] * 2)


def test_figures_in_both_notations():
    assert figures("5,4 % y 1.430 pesos") == {5.4, 1430.0}
    assert figures("5.4 % and 1,430 pesos, twelve") == {5.4, 1430.0, 12.0}


async def test_asking_one_department_at_a_time_ends_in_the_comparison():
    departments = ["Ventas", "Operaciones", "Tecnología"]
    outcome, steps, _ = await run([
        *(call("absence", department=d) for d in departments), call("create_chart"), says(""),
    ])
    assert "Operaciones, con 5,4 %" in outcome.chart.interpretation
    assert steps.count(("Consultando ausentismo", "running")) == 2  # la tercera ya se sabía


async def test_answering_without_a_query_is_retried_once():
    outcome, _, seen = await run([says("¿Messi?"), call("turnover"), says("La rotación es del 1,5 %.")])
    assert seen[1][-1]["role"] == "user" and len(seen) == 3
    assert outcome.facts

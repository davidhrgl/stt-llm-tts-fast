import pytest

from app import hr
from app.charts import ChartStore, render


@pytest.mark.parametrize("language", ["es", "en"])
def test_every_query_has_facts_and_is_repeatable(language):
    for tool in hr.TOOLS:
        args = {"employee": "Laura Méndez"} if tool.name == "vacations" else {}
        first, again = tool.run(language, **args), tool.run(language, **args)
        assert first == again
        assert first.facts and first.data


def test_vacations_tell_left_from_used():
    result = hr.vacations("es", "laura mendez")  # sin acentos ni mayúsculas
    assert result.data["dias_restantes"] == 9 and result.data["dias_ya_usados"] == 5
    assert "le quedan 9 días" in result.facts[0]


@pytest.mark.parametrize("call", [
    lambda: hr.vacations("es", "Pedro Pérez"),
    lambda: hr.vacations("es", ""),
    lambda: hr.absence("es", department="Marketing"),
    lambda: hr.turnover("es", period="diciembre"),
])
def test_unknown_data_lists_options_without_figures(call):
    with pytest.raises(hr.NotFound) as error:
        call()
    assert "Opciones:" in str(error.value)
    assert not any(c.isdigit() for c in str(error.value))


def test_absence_by_department_or_over_time():
    all_departments = hr.absence("es")
    assert not all_departments.dataset.over_time
    assert "Operaciones, con 5,4 %" in all_departments.facts[0]
    assert "Tecnología, con 1,9 %" in all_departments.facts[0]
    one = hr.absence("es", department="operaciones")
    assert one.dataset.over_time and one.dataset.labels == hr.MONTHS["es"]


def test_quarter_uses_last_three_months():
    assert hr.turnover("en", period="last quarter").dataset.labels == ["April", "May", "June"]


@pytest.mark.parametrize(("values", "word"), [([1, 3, 2], "subió"), ([3, 1, 2], "bajó"), ([2, 3, 2], "se mantuvo")])
def test_trend(values, word):
    facts = hr.interpret(hr.Dataset("", " %", ["a", "b", "c"], values, over_time=True), "es")
    assert word in facts[1]


@pytest.mark.parametrize("result", [hr.absence("es"), hr.turnover("en")])
def test_render_png(result):
    assert render(result.dataset, result.dataset.title, "es").startswith(b"\x89PNG")


def test_chart_store_clears():
    store = ChartStore()
    chart_id = store.add(b"png")
    assert store.get(chart_id) == b"png" and store.get("otro") is None
    store.clear()
    assert store.get(chart_id) is None


def test_names_heard_by_the_stt_are_matched():
    people = ["Laura Méndez", "Carlos Ibarra", "Ana Torres", "Sofía Navarro"]
    for heard, i in (("Laura Mendes", 0), ("laura méndez", 0), ("Carlos Ybarra", 1), ("Sofia Nabarro", 3)):
        assert hr._find(heard, people, "es", "la persona") == i
    for unknown in ("Pedro Gómez", "Laura Pérez", ""):
        with pytest.raises(hr.NotFound):
            hr._find(unknown, people, "es", "la persona")

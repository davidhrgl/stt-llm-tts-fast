"""Herramientas simuladas de Recursos Humanos. Todos los datos son ficticios.

Cada consulta devuelve un `Result`: los datos para el subagente, frases ya redactadas
con las cifras (`facts`) y, si se puede dibujar, un `Dataset`. Para conectar un sistema
real bastaría con cambiar el cuerpo de las consultas.
"""

from __future__ import annotations

import difflib
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

# ---------------------------------------------------------------- datos

MONTHS = {
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio"],
    "en": ["January", "February", "March", "April", "May", "June"],
}
DEPARTMENTS = {
    "es": ["Ventas", "Operaciones", "Tecnología", "Finanzas", "Recursos Humanos"],
    "en": ["Sales", "Operations", "Technology", "Finance", "Human Resources"],
}
HEADCOUNT = [42, 65, 18, 12, 9]
# Una fila por departamento, una columna por mes (%).
ABSENCE = [
    [2.8, 3.0, 2.9, 3.2, 3.0, 3.1],
    [4.1, 4.4, 4.6, 4.9, 5.2, 5.4],
    [2.1, 2.0, 2.2, 1.8, 2.0, 1.9],
    [2.5, 2.4, 2.6, 2.3, 2.4, 2.6],
    [2.0, 2.3, 2.1, 2.4, 2.1, 2.2],
]
TURNOVER = [1.8, 2.0, 2.1, 2.5, 2.8, 3.6]  # % mensual, toda la empresa
EXIT_REASONS = {
    "es": {"mejor oferta": 9, "horario": 5, "cambio de ciudad": 3},
    "en": {"better offer": 9, "working hours": 5, "relocation": 3},
}
# Nombre: (días al año, días ya usados)
VACATIONS = {
    "Laura Méndez": (14, 5),
    "Carlos Ibarra": (16, 12),
    "Ana Torres": (12, 0),
    "Miguel Ángel Ruiz": (20, 8),
    "Sofía Navarro": (14, 11),
    "Jorge Salas": (18, 7),
}
OPENINGS = 4
CANDIDATES = {
    "es": {"Recibidos": 38, "Entrevista": 11, "Prueba técnica": 6, "Oferta": 2},
    "en": {"Received": 38, "Interview": 11, "Technical test": 6, "Offer": 2},
}
PAYROLL = [1260, 1430, 890, 410, 270]  # miles de pesos al mes, por departamento


# ---------------------------------------------------------------- resultados


@dataclass
class Dataset:
    """Una serie lista para dibujar."""

    title: str
    unit: str  # se añade tras cada cifra: " %", " empleados"…
    labels: list[str]
    values: list[float]
    over_time: bool = False


@dataclass
class Result:
    data: dict[str, Any]
    facts: list[str]
    dataset: Dataset | None = None


class NotFound(Exception):
    """Lo pedido no está en los datos; el mensaje dice qué opciones hay."""


def number(value: float, language: str) -> str:
    text = f"{value:g}"
    return text.replace(".", ",") if language == "es" else text


def interpret(ds: Dataset, language: str) -> list[str]:
    """Máximo, mínimo y, en series de tiempo, tendencia."""

    def amount(value: float) -> str:
        return number(value, language) + ds.unit

    high, low = max(ds.values), min(ds.values)
    high_label, low_label = ds.labels[ds.values.index(high)], ds.labels[ds.values.index(low)]
    if language == "es":
        facts = [f"El valor más alto es el de {high_label}, con {amount(high)}, y el más bajo el de {low_label}, con {amount(low)}."]
    else:
        facts = [f"The highest value is for {high_label}, at {amount(high)}, and the lowest is for {low_label}, at {amount(low)}."]
    if ds.over_time:
        first, last = ds.values[0], ds.values[-1]
        start, end = ds.labels[0], ds.labels[-1]
        if language == "es":
            verb = "subió" if last > first else "bajó" if last < first else "se mantuvo"
            facts.append(f"Entre {start} y {end} {verb}: pasó de {amount(first)} a {amount(last)}.")
        else:
            verb = "rose" if last > first else "fell" if last < first else "stayed level"
            facts.append(f"Between {start} and {end} it {verb}, from {amount(first)} to {amount(last)}.")
    return facts


# ---------------------------------------------------------------- buscar en los datos


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c)).strip()


def _find(wanted: str, options: list[str], language: str, what: str) -> int:
    """Posición de `wanted` en `options`, sin distinguir acentos ni mayúsculas."""
    plain = [_plain(o) for o in options]
    key = _plain(wanted)
    if key in plain:
        return plain.index(key)
    matches = [i for i, o in enumerate(plain) if set(key.split()) <= set(o.split())]
    if not matches:
        # El nombre llega de oído: el STT puede escribir «Laura Mendes» por «Laura Méndez».
        close = difflib.get_close_matches(key, plain, n=2, cutoff=0.8)
        matches = [plain.index(c) for c in close]
    if key and len(matches) == 1:
        return matches[0]
    listing = ", ".join(options)
    if language == "es":
        raise NotFound(f"No hay datos de {what} «{wanted}». Opciones: {listing}.")
    raise NotFound(f"There is no data for {what} “{wanted}”. Options: {listing}.")


LAST_MONTH = {"ultimo mes", "este mes", "mes actual", "actual", "last month", "this month", "current"}
ALL_MONTHS = {
    "todos", "mes", "meses", "por mes", "mensual", "cada mes", "seis meses", "ultimos meses", "ano", "este ano",
    "all", "month", "months", "by month", "monthly", "each month", "six months", "last months", "year", "this year",
}


def _months(period: str, language: str) -> list[int]:
    """Meses a los que se refiere un periodo. Vacío o «último mes» es el más reciente."""
    key = _plain(period)
    if not key or key in LAST_MONTH:
        return [len(MONTHS[language]) - 1]
    if "trimestre" in key or "quarter" in key:
        return [3, 4, 5]
    if "semestre" in key or "half" in key or key in ALL_MONTHS:
        return list(range(6))
    return [_find(period, MONTHS[language], language, "periodo" if language == "es" else "period")]


def _period_name(months: list[int], language: str) -> str:
    names = MONTHS[language]
    if len(months) == 1:
        return names[months[0]]
    return f"{names[months[0]]}–{names[months[-1]]}"


def _department(name: str, language: str) -> int:
    return _find(name, DEPARTMENTS[language], language, "departamento" if language == "es" else "department")


# ---------------------------------------------------------------- consultas


def headcount(language: str, department: str = "") -> Result:
    names = DEPARTMENTS[language]
    es = language == "es"
    if department:
        i = _department(department, language)
        fact = f"{names[i]} tiene {HEADCOUNT[i]} empleados." if es else f"{names[i]} has {HEADCOUNT[i]} employees."
        return Result({names[i]: HEADCOUNT[i]}, [fact])
    total = sum(HEADCOUNT)
    ds = Dataset(
        "Empleados por departamento" if es else "Employees by department",
        " empleados" if es else " employees", names, HEADCOUNT,
    )
    fact = f"En total hay {total} empleados." if es else f"There are {total} employees in total."
    return Result({"total": total, **dict(zip(names, HEADCOUNT))}, [fact, *interpret(ds, language)], ds)


def absence(language: str, department: str = "", period: str = "") -> Result:
    names, es = DEPARTMENTS[language], language == "es"
    if department and not period:
        i = _department(department, language)
        ds = Dataset(
            f"Ausentismo mensual en {names[i]}" if es else f"Monthly absenteeism in {names[i]}",
            " %", MONTHS[language], ABSENCE[i], over_time=True,
        )
        return Result(dict(zip(ds.labels, ds.values)), interpret(ds, language), ds)
    months = _months(period, language)
    when = _period_name(months, language)
    values = [round(sum(row[m] for m in months) / len(months), 1) for row in ABSENCE]
    if department:
        i = _department(department, language)
        value = number(values[i], language)
        fact = (
            f"El ausentismo de {names[i]} en {when} fue de {value} %." if es
            else f"Absenteeism in {names[i]} for {when} was {value} %."
        )
        return Result({names[i]: values[i]}, [fact])
    ds = Dataset(
        f"Ausentismo por departamento, {when}" if es else f"Absenteeism by department, {when}",
        " %", names, values,
    )
    return Result(dict(zip(names, values)), interpret(ds, language), ds)


def turnover(language: str, period: str = "") -> Result:
    es = language == "es"
    reasons = EXIT_REASONS[language]
    top = max(reasons, key=reasons.get)
    fact = (
        f"El motivo de salida más común es {top}, con {reasons[top]} casos." if es
        else f"The most common reason for leaving is {top}, with {reasons[top]} cases."
    )
    key = "motivos_de_salida" if es else "reasons_for_leaving"
    months = _months(period, language) if period else list(range(6))
    labels = [MONTHS[language][m] for m in months]
    values = [TURNOVER[m] for m in months]
    data = {**dict(zip(labels, values)), key: reasons}
    if len(months) == 1:
        value = number(values[0], language)
        month = f"La rotación de {labels[0]} fue de {value} %." if es else f"Turnover in {labels[0]} was {value} %."
        return Result(data, [month, fact])
    ds = Dataset("Rotación mensual" if es else "Monthly turnover", " %", labels, values, over_time=True)
    return Result(data, [*interpret(ds, language), fact], ds)


def vacations(language: str, employee: str = "") -> Result:
    es = language == "es"
    names = list(VACATIONS)
    name = names[_find(employee, names, language, "la persona" if es else "the person")]
    total, used = VACATIONS[name]
    left = total - used
    if es:
        data = {"empleado": name, "dias_restantes": left, "dias_ya_usados": used, "dias_al_año": total}
        fact = f"A {name} le quedan {left} días de vacaciones; ya usó {used} de {total}."
    else:
        data = {"employee": name, "days_left": left, "days_already_used": used, "days_per_year": total}
        fact = f"{name} has {left} vacation days left, having used {used} of {total}."
    return Result(data, [fact])


def openings(language: str) -> Result:
    es = language == "es"
    stages = CANDIDATES[language]
    ds = Dataset(
        "Candidatos por etapa" if es else "Candidates by stage",
        " candidatos" if es else " candidates", list(stages), list(stages.values()),
    )
    interview, offer = list(stages.values())[1], list(stages.values())[3]
    fact = (
        f"Hay {OPENINGS} vacantes abiertas, con {interview} candidatos en entrevista y {offer} con oferta." if es
        else f"There are {OPENINGS} open positions, with {interview} candidates in interviews and {offer} with an offer."
    )
    key = "vacantes_abiertas" if es else "open_positions"
    return Result({key: OPENINGS, **stages}, [fact], ds)


def payroll(language: str, department: str = "") -> Result:
    es, names = language == "es", DEPARTMENTS[language]
    unit = " mil pesos" if es else " thousand pesos"
    if department:
        i = _department(department, language)
        fact = (
            f"La nómina mensual de {names[i]} es de {PAYROLL[i]}{unit}." if es
            else f"The monthly payroll for {names[i]} is {PAYROLL[i]}{unit}."
        )
        return Result({names[i] + unit: PAYROLL[i]}, [fact])
    ds = Dataset(
        "Nómina mensual por departamento" if es else "Monthly payroll by department", unit, names, PAYROLL
    )
    total = sum(PAYROLL)
    fact = f"La nómina mensual total es de {total}{unit}." if es else f"Total monthly payroll is {total}{unit}."
    key = ("miles_de_pesos_al_mes" if es else "thousand_pesos_per_month")
    return Result({key: dict(zip(names, PAYROLL)), "total": total}, [fact, *interpret(ds, language)], ds)


# ---------------------------------------------------------------- catálogo de herramientas


@dataclass(frozen=True)
class Tool:
    name: str
    label: str  # paso que ve el usuario (la interfaz está en español)
    run: Callable[..., Result]
    description: dict[str, str]
    params: tuple[str, ...] = field(default=())


TOOLS = [
    Tool("headcount", "Consultando plantilla", headcount,
         {"es": "Número de empleados, total y por departamento.",
          "en": "Number of employees, total and by department."}, ("department",)),
    Tool("absence", "Consultando ausentismo", absence,
         {"es": "Ausentismo en porcentaje. Sin departamento, compara todos en un mes; con departamento y sin periodo, da su evolución mensual.",
          "en": "Absenteeism percentage. Without a department, compares all of them for one month; with a department and no period, gives its monthly evolution."},
         ("department", "period")),
    Tool("turnover", "Consultando rotación", turnover,
         {"es": "Rotación de personal de toda la empresa por mes y motivos de salida.",
          "en": "Company-wide staff turnover by month, and reasons for leaving."}, ("period",)),
    Tool("vacations", "Consultando vacaciones", vacations,
         {"es": "Días de vacaciones que le quedan a un empleado y los que ya usó.",
          "en": "Vacation days an employee has left and days already used."}, ("employee",)),
    Tool("openings", "Consultando vacantes", openings,
         {"es": "Vacantes abiertas y candidatos por etapa del proceso.",
          "en": "Open positions and candidates at each stage."}),
    Tool("payroll", "Consultando nómina", payroll,
         {"es": "Costo mensual de nómina por departamento (agregado, sin sueldos individuales).",
          "en": "Monthly payroll cost by department (aggregated, no individual salaries)."}, ("department",)),
]

PARAMS = {
    "department": {"es": "Un solo departamento. Omítelo para todos.", "en": "A single department. Omit it for all."},
    "period": {"es": "Mes, «trimestre» o «semestre». Omítelo si no lo piden.",
               "en": "A month, “quarter” or “half”. Omit it unless asked."},
    "employee": {"es": "Nombre del empleado.", "en": "Employee name."},
}

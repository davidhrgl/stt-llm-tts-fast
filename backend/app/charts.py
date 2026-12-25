"""Gráficos estadísticos como PNG, dibujados con seaborn a partir de un `Dataset`."""

from __future__ import annotations

import io
import secrets
import threading

from app.hr import Dataset, number

# Paleta ollinmind en claro: el fondo Hielo se lee igual en los dos modos de la interfaz.
SURFACE, INK, MUTED, MARK, GRID = "#EEF2FF", "#071A52", "#4A5785", "#1E3A8A", "#C9D3F0"
NOTE = {"es": "Datos de prueba", "en": "Sample data"}

_lock = threading.Lock()  # el estilo de seaborn es global


def render(ds: Dataset, title: str, language: str) -> bytes:
    """Barras para comparar categorías; líneas para una evolución en el tiempo."""
    import seaborn as sns
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    style = {
        "axes.facecolor": SURFACE, "figure.facecolor": SURFACE, "grid.color": GRID,
        "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK,
    }
    with _lock, sns.axes_style("whitegrid", rc=style):
        figure = Figure(figsize=(8, 4.8), dpi=160, layout="constrained")
        FigureCanvasAgg(figure)
        ax = figure.add_subplot()
        if ds.over_time:
            sns.lineplot(x=ds.labels, y=ds.values, ax=ax, color=MARK, linewidth=2.5, marker="o", markersize=9)
            for i, value in enumerate(ds.values):
                ax.annotate(number(value, language), (i, value), xytext=(0, 11),
                            textcoords="offset points", ha="center", fontsize=12, color=INK)
            ax.set_ylim(0, max(ds.values) * 1.2)
            ax.tick_params(axis="x", labelsize=12, labelcolor=INK)
            ax.set_yticks([])
        else:
            sns.barplot(x=ds.values, y=ds.labels, ax=ax, color=MARK, saturation=1, width=0.6, orient="h")
            for i, value in enumerate(ds.values):
                ax.annotate(number(value, language), (value, i), xytext=(8, 0),
                            textcoords="offset points", va="center", fontsize=13, color=INK)
            ax.set_xlim(0, max(ds.values) * 1.12)
            ax.tick_params(axis="y", labelsize=13)
            ax.set_xticks([])
        ax.grid(False)
        sns.despine(ax=ax, left=not ds.over_time, bottom=not ds.over_time)
        ax.spines[["left", "bottom"]].set_color(GRID)
        if ds.over_time:
            ax.spines["left"].set_visible(False)
        ax.set(xlabel="", ylabel="")
        figure.get_layout_engine().set(rect=(0.02, 0.03, 0.95, 0.8))
        unit = ds.unit.strip()
        subtitle = f"{unit[:1].upper()}{unit[1:]} · {NOTE[language]}"
        figure.text(0.03, 0.96, title, ha="left", va="top", fontsize=17, fontweight="bold")
        figure.text(0.03, 0.88, subtitle, ha="left", va="top", fontsize=11, color=MUTED)
        out = io.BytesIO()
        figure.savefig(out, format="png")
    return out.getvalue()


def preload() -> None:
    """La primera importación de matplotlib tarda; se paga antes de la primera tarea."""
    render(Dataset("", "", ["a", "b"], [1, 2]), "", "es")


class ChartStore:
    """Imágenes en memoria de la sesión más reciente."""

    def __init__(self) -> None:
        self._images: dict[str, bytes] = {}

    def add(self, png: bytes) -> str:
        chart_id = secrets.token_urlsafe(12)
        self._images[chart_id] = png
        return chart_id

    def get(self, chart_id: str) -> bytes | None:
        return self._images.get(chart_id)

    def clear(self) -> None:
        self._images.clear()

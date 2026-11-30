"""Figures of the comparison (CONTRATO_FASE2.md, section 9).

Reads results/metrics.csv, written by experiments/metrics.py, and, if they
exist, results/cost.csv and results/scaling.csv, written by experiments/cost.py.
It does not compute any metric: every number comes from those files. Each run
deletes the old figures and draws them again, in two versions:

- docs/informe/figures/png/: for the screen (GitHub and the notebook), large and with the
  title and subtitle drawn in.
- docs/informe/figures/pdf/: for the IEEE paper, at the exact width of one column (3.5 in)
  or of the page (7.16 in), with 8 point text in a Times-like font and no title,
  because in the paper the title goes in the LaTeX caption.

    uv run python -m experiments.metrics          # first the numbers
    uv run python -m experiments.visualization    # then the figures

The figures are for a reader who did not take part in the project: every value
is written on its bar, the tools keep the same color and name in every figure,
and the metrics say in words what they measure.
"""

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
TEST_SET = ROOT / "data" / "test_set.jsonl"
METRICS = ROOT / "results" / "metrics.csv"
COST = ROOT / "results" / "cost.csv"            # written by experiments/cost.py
SCALING = ROOT / "results" / "scaling.csv"      # written by experiments/cost.py
FIGURES = ROOT / "docs" / "informe" / "figures"   # next to the LaTeX report

TOOLS = ["parser", "spacy", "hf", "llm_zero", "llm_few"]
LLM_TOOLS = {"llm_zero", "llm_few"}
NAMES = {                                       # what the reader sees instead of the file name
    "parser": "Parser\n(CFG)",
    "spacy": "spaCy",
    "hf": "HuggingFace\n(BETO)",
    "llm_zero": "LLM\nsin ejemplos",
    "llm_few": "LLM\ncon ejemplos",
}
# palette of validate_palette.js, one fixed color per tool. The LLM without examples
# is blue so it contrasts with the pink of the LLM with examples, and the parser is
# green so no two tools share a color.
COLORS = {
    "parser": "#008a17", "spacy": "#f47230", "hf": "#00b894",
    "llm_zero": "#257de0", "llm_few": "#ee7fac",
}
ATTACHMENTS = {                                 # task C: label and color of each answer
    "noun": ("Al sustantivo", "#6a4ce2"),
    "verb": ("Al verbo", "#008a17"),
    "no_answer": ("Sin respuesta", "#ec4647"),
}
BLUES = ["#eef5fe", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac",
         "#0e3d7e"]                             # one hue, light to dark: more cases is darker
TEXT, MUTED, GRID = "#191919", "#666666", "#e5e5e5"

REFERENCES = {
    "in_grammar": ("Tarea A contra la gramática",
                   "¿Acepta lo que acepta es.gram y rechaza lo demás?"),
    "spanish_ok": ("Tarea A contra el español correcto",
                   "¿Acepta el español correcto y rechaza el incorrecto?"),
}
RATES = {                                       # metric: (title, what it means in words)
    "precision": ("Precisión", "De lo que aceptó,\n¿cuánto debía aceptar?"),
    "recall": ("Recall", "De lo que debía aceptar,\n¿cuánto aceptó?"),
    "correct_rejection": ("Rechazo correcto", "De lo que debía rechazar,\n¿cuánto rechazó?"),
    "accuracy": ("Exactitud", "Palabras bien etiquetadas,\nsobre las 252 del set"),
    "accuracy_covered": ("Exactitud en lo etiquetado",
                         "Solo en las oraciones\nque la herramienta etiquetó"),
}


# ---------- Reading ----------

def load_metrics(path: Path = METRICS) -> pd.DataFrame:
    """metrics.csv with empty references kept as "" and empty values as NaN."""
    metrics = pd.read_csv(path, dtype=str, keep_default_na=False)
    return metrics.assign(value=pd.to_numeric(metrics["value"], errors="coerce"))


def expected_attachments(path: Path = TEST_SET) -> dict[str, int]:
    """How many ambiguous sentences of the set attach to the noun and to the verb."""
    with open(path, encoding="utf-8") as file:
        items = [json.loads(line) for line in file if line.strip()]
    counts = {"noun": 0, "verb": 0}
    for item in items:
        if item["ambiguous"]:
            counts[item["attachment"]] += 1
    return counts


def load_optional(path: Path) -> pd.DataFrame | None:
    """A CSV written by experiments/cost.py, or None if it was not run on this machine."""
    return pd.read_csv(path) if path.exists() else None


def value_of(metrics: pd.DataFrame, task: str, reference: str, tool: str, level: str,
             metric: str) -> float | None:
    """One number of the long table, or None if the row is missing or the cell is empty."""
    found = metrics[(metrics["task"] == task) & (metrics["reference"] == reference)
                    & (metrics["tool"] == tool) & (metrics["level"] == level)
                    & (metrics["metric"] == metric)]["value"]
    if found.empty or pd.isna(found.iloc[0]):
        return None
    return float(found.iloc[0])


def tools_in(metrics: pd.DataFrame, task: str) -> list[str]:
    """The tools that take part in a task, in the fixed order of the tables."""
    present = set(metrics.loc[metrics["task"] == task, "tool"])
    return [tool for tool in TOOLS if tool in present]


# ---------- Drawing helpers ----------

COLUMN, PAGE = 3.5, 7.16        # IEEE (IEEEtran): one column and both columns, in inches
PAPER_RC = {                    # the paper version: Times-like font, 8 points, thinner lines
    "font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 8,
    "axes.linewidth": 0.6,
}


def font(size: float, paper: bool) -> float:
    """A font size of the screen version, or the one it gets in the paper.

    IEEE asks for 8 to 10 points in the printed figure. The values written on
    the bars go down to 7 so they fit over a narrow bar.
    """
    if not paper:
        return size
    return 9 if size >= 12 else 8 if size >= 9 else 7


def header(fig, title: str, subtitle: str, paper: bool = False, legend=None) -> float:
    """Title, subtitle and legend at the top, placed in inches so they never overlap.

    On the screen the title and the subtitle are drawn; in the paper they are left
    out, because the LaTeX caption says it. legend is (handles, labels) or None.
    Returns the fraction of the height left for the panels, for tight_layout.
    """
    height, width = fig.get_figheight(), fig.get_figwidth()
    if paper:
        used = 0.04
    else:
        fig.suptitle(title, x=0.01, y=1 - 0.12 / height, ha="left", va="top", color=TEXT,
                     fontsize=14)
        fig.text(0.01, 1 - 0.48 / height, subtitle, ha="left", va="top", color=MUTED,
                 fontsize=10)
        used = 0.8
    if legend is not None:
        handles, labels = legend
        # in the paper, one row if every entry fits in the width; if not, as many per
        # row as fit. An entry is about 0.35 in of square and gap plus 0.065 per letter.
        entries = [0.35 + 0.065 * len(label) for label in labels]
        if paper and sum(entries) > width:
            columns = max(1, int(width // max(entries)))
        else:
            columns = len(labels)
        fig.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.005, 1 - used / height),
                   ncol=columns, frameon=False, labelcolor=TEXT, handlelength=1.2,
                   fontsize=font(10, paper))
        rows = -(-len(labels) // columns)            # ceiling division
        used += (0.17 if paper else 0.3) * rows + 0.04
    return 1 - used / height


def tool_handles(tools: list[str]):
    """The legend of the tools: a square of its color and its name, in the order of the bars."""
    from matplotlib.patches import Patch

    return [Patch(facecolor=COLORS[tool]) for tool in tools], [tool_label(tool) for tool in tools]


def style(ax) -> None:
    """Recessive axes: no box, a hairline grid behind the bars, gray ticks."""
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def grouped_bars(ax, groups: list[str], tools: list[str], values: dict,
                 fontsize: int = 8, paper: bool = False) -> None:
    """Bars grouped along the x axis, one bar per tool in its color.

    values[(group, tool)] is a rate or None. Every bar writes its value on top,
    because a printed figure has no tooltip; a rate that does not exist (0 out
    of 0) draws no bar and writes "—". In the paper, with 3 tools or more, the
    bars are too narrow for the value, so it is written vertically; the "—" stays
    horizontal, because turned it looks like a line.
    """
    import numpy as np

    vertical = paper and len(tools) >= 3
    width = 0.8 / len(tools)           # the space of each tool in a group
    for index, tool in enumerate(tools):
        xs = np.arange(len(groups)) + (index - (len(tools) - 1) / 2) * width
        heights = [values[(group, tool)] for group in groups]
        # each bar fills 85% of its space, so a small gap separates neighbor bars
        ax.bar(xs, [height or 0 for height in heights], width=width * 0.85, color=COLORS[tool],
               edgecolor="white", linewidth=0.6 if paper else 1.5)
        for x, height in zip(xs, heights):
            text = "—" if height is None else f"{height:.2f}"
            ax.text(x, (height or 0) + 0.015, text, ha="center", va="bottom",
                    fontsize=font(fontsize, paper), color=TEXT,
                    rotation=90 if vertical and height is not None else 0)
    ax.set_xticks(range(len(groups)), groups, color=TEXT, fontsize=font(10, paper))
    ax.set_ylim(0, 1.3 if vertical else 1.12)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
    style(ax)


def tool_label(tool: str) -> str:
    return NAMES[tool].replace("\n", " ")


def metric_label(metric: str, paper: bool = False) -> str:
    """The name of the metric and, under it, what it means in words (only the name in
    the paper, where the caption explains it)."""
    name, meaning = RATES[metric]
    return name if paper else f"{name}\n{meaning}"


# ---------- Figures ----------
# Each figure takes paper=False (screen: large, with title) or paper=True (IEEE: the
# width of one column or of the page, 8 point text, no title).

A_RATES = ["precision", "recall", "correct_rejection"]


def figure_task_a(metrics: pd.DataFrame, reference: str, paper: bool = False):
    """Precision, recall and correct rejection against one reference: the metrics on
    the x axis and one bar per tool. In the paper, one column."""
    import matplotlib.pyplot as plt

    tools = tools_in(metrics, "A")
    values = {(metric_label(rate, paper), tool):
              value_of(metrics, "A", reference, tool, "total", rate)
              for rate in A_RATES for tool in tools}
    fig, ax = plt.subplots(figsize=(COLUMN, 2.6) if paper else (11, 5.6))
    grouped_bars(ax, [metric_label(rate, paper) for rate in A_RATES], tools, values,
                 fontsize=9, paper=paper)
    title, question = REFERENCES[reference]
    top = header(fig, f"{title} (60 oraciones)", f"{question} 1.00 es todo bien.", paper,
                 legend=tool_handles(tools))
    fig.tight_layout(rect=(0, 0, 1, top))
    return fig


def figure_task_a_by_level(metrics: pd.DataFrame, paper: bool = False):
    """The three rates against spanish_ok, one plot per level, in one row. In the paper,
    the width of the page."""
    import matplotlib.pyplot as plt

    tools = tools_in(metrics, "A")
    names = {"precision": "Precisión", "recall": "Recall", "correct_rejection": "Rechazo"}
    levels = {"1": "Nivel 1: oraciones simples",
              "2": "Nivel 2: modificadores y errores",
              "3": "Nivel 3: excede la gramática"}
    fig, axes = plt.subplots(1, 3, figsize=(PAGE, 2.4) if paper else (16, 5.2), sharey=True)
    for ax, (level, level_name) in zip(axes, levels.items()):
        values = {(names[rate], tool): value_of(metrics, "A", "spanish_ok", tool, level, rate)
                  for rate in A_RATES for tool in tools}
        grouped_bars(ax, [names[rate] for rate in A_RATES], tools, values, fontsize=7,
                     paper=paper)
        ax.set_title(level_name, color=TEXT, fontsize=font(12, paper), loc="left")
    top = header(fig, "Tarea A por nivel, contra el español correcto",
                 "Dónde falla cada herramienta. — = no hay oraciones para calcularla "
                 "(en el nivel 1 no hay oraciones incorrectas que rechazar).", paper,
                 legend=tool_handles(tools))
    fig.tight_layout(rect=(0, 0, 1, top))
    return fig


def figure_task_a_confusion(metrics: pd.DataFrame, reference: str, paper: bool = False):
    """The 2x2 confusion matrix of each tool, as a heatmap with the counts written in.
    In the paper, the width of the page."""
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap

    tools = tools_in(metrics, "A")
    cmap = LinearSegmentedColormap.from_list("blues", BLUES)
    size = (PAGE, 1.9) if paper else (3.1 * len(tools), 3.9)
    fig, axes = plt.subplots(1, len(tools), figsize=size, squeeze=False)
    cells = [["VP", "FN"], ["FP", "VN"]]
    for ax, tool in zip(axes[0], tools):
        grid = [[int(value_of(metrics, "A", reference, tool, "total", name) or 0)
                 for name in row] for row in cells]
        top = max(max(row) for row in grid) or 1
        ax.imshow(grid, cmap=cmap, vmin=0, vmax=top)
        for i in range(2):
            for j in range(2):
                ink = "white" if grid[i][j] > top * 0.55 else TEXT
                ax.text(j, i, f"{grid[i][j]}\n{cells[i][j]}", ha="center", va="center",
                        color=ink, fontsize=font(11, paper))
        ax.set_xticks([0, 1], ["aceptó", "rechazó"], color=TEXT)
        ax.set_yticks([0, 1], ["debía\naceptar", "debía\nrechazar"], color=TEXT)
        ax.tick_params(length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.set_title(tool_label(tool), color=TEXT, fontsize=font(11, paper))
    title, _ = REFERENCES[reference]
    top = header(fig, f"Matrices de confusión: {title[0].lower()}{title[1:]}",
                 "Fila: lo que debía hacer. Columna: lo que hizo. VP y VN son aciertos; "
                 "FP y FN, errores. Más oscuro es más oraciones.", paper)
    fig.tight_layout(rect=(0, 0, 1, top))
    return fig


B_TITLES = {
    "accuracy": ("Exactitud", "Palabras bien etiquetadas, sobre las 252 del set"),
    "accuracy_covered": ("Exactitud en lo etiquetado",
                         "Solo en las oraciones que la herramienta etiquetó"),
}


def figure_task_b(metrics: pd.DataFrame, paper: bool = False):
    """Word accuracy over every sentence and over the labeled ones, one bar per tool with
    its name under it. On the screen the two plots go in one row; in the paper, one over
    the other in one column."""
    import matplotlib.pyplot as plt

    tools = tools_in(metrics, "B")
    if paper:
        fig, axes = plt.subplots(2, 1, figsize=(COLUMN, 3.6), sharex=True)
    else:
        fig, axes = plt.subplots(1, 2, figsize=(13, 5.0), sharey=True)
    for ax, metric in zip(axes, ["accuracy", "accuracy_covered"]):
        for x, tool in enumerate(tools):
            height = value_of(metrics, "B", "", tool, "total", metric)
            ax.bar(x, height or 0, width=0.62, color=COLORS[tool])
            ax.text(x, (height or 0) + 0.015, "—" if height is None else f"{height:.3f}",
                    ha="center", va="bottom", fontsize=font(9, paper), color=TEXT)
        ax.set_xticks(range(len(tools)), [NAMES[tool] for tool in tools], color=TEXT,
                      fontsize=font(8, paper))
        ax.set_ylim(0, 1.15)
        ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
        style(ax)
        name, meaning = B_TITLES[metric]
        ax.set_title(name, color=TEXT, fontsize=font(12, paper), loc="left",
                     pad=4 if paper else 22)
        if not paper:
            ax.text(0, 1.02, meaning, transform=ax.transAxes, color=MUTED, fontsize=9,
                    va="bottom")
    top = header(fig, "Tarea B: categoría gramatical de cada palabra (252 palabras)",
                 "A la izquierda, una oración sin etiquetas cuenta todas sus palabras como "
                 "error; a la derecha solo cuentan las oraciones etiquetadas.", paper)
    fig.tight_layout(rect=(0, 0, 1, top))
    return fig


def figure_task_c(metrics: pd.DataFrame, expected: dict[str, int], paper: bool = False):
    """Where each tool attaches the prepositional phrase in the ambiguous sentences,
    as stacked horizontal bars, with the expected split on top and the match rate.
    In the paper, one column."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    tools = tools_in(metrics, "C")
    rows = ["expected"] + tools
    size = (COLUMN, 0.3 * len(rows) + 0.75) if paper else (10, 0.7 * len(rows) + 1.8)
    fig, ax = plt.subplots(figsize=size)
    for row, tool in enumerate(rows):
        left = 0
        for part, (_, color) in ATTACHMENTS.items():
            if tool == "expected":
                count = expected.get(part, 0)
            else:
                count = int(value_of(metrics, "C", "", tool, "total", part) or 0)
            if count:
                ax.barh(row, count, left=left, height=0.55, color=color, edgecolor="white",
                        linewidth=1 if paper else 2)
                ax.text(left + count / 2, row, str(count), ha="center", va="center",
                        color="white", fontsize=font(11, paper))
            left += count
        if tool != "expected":
            rate = value_of(metrics, "C", "", tool, "total", "match_rate")
            ax.text(left + 0.15, row, f"coincide en {rate:.2f}", va="center", color=TEXT,
                    fontsize=font(10, paper))
    labels = ["Lectura natural\n(set de prueba)"] + [tool_label(tool) for tool in tools]
    ax.set_yticks(range(len(rows)), labels, color=TEXT)
    ax.invert_yaxis()
    total = sum(expected.values())
    ax.set_xlim(0, total + (3.2 if paper else 1.6))
    ax.set_xticks(range(total + 1))
    ax.set_xlabel("oraciones ambiguas", color=MUTED)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0)
    handles = [Patch(facecolor=color) for _, color in ATTACHMENTS.values()]
    top = header(fig, "Tarea C: ¿a qué palabra se pega la frase preposicional?",
                 "Ejemplo: en «leyó la carta en la escuela», «en la escuela» puede ir con "
                 "«carta» (sustantivo) o con «leyó» (verbo).", paper,
                 legend=(handles, [label for label, _ in ATTACHMENTS.values()]))
    fig.tight_layout(rect=(0, 0, 1, top))
    return fig


def milliseconds(value: float) -> str:
    """A time in milliseconds, with as many decimals as it needs to be read."""
    if value < 1:
        return f"{value:.3f} ms"
    if value < 100:
        return f"{value:.1f} ms"
    return f"{value:,.0f} ms"


def times_slower(value: float, base: float) -> str:
    """How many times slower than the base, rounded to two significant digits."""
    times = float(f"{value / base:.2g}")
    return f"{times:,.0f} veces el parser"


def figure_cost_time(cost: pd.DataFrame, paper: bool = False):
    """Time per sentence of each tool, as horizontal bars on a logarithmic scale.

    The times go from thousandths of a millisecond to seconds, so on a linear axis
    the three local tools would not be seen next to the LLM. In the paper, the
    width of the page, because the labels are long.
    """
    import matplotlib.pyplot as plt

    def cost_value(tool: str, metric: str) -> float | None:
        found = cost[(cost["tool"] == tool) & (cost["metric"] == metric)]["value"]
        return None if found.empty or pd.isna(found.iloc[0]) else float(found.iloc[0])

    times = {}
    for tool in TOOLS:
        if tool in LLM_TOOLS:
            seconds = cost_value(tool, "seconds_per_call")
            times[tool] = None if seconds is None else seconds * 1000
        else:
            times[tool] = cost_value(tool, "time_per_sentence")
    tools = [tool for tool in TOOLS if times[tool] is not None]
    size = (PAGE, 0.3 * len(tools) + 0.6) if paper else (11, 0.7 * len(tools) + 1.9)
    fig, ax = plt.subplots(figsize=size)
    base = times.get("parser")
    for row, tool in enumerate(tools):
        ax.barh(row, times[tool], height=0.55, color=COLORS[tool])
        label = milliseconds(times[tool])
        if tool in LLM_TOOLS:
            label += " (estimado)"
        if base and tool != "parser":
            label += f"   {times_slower(times[tool], base)}"
        ax.text(times[tool] * 1.3, row, label, va="center", color=TEXT, fontsize=font(10, paper))
    ax.set_xscale("log")
    # plain numbers (0.01, 1, 1,000) instead of powers of ten, easier to read
    ax.xaxis.set_major_formatter(lambda value, _: f"{value:,.10g}")
    ax.xaxis.set_minor_locator(plt.NullLocator())
    ax.set_xlim(min(times[tool] for tool in tools) / 3, max(times[tool] for tool in tools) * 300)
    ax.set_yticks(range(len(tools)), [tool_label(tool) for tool in tools], color=TEXT)
    ax.invert_yaxis()
    ax.set_xlabel("milisegundos por oración (escala logarítmica)", color=MUTED)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    top = header(fig, "Costo: tiempo por oración",
                 "Mediana de 5 mediciones en la misma máquina (results/machine.txt). "
                 "El LLM se estima desde las horas de sus logs.", paper)
    fig.tight_layout(rect=(0, 0, 1, top))
    return fig


# time complexity of each local tool, without hardware constants: n = words or tokens,
# d = 768 (size of BETO's vectors), L = 12 (its layers)
COMPLEXITY = {
    "parser": "O(n)",
    "spacy": "O(n)",
    "hf": "O(L·(n²·d + n·d²))",
}


def figure_scaling(scaling: pd.DataFrame, paper: bool = False):
    """How the time grows with the length of the sentence: one plot per tool, in a row,
    each with its own time axis, so the shape of each line can be seen. In the paper,
    the width of the page."""
    import matplotlib.pyplot as plt

    tools = [tool for tool in TOOLS if tool in set(scaling["tool"])]
    size = (PAGE, 2.3) if paper else (5 * len(tools), 4.4)
    fig, axes = plt.subplots(1, len(tools), figsize=size, squeeze=False)
    for ax, tool in zip(axes[0], tools):
        points = scaling[scaling["tool"] == tool].sort_values("words")
        ax.plot(points["words"], points["seconds"] * 1000, color=COLORS[tool],
                linewidth=1.2 if paper else 2, marker="o", markersize=3 if paper else 6)
        last = points.iloc[-1]
        ax.annotate(milliseconds(last["seconds"] * 1000), (last["words"], last["seconds"] * 1000),
                    textcoords="offset points", xytext=(-6, 6 if paper else 8), ha="right",
                    color=TEXT, fontsize=font(9, paper))
        ax.set_ylim(0, points["seconds"].max() * 1000 * 1.25)
        ax.set_title(tool_label(tool), color=TEXT, fontsize=font(12, paper), loc="left",
                     pad=14 if paper else 24)
        if tool in COMPLEXITY:
            ax.text(0, 1.04, f"complejidad: {COMPLEXITY[tool]}", transform=ax.transAxes,
                    color=MUTED, fontsize=font(10.5, paper))
        ax.set_xlabel("palabras en la oración", color=MUTED)
        ax.set_ylabel("milisegundos", color=MUTED)
        style(ax)
    top = header(fig, "Escalabilidad: tiempo según el largo de la oración",
                 "Las tres crecen en línea recta. En BETO, con hasta 512 tokens (n < d = 768), "
                 "domina el término lineal n·d². L = 12 capas.", paper)
    fig.tight_layout(rect=(0, 0, 1, top))
    return fig


def figure_llm_stability(metrics: pd.DataFrame, paper: bool = False):
    """In how many sentences the three repetitions of the LLM said the same, for the
    decision, the categories and the tree. In the paper, one column."""
    import matplotlib.pyplot as plt

    tools = [tool for tool in TOOLS if tool in LLM_TOOLS
             and value_of(metrics, "A", "", tool, "total", "repeat_agreement") is not None]
    aspects = {("Decisión", "\n(aceptar o rechazar)"): ("A", "repeat_agreement"),
               ("Categorías", "\n(UPOS)"): ("B", "repeat_agreement"),
               ("Árbol", "\n(solo oraciones con árbol)"): ("A", "repeat_agreement_tree")}
    labels = [name if paper else name + detail for name, detail in aspects]
    values = {(label, tool): value_of(metrics, task, "", tool, "total", metric)
              for label, (task, metric) in zip(labels, aspects.values()) for tool in tools}
    fig, ax = plt.subplots(figsize=(COLUMN, 2.3) if paper else (10, 5.4))
    grouped_bars(ax, labels, tools, values, fontsize=10, paper=paper)
    top = header(fig, "Estabilidad del LLM: ¿sus 3 repeticiones dijeron lo mismo?",
                 "Fracción de oraciones en que las 3 respuestas coinciden "
                 "(1.00 es siempre igual).", paper, legend=tool_handles(tools))
    fig.tight_layout(rect=(0, 0, 1, top))
    return fig


def figure_makers(metrics: pd.DataFrame, expected: dict[str, int],
                  cost: pd.DataFrame | None = None, scaling: pd.DataFrame | None = None,
                  paper: bool = False) -> dict:
    """File name -> a function that draws that figure, for the screen or for the paper.

    The cost and scaling figures are only drawn when experiments/cost.py was run,
    and the LLM stability only when metrics.csv has the agreement of the LLM.
    """
    makers = {
        "task_a_grammar": lambda: figure_task_a(metrics, "in_grammar", paper),
        "task_a_spanish": lambda: figure_task_a(metrics, "spanish_ok", paper),
        "task_a_by_level": lambda: figure_task_a_by_level(metrics, paper),
        "task_a_confusion_grammar": lambda: figure_task_a_confusion(metrics, "in_grammar", paper),
        "task_a_confusion_spanish": lambda: figure_task_a_confusion(metrics, "spanish_ok", paper),
        "task_b": lambda: figure_task_b(metrics, paper),
        "task_c": lambda: figure_task_c(metrics, expected, paper),
    }
    if (metrics["metric"] == "repeat_agreement_tree").any():
        makers["llm_stability"] = lambda: figure_llm_stability(metrics, paper)
    if cost is not None:
        makers["cost_time"] = lambda: figure_cost_time(cost, paper)
    if scaling is not None:
        makers["scaling"] = lambda: figure_scaling(scaling, paper)
    return makers


FORMATS = {"png": False, "pdf": True}   # extension -> drawn for the paper; each in its folder:
                                        # figures/png/ (screen) and figures/pdf/ (IEEE paper)


def save_figures(metrics: pd.DataFrame, expected: dict[str, int], folder: Path = FIGURES,
                 cost: pd.DataFrame | None = None,
                 scaling: pd.DataFrame | None = None) -> list[Path]:
    r"""Delete the old figures and draw every figure again: the screen version in
    figures/png/ and the IEEE version in figures/pdf/.

    Those folders only hold generated figures, so deleting their files loses
    nothing, and a figure that was renamed does not stay behind. The PDF is
    vector, and it is saved at its exact size (no bbox_inches="tight"), so in
    LaTeX \includegraphics[width=\columnwidth] keeps the text at 8 points.
    fonttype 42 embeds the fonts as TrueType so the text in it stays text.
    matplotlib is imported here, and the Agg backend draws to files without
    opening a window.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    saved = []
    for extension, paper in FORMATS.items():
        target = folder / extension
        target.mkdir(parents=True, exist_ok=True)
        for old in target.glob(f"*.{extension}"):
            old.unlink()
        with matplotlib.rc_context({"pdf.fonttype": 42, **(PAPER_RC if paper else {})}):
            for name, draw in figure_makers(metrics, expected, cost, scaling, paper).items():
                fig = draw()
                path = target / f"{name}.{extension}"
                fig.savefig(path, dpi=200, facecolor="white")
                saved.append(path)
                plt.close(fig)
    return saved


def main() -> int:
    saved = save_figures(load_metrics(), expected_attachments(), cost=load_optional(COST),
                         scaling=load_optional(SCALING))
    names = sorted({path.stem for path in saved})
    print(f"{len(names)} gráficas en docs/informe/figures/: png/ (pantalla) y pdf/ (paper IEEE):")
    for name in names:
        print(f"  {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

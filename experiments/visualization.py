"""Figures of the comparison (CONTRATO_FASE2.md, section 9).

Reads results/metrics.csv, written by experiments/metrics.py, and draws the
figures in figures/png/ (GitHub and the notebook) and figures/pdf/ (the LaTeX
report). It does not compute any metric: every number comes from
that file. Each run deletes the old figures and draws them again.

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
FIGURES = ROOT / "figures"

TOOLS = ["parser", "spacy", "hf", "llm_zero", "llm_few"]
NAMES = {                                       # what the reader sees instead of the file name
    "parser": "Parser\n(CFG)",
    "spacy": "spaCy",
    "hf": "HuggingFace\n(BETO)",
    "llm_zero": "LLM\nsin ejemplos",
    "llm_few": "LLM\ncon ejemplos",
}
COLORS = {                                      # validated palette, one fixed color per tool
    "parser": "#257de0", "spacy": "#f47230", "hf": "#00b894",
    "llm_zero": "#f2a600", "llm_few": "#ee7fac",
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

def titled(fig, title: str, subtitle: str, extra: float = 0.0) -> float:
    """Title and subtitle at the top-left, placed in inches so they never overlap.

    Returns the fraction of the height left for the panels, for tight_layout.
    extra reserves more inches under the subtitle (for a legend).
    """
    height = fig.get_figheight()
    fig.suptitle(title, x=0.01, y=1 - 0.12 / height, ha="left", va="top", color=TEXT,
                 fontsize=14)
    fig.text(0.01, 1 - 0.48 / height, subtitle, ha="left", va="top", color=MUTED,
             fontsize=10)
    return 1 - (0.8 + extra) / height


def style(ax) -> None:
    """Recessive axes: no box, a hairline grid behind the bars, gray ticks."""
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def grouped_bars(ax, groups: list[str], tools: list[str], values: dict,
                 fontsize: int = 8) -> None:
    """Bars grouped along the x axis, one bar per tool in its color.

    values[(group, tool)] is a rate or None. Every bar writes its value on top,
    because a printed figure has no tooltip; a rate that does not exist (0 out
    of 0) draws no bar and writes "—".
    """
    import numpy as np

    width = 0.8 / len(tools)
    for index, tool in enumerate(tools):
        xs = np.arange(len(groups)) + (index - (len(tools) - 1) / 2) * width
        heights = [values[(group, tool)] for group in groups]
        ax.bar(xs, [height or 0 for height in heights], width=width, color=COLORS[tool],
               edgecolor="white", linewidth=1.5)
        for x, height in zip(xs, heights):
            text = "—" if height is None else f"{height:.2f}"
            ax.text(x, (height or 0) + 0.015, text, ha="center", va="bottom",
                    fontsize=fontsize, color=TEXT)
    ax.set_xticks(range(len(groups)), groups, color=TEXT, fontsize=10)
    ax.set_ylim(0, 1.12)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
    style(ax)


def tool_legend(fig, tools: list[str], height_inches: float) -> None:
    """One legend for the whole figure, under the subtitle, in the order of the bars."""
    from matplotlib.patches import Patch

    fig.legend([Patch(facecolor=COLORS[tool]) for tool in tools],
               [tool_label(tool) for tool in tools], loc="upper left",
               bbox_to_anchor=(0.005, 1 - 0.78 / height_inches), ncol=len(tools),
               frameon=False, labelcolor=TEXT, handlelength=1.2)


def tool_label(tool: str) -> str:
    return NAMES[tool].replace("\n", " ")


def metric_label(metric: str) -> str:
    """The name of the metric and, under it, what it means in words."""
    name, meaning = RATES[metric]
    return f"{name}\n{meaning}"


# ---------- Figures ----------

A_RATES = ["precision", "recall", "correct_rejection"]


def figure_task_a(metrics: pd.DataFrame, reference: str):
    """Precision, recall and correct rejection against one reference: the metrics on
    the x axis and one bar per tool."""
    import matplotlib.pyplot as plt

    tools = tools_in(metrics, "A")
    values = {(metric_label(rate), tool): value_of(metrics, "A", reference, tool, "total", rate)
              for rate in A_RATES for tool in tools}
    fig, ax = plt.subplots(figsize=(11, 5.6))
    grouped_bars(ax, [metric_label(rate) for rate in A_RATES], tools, values, fontsize=9)
    title, question = REFERENCES[reference]
    top = titled(fig, f"{title} (60 oraciones)", f"{question} 1.00 es todo bien.", extra=0.4)
    tool_legend(fig, tools, fig.get_figheight())
    fig.tight_layout(rect=(0, 0, 1, top))
    return fig


def figure_task_a_by_level(metrics: pd.DataFrame):
    """The three rates against spanish_ok, one plot per level, in one row."""
    import matplotlib.pyplot as plt

    tools = tools_in(metrics, "A")
    names = {"precision": "Precisión", "recall": "Recall", "correct_rejection": "Rechazo"}
    levels = {"1": "Nivel 1: oraciones simples",
              "2": "Nivel 2: modificadores y errores",
              "3": "Nivel 3: excede la gramática"}
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.2), sharey=True)
    for ax, (level, level_name) in zip(axes, levels.items()):
        values = {(names[rate], tool): value_of(metrics, "A", "spanish_ok", tool, level, rate)
                  for rate in A_RATES for tool in tools}
        grouped_bars(ax, [names[rate] for rate in A_RATES], tools, values, fontsize=7)
        ax.set_title(level_name, color=TEXT, fontsize=12, loc="left")
    top = titled(fig, "Tarea A por nivel, contra el español correcto",
                 "Dónde falla cada herramienta. — = no hay oraciones para calcularla "
                 "(en el nivel 1 no hay oraciones incorrectas que rechazar).", extra=0.4)
    tool_legend(fig, tools, fig.get_figheight())
    fig.tight_layout(rect=(0, 0, 1, top))
    return fig


def figure_task_a_confusion(metrics: pd.DataFrame, reference: str):
    """The 2x2 confusion matrix of each tool, as a heatmap with the counts written in."""
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap

    tools = tools_in(metrics, "A")
    cmap = LinearSegmentedColormap.from_list("blues", BLUES)
    fig, axes = plt.subplots(1, len(tools), figsize=(3.1 * len(tools), 3.9), squeeze=False)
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
                        color=ink, fontsize=11)
        ax.set_xticks([0, 1], ["aceptó", "rechazó"], color=TEXT)
        ax.set_yticks([0, 1], ["debía\naceptar", "debía\nrechazar"], color=TEXT)
        ax.tick_params(length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.set_title(NAMES[tool].replace("\n", " "), color=TEXT, fontsize=11)
    title, _ = REFERENCES[reference]
    top = titled(fig, f"Matrices de confusión: {title[0].lower()}{title[1:]}",
                 "Fila: lo que debía hacer. Columna: lo que hizo. VP y VN son aciertos; "
                 "FP y FN, errores. Más oscuro es más oraciones.")
    fig.tight_layout(rect=(0, 0, 1, top))
    return fig


B_TITLES = {
    "accuracy": ("Exactitud", "Palabras bien etiquetadas, sobre las 252 del set"),
    "accuracy_covered": ("Exactitud en lo etiquetado",
                         "Solo en las oraciones que la herramienta etiquetó"),
}


def figure_task_b(metrics: pd.DataFrame):
    """Word accuracy over every sentence and over the labeled ones: two plots in one row,
    one bar per tool, with the tool name under its bar."""
    import matplotlib.pyplot as plt

    tools = tools_in(metrics, "B")
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.0), sharey=True)
    for ax, metric in zip(axes, ["accuracy", "accuracy_covered"]):
        for x, tool in enumerate(tools):
            height = value_of(metrics, "B", "", tool, "total", metric)
            ax.bar(x, height or 0, width=0.62, color=COLORS[tool])
            ax.text(x, (height or 0) + 0.015, "—" if height is None else f"{height:.3f}",
                    ha="center", va="bottom", fontsize=9, color=TEXT)
        ax.set_xticks(range(len(tools)), [NAMES[tool] for tool in tools], color=TEXT,
                      fontsize=9)
        ax.set_ylim(0, 1.12)
        ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
        style(ax)
        name, meaning = B_TITLES[metric]
        ax.set_title(name, color=TEXT, fontsize=12, loc="left", pad=22)
        ax.text(0, 1.02, meaning, transform=ax.transAxes, color=MUTED, fontsize=9,
                va="bottom")
    top = titled(fig, "Tarea B: categoría gramatical de cada palabra (252 palabras)",
                 "A la izquierda, una oración sin etiquetas cuenta todas sus palabras como "
                 "error; a la derecha solo cuentan las oraciones etiquetadas.")
    fig.tight_layout(rect=(0, 0, 1, top))
    return fig


def figure_task_c(metrics: pd.DataFrame, expected: dict[str, int]):
    """Where each tool attaches the prepositional phrase in the ambiguous sentences,
    as stacked horizontal bars, with the expected split on top and the match rate."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    tools = tools_in(metrics, "C")
    rows = ["expected"] + tools
    fig, ax = plt.subplots(figsize=(10, 0.7 * len(rows) + 1.8))
    for row, tool in enumerate(rows):
        left = 0
        for part, (_, color) in ATTACHMENTS.items():
            if tool == "expected":
                count = expected.get(part, 0)
            else:
                count = int(value_of(metrics, "C", "", tool, "total", part) or 0)
            if count:
                ax.barh(row, count, left=left, height=0.55, color=color, edgecolor="white",
                        linewidth=2)
                ax.text(left + count / 2, row, str(count), ha="center", va="center",
                        color="white", fontsize=11)
            left += count
        if tool != "expected":
            rate = value_of(metrics, "C", "", tool, "total", "match_rate")
            ax.text(left + 0.15, row, f"coincide en {rate:.2f}", va="center", color=TEXT,
                    fontsize=10)
    labels = ["Lectura natural\n(set de prueba)"] + [NAMES[tool].replace("\n", " ")
                                                    for tool in tools]
    ax.set_yticks(range(len(rows)), labels, color=TEXT)
    ax.invert_yaxis()
    ax.set_xlim(0, sum(expected.values()) + 1.6)
    ax.set_xticks(range(sum(expected.values()) + 1))
    ax.set_xlabel("oraciones ambiguas", color=MUTED)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0)
    top = titled(fig, "Tarea C: ¿a qué palabra se pega la frase preposicional?",
                 "Ejemplo: en «leyó la carta en la escuela», «en la escuela» puede ir con "
                 "«carta» (sustantivo) o con «leyó» (verbo).", extra=0.4)
    handles = [Patch(facecolor=color) for _, color in ATTACHMENTS.values()]
    fig.legend(handles, [label for label, _ in ATTACHMENTS.values()], loc="upper left",
               bbox_to_anchor=(0.005, 1 - 0.78 / fig.get_figheight()), ncol=3, frameon=False,
               labelcolor=TEXT, handlelength=1.2)
    fig.tight_layout(rect=(0, 0, 1, top))
    return fig


def figure_makers(metrics: pd.DataFrame, expected: dict[str, int]) -> dict:
    """File name -> a function that draws that figure."""
    return {
        "task_a_grammar": lambda: figure_task_a(metrics, "in_grammar"),
        "task_a_spanish": lambda: figure_task_a(metrics, "spanish_ok"),
        "task_a_by_level": lambda: figure_task_a_by_level(metrics),
        "task_a_confusion_grammar": lambda: figure_task_a_confusion(metrics, "in_grammar"),
        "task_a_confusion_spanish": lambda: figure_task_a_confusion(metrics, "spanish_ok"),
        "task_b": lambda: figure_task_b(metrics),
        "task_c": lambda: figure_task_c(metrics, expected),
    }


FORMATS = ("png", "pdf")     # PNG for GitHub and the notebook, PDF (vector) for the LaTeX report
                             # each format in its own folder: figures/png/ and figures/pdf/


def save_figures(metrics: pd.DataFrame, expected: dict[str, int],
                 folder: Path = FIGURES) -> list[Path]:
    """Delete the old figures and draw every figure again, in figures/png/ and figures/pdf/.

    Those folders only hold generated figures, so deleting their files loses
    nothing, and a figure that was renamed does not stay behind. The PDF
    is vector: in LaTeX it stays sharp at any size, and fonttype 42 embeds the
    fonts as TrueType so the text in it stays text. matplotlib is imported here,
    and the Agg backend draws to files without opening a window.
    """
    import matplotlib

    matplotlib.use("Agg")
    matplotlib.rcParams["pdf.fonttype"] = 42
    import matplotlib.pyplot as plt

    for extension in FORMATS:
        (folder / extension).mkdir(parents=True, exist_ok=True)
        for old in (folder / extension).glob(f"*.{extension}"):
            old.unlink()
    saved = []
    for name, draw in figure_makers(metrics, expected).items():
        fig = draw()
        for extension in FORMATS:
            path = folder / extension / f"{name}.{extension}"
            fig.savefig(path, dpi=200, facecolor="white")
            saved.append(path)
        plt.close(fig)
    return saved


def main() -> int:
    saved = save_figures(load_metrics(), expected_attachments())
    names = sorted({path.stem for path in saved})
    print(f"{len(names)} gráficas en figures/png/ y figures/pdf/:")
    for name in names:
        print(f"  {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

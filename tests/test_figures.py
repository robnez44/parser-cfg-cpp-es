"""Tests for experiments/visualization.py.

The figures are drawn from small metrics written with experiments/metrics.py, the
same way the real ones are: the module only reads results/metrics.csv.
"""

import json

import pandas as pd
import pytest

from experiments.metrics import compute, write
from experiments.visualization import (COLUMN, PAGE, expected_attachments, figure_makers,
                                       figure_task_a, font, load_metrics, load_optional,
                                       milliseconds, save_figures, times_slower, tools_in,
                                       value_of)

TEST_SET = pd.DataFrame([
    {"id": "S1", "level": 1, "spanish_ok": True, "in_grammar": True,
     "upos": ["DET", "NOUN", "VERB"], "ambiguous": False, "attachment": None},
    {"id": "S2", "level": 3, "spanish_ok": True, "in_grammar": False,
     "upos": ["DET", "NOUN", "VERB", "ADP", "NOUN"], "ambiguous": True, "attachment": "verb"},
])
RESULTS = pd.DataFrame([
    {"id": "S1", "tool": "parser", "accepted": True, "upos": ["DET", "NOUN", "VERB"],
     "attachment": None},
    {"id": "S2", "tool": "parser", "accepted": False, "upos": None, "attachment": "noun"},
    {"id": "S1", "tool": "hf", "accepted": None, "upos": ["DET", "NOUN", "VERB"],
     "attachment": None},
    {"id": "S2", "tool": "hf", "accepted": None, "upos": ["DET", "NOUN", "VERB", "ADP", "NOUN"],
     "attachment": None},
])


@pytest.fixture
def metrics(tmp_path):
    """The metrics of the small set, written to a CSV and read back as the module does."""
    write(*compute(TEST_SET, RESULTS), folder=tmp_path)
    return load_metrics(tmp_path / "metrics.csv")


def test_load_metrics_keeps_empty_references_and_values(metrics):
    coverage = metrics[(metrics["task"] == "A") & (metrics["metric"] == "coverage")]
    assert set(coverage["reference"]) == {""}
    assert metrics["value"].dtype == float


def test_value_of_returns_none_for_an_empty_or_missing_cell(metrics):
    assert value_of(metrics, "A", "in_grammar", "parser", "total", "precision") == 1.0
    assert value_of(metrics, "A", "spanish_ok", "parser", "3", "precision") is None
    assert value_of(metrics, "A", "in_grammar", "hf", "total", "precision") is None


def test_tools_in_keeps_the_order_and_skips_tools_outside_the_task(metrics):
    assert tools_in(metrics, "A") == ["parser"]
    assert tools_in(metrics, "B") == ["parser", "hf"]


def test_expected_attachments_counts_only_ambiguous_sentences(tmp_path):
    path = tmp_path / "test_set.jsonl"
    lines = [{"ambiguous": True, "attachment": "noun"}, {"ambiguous": True, "attachment": "verb"},
             {"ambiguous": True, "attachment": "verb"}, {"ambiguous": False, "attachment": None}]
    path.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
    assert expected_attachments(path) == {"noun": 1, "verb": 2}


def test_save_figures_draws_every_figure_and_removes_old_ones(metrics, tmp_path):
    folder = tmp_path / "figures"
    for extension in ("png", "pdf"):
        (folder / extension).mkdir(parents=True)
        (folder / extension / f"renamed_long_ago.{extension}").write_bytes(b"old")
    (folder / "notes.txt").write_text("not a figure", encoding="utf-8")
    saved = save_figures(metrics, {"noun": 0, "verb": 1}, folder=folder)
    names = figure_makers(metrics, {})
    for extension in ("png", "pdf"):
        assert ({path.name for path in (folder / extension).iterdir()}
                == {f"{name}.{extension}" for name in names})
    assert all(path.stat().st_size > 0 for path in saved)
    assert (folder / "notes.txt").exists()


# ---------- Cost and scaling ----------
COST = pd.DataFrame([
    {"tool": "parser", "metric": "time_per_sentence", "value": 0.01, "unit": "ms"},
    {"tool": "spacy", "metric": "time_per_sentence", "value": 2.5, "unit": "ms"},
    {"tool": "llm_zero", "metric": "seconds_per_call", "value": 3.0, "unit": "s (estimado)"},
])
SCALING = pd.DataFrame([
    {"tool": tool, "words": words, "seconds": seconds}
    for tool, base in [("parser", 1e-5), ("spacy", 1e-3)]
    for words, seconds in [(10, base), (100, base * 10)]
])


@pytest.mark.parametrize("value, text", [(0.008, "0.008 ms"), (42.27, "42.3 ms"),
                                         (3000, "3,000 ms")])
def test_milliseconds_uses_the_decimals_it_needs(value, text):
    assert milliseconds(value) == text


def test_times_slower_rounds_to_two_significant_digits():
    assert times_slower(2.639, 0.008) == "330 veces el parser"
    assert times_slower(3000, 0.008) == "380,000 veces el parser"


def test_load_optional_returns_none_when_cost_was_not_run(tmp_path):
    assert load_optional(tmp_path / "cost.csv") is None


def test_cost_and_scaling_figures_are_drawn_only_with_their_data(metrics):
    assert {"cost_time", "scaling"}.isdisjoint(figure_makers(metrics, {}))
    makers = figure_makers(metrics, {}, cost=COST, scaling=SCALING)
    assert {"cost_time", "scaling"} <= set(makers)


def test_save_figures_draws_cost_and_scaling(metrics, tmp_path):
    saved = save_figures(metrics, {"noun": 0, "verb": 1}, folder=tmp_path, cost=COST,
                         scaling=SCALING)
    assert {"cost_time.png", "scaling.pdf"} <= {path.name for path in saved}


# ---------- Paper (IEEE) ----------
def test_font_keeps_the_screen_size_and_shrinks_to_8_points_in_the_paper():
    assert font(14, paper=False) == 14
    assert (font(14, True), font(10, True), font(7, True)) == (9, 8, 7)


def test_paper_figures_have_the_width_of_a_column_or_the_page(metrics):
    import matplotlib.pyplot as plt

    widths = {name: draw().get_figwidth()
              for name, draw in figure_makers(metrics, {"noun": 0, "verb": 1}, paper=True).items()}
    plt.close("all")
    assert set(widths.values()) <= {COLUMN, PAGE}
    assert widths["task_a_spanish"] == COLUMN and widths["task_a_by_level"] == PAGE


def test_only_the_screen_version_draws_the_title(metrics):
    import matplotlib.pyplot as plt

    screen = figure_task_a(metrics, "in_grammar")
    paper = figure_task_a(metrics, "in_grammar", paper=True)
    assert screen.get_suptitle() and not paper.get_suptitle()
    plt.close("all")

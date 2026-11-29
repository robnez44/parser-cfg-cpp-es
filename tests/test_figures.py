"""Tests for experiments/visualization.py.

The figures are drawn from small metrics written with experiments/metrics.py, the
same way the real ones are: the module only reads results/metrics.csv.
"""

import json

import pandas as pd
import pytest

from experiments.metrics import compute, write
from experiments.visualization import (expected_attachments, figure_makers, load_metrics,
                                       save_figures, tools_in, value_of)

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

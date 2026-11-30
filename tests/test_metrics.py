"""Tests for experiments/metrics.py with a tiny set whose metrics are counted by hand.

    id  level  spanish_ok  in_grammar   parser   llm_zero (valid_tree)   hf
    S1  1      True        True         acepta   acepta   (sí)           null
    S2  2      False       False        rechaza  null     (no)           null
    S3  3      True        False        rechaza  acepta   (sí)           null
    S4  3      True        False        rechaza  rechaza  (sí)           null
"""

import pandas as pd
import pytest

from experiments.metrics import (aligned, answer_key, compute, join, llm_deviation, outcome,
                                 rates, repeat_agreement, rounded, summary, task_a, task_b,
                                 task_c, upos_confusion, write)

TEST_SET = pd.DataFrame([
    {"id": "S1", "level": 1, "spanish_ok": True, "in_grammar": True},
    {"id": "S2", "level": 2, "spanish_ok": False, "in_grammar": False},
    {"id": "S3", "level": 3, "spanish_ok": True, "in_grammar": False},
    {"id": "S4", "level": 3, "spanish_ok": True, "in_grammar": False},
]).assign(upos=None, ambiguous=False, attachment=None)


def answers(tool: str, accepted: list, valid_tree: list | None = None) -> list[dict]:
    lines = [{"id": f"S{n}", "tool": tool, "accepted": value, "upos": None, "attachment": None}
             for n, value in enumerate(accepted, start=1)]
    if valid_tree is not None:
        for line, valid in zip(lines, valid_tree):
            line["valid_tree"] = valid
    return lines


RESULTS = pd.DataFrame(
    answers("parser", [True, False, False, False])
    + answers("llm_zero", [True, None, True, False], valid_tree=[True, False, True, True])
    + answers("hf", [None, None, None, None])
)


COUNTS = ("VP", "FP", "VN", "FN")


def counts(rows, tool, reference, level="total"):
    """[VP, FP, VN, FN] of one tool against one reference."""
    return [metric(rows, tool, name, reference, level) for name in COUNTS]


def metric(rows, tool, name, reference="", level="total"):
    """The value of one row of the long table. Fails if there is not exactly one."""
    found = [r["value"] for r in rows if (r["tool"], r["metric"], r["reference"], r["level"])
             == (tool, name, reference, level)]
    assert len(found) == 1, f"se esperaba una fila para {tool} {name} {reference} {level}"
    return found[0]


@pytest.fixture
def rows_a():
    return task_a(join(TEST_SET, RESULTS))


# ---------- outcome and rates ----------
@pytest.mark.parametrize("accepted, expected, result", [
    (True, True, "VP"), (True, False, "FP"), (False, False, "VN"), (False, True, "FN"),
    (None, True, "FN"), (None, False, "FP"),
])
def test_outcome_of_each_answer(accepted, expected, result):
    assert outcome(accepted, expected) == result


def test_rates_from_counts():
    assert rates(vp=3, fp=1, vn=2, fn=2) == {
        "precision": 3 / 4, "recall": 3 / 5, "correct_rejection": 2 / 3}


def test_rates_leave_an_empty_cell_when_dividing_by_zero():
    assert rates(vp=0, fp=0, vn=0, fn=2) == {
        "precision": None, "recall": 0.0, "correct_rejection": None}


# ---------- join ----------
def test_join_puts_the_expected_values_next_to_each_answer():
    joined = join(TEST_SET, RESULTS)
    assert len(joined) == 12
    assert {"upos_expected", "attachment_expected", "in_grammar", "level"} <= set(joined.columns)


def test_join_rejects_a_tool_that_skips_a_sentence():
    with pytest.raises(ValueError, match="parser no tiene resultado para: S4"):
        join(TEST_SET, pd.DataFrame(answers("parser", [True, False, False])))


# ---------- task A ----------
def test_task_a_parser_against_in_grammar(rows_a):
    assert counts(rows_a, "parser", "in_grammar") == [1, 0, 3, 0]
    assert metric(rows_a, "parser", "precision", "in_grammar") == 1.0
    assert metric(rows_a, "parser", "recall", "in_grammar") == 1.0
    assert metric(rows_a, "parser", "correct_rejection", "in_grammar") == 1.0


def test_task_a_parser_against_spanish_ok(rows_a):
    assert counts(rows_a, "parser", "spanish_ok") == [1, 0, 1, 2]
    assert metric(rows_a, "parser", "recall", "spanish_ok") == pytest.approx(1 / 3)


def test_task_a_by_level(rows_a):
    assert metric(rows_a, "parser", "FN", "spanish_ok", level="3") == 2
    assert metric(rows_a, "parser", "precision", "spanish_ok", level="3") is None
    assert metric(rows_a, "parser", "recall", "spanish_ok", level="3") == 0.0


def test_task_a_missing_answer_counts_as_an_error(rows_a):
    # S2 had to be rejected and the LLM gave no answer: it counts as FP.
    assert counts(rows_a, "llm_zero", "in_grammar") == [1, 2, 1, 0]
    assert metric(rows_a, "llm_zero", "precision", "in_grammar") == pytest.approx(1 / 3)
    assert metric(rows_a, "llm_zero", "coverage") == 0.75


def test_task_a_skips_a_tool_without_answers(rows_a):
    assert not [r for r in rows_a if r["tool"] == "hf"]


# ---------- LLM deviation ----------
def test_llm_deviation_rate_and_invalid_trees():
    rows = llm_deviation(join(TEST_SET, RESULTS))
    assert metric(rows, "llm_zero", "deviation_rate") == 0.5          # accepts S3, not S4
    assert metric(rows, "llm_zero", "invalid_tree_rate") == 0.25      # only S2
    assert not [r for r in rows if r["tool"] == "parser"]


# ---------- Task B: categories ----------
# U1 and U2 are correct Spanish and have an expected upos (3 + 5 = 8 words); U3 does not.
#
#        expected                  parser   spacy                       hf
#  U1 1  DET NOUN VERB             3/3      DET ADJ VERB: 2/3           3/3
#  U2 3  DET NOUN VERB DET NOUN    null     6 labels: length mismatch   ADP for the 2nd DET: 4/5
#  U3 2  null (not graded)         null     anything                    anything
UPOS_SET = pd.DataFrame([
    {"id": "U1", "level": 1, "upos": ["DET", "NOUN", "VERB"]},
    {"id": "U2", "level": 3, "upos": ["DET", "NOUN", "VERB", "DET", "NOUN"]},
    {"id": "U3", "level": 2, "upos": None},
]).assign(spanish_ok=True, in_grammar=True, ambiguous=False, attachment=None)


def labels(tool: str, lists: list) -> list[dict]:
    return [{"id": f"U{n}", "tool": tool, "accepted": None, "upos": value, "attachment": None}
            for n, value in enumerate(lists, start=1)]


UPOS_RESULTS = pd.DataFrame(
    labels("parser", [["DET", "NOUN", "VERB"], None, None])
    + labels("spacy", [["DET", "ADJ", "VERB"], ["DET", "NOUN", "VERB", "DET", "NOUN", "ADP"],
                       ["DET", "NOUN"]])
    + labels("hf", [["DET", "NOUN", "VERB"], ["DET", "NOUN", "VERB", "ADP", "NOUN"], ["X"]])
    + labels("llm_zero", [None, None, None])
)


@pytest.fixture
def rows_b():
    return task_b(join(UPOS_SET, UPOS_RESULTS))


@pytest.mark.parametrize("predicted, expected, result", [
    (["DET", "NOUN"], ["DET", "VERB"], True),
    (None, ["DET"], False),
    (["DET", "NOUN", "ADP"], ["DET", "NOUN"], False),
])
def test_aligned_needs_one_label_per_word(predicted, expected, result):
    assert aligned(predicted, expected) is result


def test_task_b_counts_missing_output_as_errors(rows_b):
    assert metric(rows_b, "parser", "accuracy") == 3 / 8
    assert metric(rows_b, "parser", "coverage") == 1 / 2
    assert metric(rows_b, "parser", "accuracy_covered") == 1.0


def test_task_b_length_mismatch_counts_as_not_labeled(rows_b):
    assert metric(rows_b, "spacy", "accuracy") == 2 / 8
    assert metric(rows_b, "spacy", "accuracy_covered") == pytest.approx(2 / 3)
    assert metric(rows_b, "spacy", "length_mismatch") == 1
    assert metric(rows_b, "spacy", "coverage") == 1 / 2


def test_task_b_by_level(rows_b):
    assert metric(rows_b, "hf", "accuracy") == 7 / 8
    assert metric(rows_b, "hf", "accuracy", level="3") == 4 / 5
    assert metric(rows_b, "hf", "accuracy", level="1") == 1.0


def test_task_b_ignores_sentences_without_expected_upos(rows_b):
    assert not [r for r in rows_b if r["level"] == "2"]


def test_task_b_skips_a_tool_without_labels(rows_b):
    assert not [r for r in rows_b if r["tool"] == "llm_zero"]


def test_upos_confusion_counts_expected_against_predicted():
    table = upos_confusion(join(UPOS_SET, UPOS_RESULTS))
    spacy = table[table["tool"] == "spacy"]
    assert list(spacy.itertuples(index=False, name=None)) == [
        ("spacy", "DET", "DET", 1), ("spacy", "NOUN", "ADJ", 1), ("spacy", "VERB", "VERB", 1)]
    hf = table[table["tool"] == "hf"].set_index(["expected", "predicted"])["count"]
    assert hf[("DET", "ADP")] == 1 and hf[("NOUN", "NOUN")] == 3


# ---------- Task C: ambiguity ----------
# A1, A2 and A3 are ambiguous; N1 is not and never counts.
#
#      expected   parser   spacy   hf
#  A1  noun       noun     noun    null
#  A2  verb       noun     verb    null
#  A3  verb       null     noun    null
#  N1  -          noun     verb    null
AMBIGUOUS_SET = pd.DataFrame([
    {"id": "A1", "ambiguous": True, "attachment": "noun"},
    {"id": "A2", "ambiguous": True, "attachment": "verb"},
    {"id": "A3", "ambiguous": True, "attachment": "verb"},
    {"id": "N1", "ambiguous": False, "attachment": None},
]).assign(level=2, spanish_ok=True, in_grammar=True, upos=None)


def attachments(tool: str, values: list) -> list[dict]:
    ids = ["A1", "A2", "A3", "N1"]
    return [{"id": i, "tool": tool, "accepted": None, "upos": None, "attachment": value}
            for i, value in zip(ids, values)]


AMBIGUOUS_RESULTS = pd.DataFrame(
    attachments("parser", ["noun", "noun", None, "noun"])
    + attachments("spacy", ["noun", "verb", "noun", "verb"])
    + attachments("hf", [None, None, None, None])
)


@pytest.fixture
def rows_c():
    return task_c(join(AMBIGUOUS_SET, AMBIGUOUS_RESULTS))


def test_task_c_counts_each_choice(rows_c):
    assert [metric(rows_c, "spacy", name) for name in ("noun", "verb", "no_answer")] == [2, 1, 0]
    assert metric(rows_c, "spacy", "matches") == 2
    assert metric(rows_c, "spacy", "match_rate") == pytest.approx(2 / 3)


def test_task_c_no_answer_counts_as_a_miss(rows_c):
    assert [metric(rows_c, "parser", name) for name in ("noun", "verb", "no_answer")] == [2, 0, 1]
    assert metric(rows_c, "parser", "match_rate") == pytest.approx(1 / 3)


def test_task_c_skips_a_tool_without_attachments(rows_c):
    assert not [r for r in rows_c if r["tool"] == "hf"]


# ---------- Output ----------
def test_compute_orders_the_tools_as_in_the_tables():
    metrics, _ = compute(TEST_SET, RESULTS)
    task_a_tools = list(dict.fromkeys(metrics.loc[metrics["task"] == "A", "tool"]))
    assert task_a_tools == ["parser", "llm_zero"]


@pytest.mark.parametrize("value, result", [(1 / 3, 0.333), (2, 2), (None, None), (0.5, 0.5)])
def test_rounded_only_touches_rates(value, result):
    assert rounded(value) == result


def test_write_leaves_an_empty_cell_for_an_undefined_rate(tmp_path):
    metrics, confusion = compute(TEST_SET, RESULTS)
    write(metrics, confusion, folder=tmp_path)
    written = pd.read_csv(tmp_path / "metrics.csv", keep_default_na=False, dtype=str)

    def cell(tool, reference, level):
        chosen = written[(written["tool"] == tool) & (written["reference"] == reference)
                         & (written["level"] == level) & (written["metric"] == "precision")]
        return chosen["value"].tolist()

    assert cell("parser", "spanish_ok", "3") == [""]
    assert cell("llm_zero", "in_grammar", "total") == ["0.333"]
    vp = written[(written["tool"] == "parser") & (written["reference"] == "in_grammar")
                 & (written["level"] == "total") & (written["metric"] == "VP")]
    assert vp["value"].tolist() == ["1"]
    assert (tmp_path / "upos_confusion.csv").exists()


def test_summary_marks_a_task_the_tool_does_not_do():
    metrics, _ = compute(TEST_SET, RESULTS)
    lines = summary(metrics).splitlines()
    assert lines[0].split()[:3] == ["A", "gram", "precisión"]
    assert "—" in next(line for line in lines if line.startswith("parser"))


# ---------- LLM: agreement between repetitions ----------
# Three repetitions per sentence. S1 is accepted with the same tree three times (spaces
# aside), S2 changes its tree once, S3 is rejected three times (no tree) and S4 has one
# answer that could not be read.
def log(sentence: str, accepted, tree=None, upos=("DET",)) -> dict:
    parsed = {"accepted": accepted, "tree": tree, "upos": list(upos), "violated_rule": None}
    return {"id": sentence, "parsed": parsed}


AGREEMENT_LOGS = {"llm_zero": [
    log("S1", True, "(S (A a))"), log("S1", True, "(S  (A a))"), log("S1", True, "(S (A a))"),
    log("S2", True, "(S (A a))"), log("S2", True, "(S (B a))"), log("S2", True, "(S (A a))"),
    log("S3", False), log("S3", False), log("S3", False),
    log("S4", True, "(S (A a))"), log("S4", True, "(S (A a))"), {"id": "S4", "parsed": None},
]}


@pytest.fixture
def rows_agreement():
    return repeat_agreement(AGREEMENT_LOGS, TEST_SET)


def test_answer_key_ignores_spaces_in_trees_and_marks_unreadable_answers():
    assert answer_key({"tree": "(S  (A a))"}, "tree") == answer_key({"tree": "(S (A a))"}, "tree")
    assert answer_key(None, "accepted") == "<ilegible>"


def test_repeat_agreement_on_the_decision(rows_agreement):
    # S1, S2 and S3 agree; S4 has an unreadable answer: 3 of 4
    rows_a = [r for r in rows_agreement if r["task"] == "A"]
    assert metric(rows_a, "llm_zero", "repeat_agreement") == 0.75


def test_repeat_agreement_on_the_tree_only_counts_sentences_with_a_tree(rows_agreement):
    # S3 has no tree and is left out; of S1, S2 and S4 only S1 agrees
    assert metric(rows_agreement, "llm_zero", "repeat_agreement_tree") == pytest.approx(1 / 3)


def test_repeat_agreement_on_the_categories(rows_agreement):
    rows_b = [r for r in rows_agreement if r["task"] == "B"]
    assert metric(rows_b, "llm_zero", "repeat_agreement") == 0.75


def test_compute_adds_the_agreement_only_with_logs():
    with_logs, _ = compute(TEST_SET, RESULTS, AGREEMENT_LOGS)
    without_logs, _ = compute(TEST_SET, RESULTS)
    assert "repeat_agreement_tree" in set(with_logs["metric"])
    assert "repeat_agreement_tree" not in set(without_logs["metric"])

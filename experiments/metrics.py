"""Metrics of phase 2 (CONTRATO_FASE2.md, section 9).

Reads data/test_set.jsonl, every results/<tool>.jsonl and the LLM logs in
logs/llm/ (for the agreement between repetitions), and writes
results/metrics.csv in long format: one row per number, with the columns
task, reference, tool, level, metric and value.

    uv run python -m experiments.metrics
"""

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
TEST_SET = ROOT / "data" / "test_set.jsonl"
RESULTS = ROOT / "results"
LOGS = ROOT / "logs" / "llm"

TOOLS = ["parser", "spacy", "hf", "llm_zero", "llm_few"]     # order of the tables and plots
LLM_TOOLS = {"llm_zero", "llm_few"}
LLM_LOGS = {"llm_zero": "zero.jsonl", "llm_few": "few.jsonl"}
# what each repetition of the LLM answered: (field of its answer, task, metric name)
AGREEMENT = [("accepted", "A", "repeat_agreement"), ("upos", "B", "repeat_agreement"),
             ("tree", "A", "repeat_agreement_tree")]
REFERENCES = ["in_grammar", "spanish_ok"]
COLUMNS = ["task", "reference", "tool", "level", "metric", "value"]
EXPECTED = ["id", "level", "spanish_ok", "in_grammar", "upos", "ambiguous", "attachment"]


# ---------- Inputs ----------

def read_jsonl(path: Path) -> pd.DataFrame:
    """One row per line. json.loads keeps true, false and null as True, False and None."""
    with open(path, encoding="utf-8") as file:
        return pd.DataFrame([json.loads(line) for line in file if line.strip()])


def load_results(folder: Path = RESULTS) -> pd.DataFrame:
    """Every results/<tool>.jsonl in one table."""
    return pd.concat([read_jsonl(path) for path in sorted(folder.glob("*.jsonl"))],
                     ignore_index=True)


def join(test_set: pd.DataFrame, results: pd.DataFrame) -> pd.DataFrame:
    """One row per (sentence, tool): what the tool answered next to what was expected.

    The expected upos and attachment get the suffix _expected. Every tool must
    answer every sentence of the set, as section 8 asks.
    """
    for tool, answers in results.groupby("tool"):
        missing = set(test_set["id"]) - set(answers["id"])
        if missing:
            raise ValueError(f"{tool} no tiene resultado para: {', '.join(sorted(missing))}")
    return results.merge(test_set[EXPECTED], on="id", suffixes=("", "_expected"),
                         validate="many_to_one")


def by_level(answers: pd.DataFrame):
    """Yield ("total", all rows) and then (level, rows of that level)."""
    yield "total", answers
    for level, group in answers.groupby("level"):
        yield str(level), group


def ratio(part: int, whole: int) -> float | None:
    """part / whole, or None when whole is 0: the CSV leaves the cell empty."""
    return part / whole if whole else None


def row(task: str, reference: str, tool: str, level: str, metric: str, value) -> dict:
    return dict(zip(COLUMNS, (task, reference, tool, level, metric, value)))


# ---------- Task A: accept or reject ----------

def outcome(accepted: bool | None, expected: bool) -> str:
    """VP, FP, VN or FN, with "accept" as the positive class.

    No answer (None) counts as an error: FN if the sentence had to be accepted,
    FP if it had to be rejected.
    """
    if accepted is None:
        return "FN" if expected else "FP"
    if accepted:
        return "VP" if expected else "FP"
    return "FN" if expected else "VN"


def rates(vp: int, fp: int, vn: int, fn: int) -> dict[str, float | None]:
    return {
        "precision": ratio(vp, vp + fp),
        "recall": ratio(vp, vp + fn),
        "correct_rejection": ratio(vn, vn + fp),
    }


def does_task_a(answers: pd.DataFrame) -> bool:
    """A tool with accepted = null in every sentence does not take part in task A."""
    return answers["accepted"].notna().any()


def task_a(joined: pd.DataFrame) -> list[dict]:
    """Counts, precision, recall and correct rejection against each reference, plus coverage."""
    rows = []
    for tool, answers in joined.groupby("tool", sort=False):
        if not does_task_a(answers):
            continue
        for level, group in by_level(answers):
            covered = group["accepted"].notna().sum()
            rows.append(row("A", "", tool, level, "coverage", ratio(covered, len(group))))
        for reference in REFERENCES:
            scored = answers.assign(outcome=[outcome(accepted, expected) for accepted, expected
                                             in zip(answers["accepted"], answers[reference])])
            for level, group in by_level(scored):
                counts = group["outcome"].value_counts()
                vp, fp, vn, fn = (int(counts.get(name, 0)) for name in ("VP", "FP", "VN", "FN"))
                values = {"VP": vp, "FP": fp, "VN": vn, "FN": fn, **rates(vp, fp, vn, fn)}
                rows += [row("A", reference, tool, level, metric, value)
                         for metric, value in values.items()]
    return rows


def llm_deviation(joined: pd.DataFrame) -> list[dict]:
    """How the LLM leaves the rules (sections 9 and 11).

    deviation_rate: of the sentences that are correct Spanish but outside the
    grammar, the fraction it accepts. invalid_tree_rate: the fraction of
    answers whose tree does not pass the validator.
    """
    rows = []
    for tool, answers in joined.groupby("tool", sort=False):
        if tool not in LLM_TOOLS:
            continue
        outside = answers[answers["spanish_ok"] & ~answers["in_grammar"]]
        for level, group in by_level(outside):
            accepted = group["accepted"].eq(True).sum()
            rows.append(row("A", "", tool, level, "deviation_rate",
                            ratio(accepted, len(group))))
        for level, group in by_level(answers):
            invalid = group["valid_tree"].eq(False).sum()
            rows.append(row("A", "", tool, level, "invalid_tree_rate",
                            ratio(invalid, len(group))))
    return rows


# ---------- Task B: categories (UPOS) ----------

def aligned(predicted: list[str] | None, expected: list[str]) -> bool:
    """True if the tool labeled the sentence with one category per expected word.

    No output and a list of another length are treated the same way: the
    sentence counts as not labeled and every one of its words as an error.
    """
    return predicted is not None and len(predicted) == len(expected)


def score_upos(answers: pd.DataFrame) -> pd.DataFrame:
    """Per sentence: its words, how many the tool got right, and whether it labeled it."""
    predicted_lists, expected_lists = answers["upos"], answers["upos_expected"]
    labeled = [aligned(predicted, expected)
               for predicted, expected in zip(predicted_lists, expected_lists)]
    correct = [sum(p == e for p, e in zip(predicted, expected)) if ok else 0
               for predicted, expected, ok in zip(predicted_lists, expected_lists, labeled)]
    mismatch = [predicted is not None and not ok
                for predicted, ok in zip(predicted_lists, labeled)]
    words = expected_lists.map(len)
    return answers.assign(words=words, labeled=labeled, correct=correct, mismatch=mismatch)


def task_b(joined: pd.DataFrame) -> list[dict]:
    """Word accuracy, accuracy over the labeled sentences, coverage and length mismatches.

    Only sentences with an expected upos count (the ones that are correct Spanish).
    A tool with upos = null in every sentence does not take part in task B.
    """
    rows = []
    graded = joined[joined["upos_expected"].notna()]
    for tool, answers in graded.groupby("tool", sort=False):
        if answers["upos"].isna().all():
            continue
        scored = score_upos(answers)
        for level, group in by_level(scored):
            words = group["words"].sum()
            covered_words = group.loc[group["labeled"], "words"].sum()
            correct = group["correct"].sum()
            values = {
                "accuracy": ratio(correct, words),
                "accuracy_covered": ratio(correct, covered_words),
                "coverage": ratio(group["labeled"].sum(), len(group)),
                "length_mismatch": int(group["mismatch"].sum()),
            }
            rows += [row("B", "", tool, level, metric, value) for metric, value in values.items()]
    return rows


def upos_confusion(joined: pd.DataFrame) -> pd.DataFrame:
    """How many words of each expected category got each predicted category, per tool.

    Only the labeled sentences enter: the ones without output are already in coverage.
    Columns: tool, expected, predicted, count.
    """
    pairs = [(tool, e, p)
             for tool, predicted, expected in zip(joined["tool"], joined["upos"],
                                                  joined["upos_expected"])
             if expected is not None and aligned(predicted, expected)
             for p, e in zip(predicted, expected)]
    table = pd.DataFrame(pairs, columns=["tool", "expected", "predicted"])
    return (table.value_counts().rename("count").reset_index()
            .sort_values(["tool", "expected", "predicted"], ignore_index=True))


# ---------- Task C: ambiguity ----------

ATTACHMENTS = ["noun", "verb"]


def task_c(joined: pd.DataFrame) -> list[dict]:
    """Where each tool attaches the prepositional phrase in the ambiguous sentences.

    noun and verb count each choice, no_answer the sentences without one, and
    matches the ones that agree with the expected attachment. match_rate divides
    by every ambiguous sentence, so no answer counts as a miss. A tool without
    any attachment in the ambiguous sentences does not take part in task C.
    """
    rows = []
    ambiguous = joined[joined["ambiguous"]]
    for tool, answers in ambiguous.groupby("tool", sort=False):
        if answers["attachment"].isna().all():
            continue
        for level, group in by_level(answers):
            matches = (group["attachment"] == group["attachment_expected"]).sum()
            values = {name: int(group["attachment"].eq(name).sum()) for name in ATTACHMENTS}
            values["no_answer"] = int(group["attachment"].isna().sum())
            values["matches"] = int(matches)
            values["match_rate"] = ratio(matches, len(group))
            rows += [row("C", "", tool, level, metric, value) for metric, value in values.items()]
    return rows


# ---------- LLM: agreement between repetitions ----------

def load_llm_logs(folder: Path = LOGS) -> dict[str, list[dict]]:
    """The log of each LLM mode that exists, by tool name."""
    return {tool: [json.loads(line) for line in open(folder / name, encoding="utf-8")
                   if line.strip()]
            for tool, name in LLM_LOGS.items() if (folder / name).exists()}


def answer_key(parsed: dict | None, field: str) -> str:
    """A comparable form of one field of one answer.

    An answer that could not be read is its own value, so it never agrees with a
    readable one. Trees are rewritten in one standard form first, so two trees
    that differ only in spaces count as the same tree.
    """
    if not isinstance(parsed, dict):
        return "<ilegible>"
    value = parsed.get(field)
    if field == "tree" and isinstance(value, str):
        from nltk import Tree

        try:
            return Tree.fromstring(value).pformat(margin=sys.maxsize)
        except ValueError:
            return " ".join(value.split())
    return json.dumps(value, ensure_ascii=False)


def repeat_agreement(logs: dict[str, list[dict]], test_set: pd.DataFrame) -> list[dict]:
    """Robustness of the LLM: in how many sentences its repetitions all said the same.

    One rate per field: the decision (accepted), the categories (upos) and the
    tree, in total and by level. The tree only counts the sentences where some
    repetition gave a tree: a rejected sentence has no tree three times, and that
    agreement says nothing.
    """
    levels = dict(zip(test_set["id"], test_set["level"]))
    rows = []
    for tool, entries in logs.items():
        by_sentence: dict[str, list[dict | None]] = {}
        for entry in entries:
            by_sentence.setdefault(entry["id"], []).append(entry.get("parsed"))
        table = pd.DataFrame([
            {"id": sentence, "level": levels[sentence],
             "has_tree": any(isinstance(answer, dict) and answer.get("tree")
                             for answer in answers),
             **{field: len({answer_key(answer, field) for answer in answers}) == 1
                for field, _, _ in AGREEMENT}}
            for sentence, answers in by_sentence.items() if sentence in levels
        ])
        for field, task, metric in AGREEMENT:
            counted = table[table["has_tree"]] if field == "tree" else table
            for level, group in by_level(counted):
                rows.append(row(task, "", tool, level, metric,
                                ratio(int(group[field].sum()), len(group))))
    return rows


# ---------- Output ----------

DIGITS = 3
SUMMARY = {                                  # column in the terminal: (task, reference, metric)
    "A gram precisión": ("A", "in_grammar", "precision"),
    "A gram recall": ("A", "in_grammar", "recall"),
    "A gram rechazo": ("A", "in_grammar", "correct_rejection"),
    "A español recall": ("A", "spanish_ok", "recall"),
    "B exactitud": ("B", "", "accuracy"),
    "B exactitud cubiertas": ("B", "", "accuracy_covered"),
    "C acierto": ("C", "", "match_rate"),
}


def compute(test_set: pd.DataFrame, results: pd.DataFrame,
            llm_logs: dict[str, list[dict]] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Every metric in long format, and the upos confusion table.

    llm_logs (from load_llm_logs) adds the agreement between the repetitions of
    the LLM; without it that metric is left out.
    """
    joined = join(test_set, results)
    rows = task_a(joined) + llm_deviation(joined) + task_b(joined) + task_c(joined)
    if llm_logs:
        rows += repeat_agreement(llm_logs, test_set)
    # dtype=object keeps each value as it is: counts as int, rates as float, None empty.
    # Without it pandas turns the column into float and 33 becomes 33.0.
    metrics = pd.DataFrame(rows, columns=COLUMNS, dtype=object)
    rank = metrics["tool"].map(lambda tool: TOOLS.index(tool) if tool in TOOLS else len(TOOLS))
    metrics = (metrics.assign(rank=rank).sort_values(["task", "rank"], kind="stable")
               .drop(columns="rank").reset_index(drop=True))
    return metrics, upos_confusion(joined)


def rounded(value, digits: int = DIGITS):
    """Round the rates for the CSV. Counts and empty cells stay as they are."""
    return round(value, digits) if isinstance(value, float) else value


def write(metrics: pd.DataFrame, confusion: pd.DataFrame, folder: Path = RESULTS) -> None:
    """results/metrics.csv and results/upos_confusion.csv. An empty cell is an undefined rate."""
    values = pd.Series([rounded(value) for value in metrics["value"]], index=metrics.index,
                       dtype=object)
    metrics.assign(value=values).to_csv(folder / "metrics.csv", index=False)
    confusion.to_csv(folder / "upos_confusion.csv", index=False)


def summary(metrics: pd.DataFrame) -> str:
    """The main numbers of each tool, in total, as a table for the terminal."""
    total = metrics[metrics["level"] == "total"]
    columns = {}
    for name, (task, reference, metric) in SUMMARY.items():
        chosen = total[(total["task"] == task) & (total["reference"] == reference)
                       & (total["metric"] == metric)]
        columns[name] = chosen.set_index("tool")["value"]
    table = pd.DataFrame(columns).reindex([t for t in TOOLS if t in set(metrics["tool"])])
    return table.astype(float).round(DIGITS).to_string(na_rep="—")


def main() -> int:
    test_set, results = read_jsonl(TEST_SET), load_results()
    metrics, confusion = compute(test_set, results, load_llm_logs())
    write(metrics, confusion)
    tools = ", ".join(t for t in TOOLS if t in set(results["tool"]))
    print(f"Herramientas: {tools}")
    print(summary(metrics))
    print("\nEscrito: results/metrics.csv y results/upos_confusion.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Computational cost and scalability of each tool (A7).

Measures, on this machine:

- the time per sentence of the parser, spaCy and BETO over the test set,
  and the time to load each model;
- how that time grows with the length of the sentence (scalability), with
  sentences of 10 to 400 words;
- the size of each tool;
- for the LLM, the tokens, the dollars and an estimate of the time per call,
  all read from its logs (no call to the API is made).

Writes results/cost.csv (tool, metric, value, unit), results/scaling.csv
(tool, words, seconds) and results/machine.txt. The times depend on the
machine, so machine.txt says where they were measured.

    uv run python -m experiments.cost
"""

import csv
import json
import math
import platform
import statistics
import time
from collections.abc import Callable, Iterable
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_SET = ROOT / "data" / "test_set.jsonl"
GRAMMAR = ROOT / "grammars" / "es.gram"
LEXICON = ROOT / "spanish" / "lexicon.tsv"
LOGS = ROOT / "logs" / "llm"
RESULTS = ROOT / "results"

REPEATS = 5                           # each time is the median of 5 measurements
LENGTHS = [10, 50, 100, 200, 400]     # words of the long sentences; BETO accepts up to 512 tokens
BASE = "el niño come la manzana"      # the long sentences add "en la casa" to this one
PHRASE = "en la casa"                 # es.gram allows any number of prepositional phrases
# Claude Haiku 5.5, dollars per million tokens, from Anthropic's price table (checked 2026-11-29)
PRICE_INPUT, PRICE_OUTPUT = 0.10, 0.50
LLM_LOGS = {"llm_zero": "zero.jsonl", "llm_few": "few.jsonl"}


# ---------- Timing ----------

def median_seconds(run: Callable[[str], object], sentences: list[str], repeats: int = REPEATS,
                   clock: Callable[[], float] = time.perf_counter) -> list[float]:
    """The median time of run(sentence) for each sentence, over `repeats` passes.

    The passes go over the whole list, not one sentence 5 times in a row, so a
    pause of the machine falls on one measurement of many sentences instead of
    on every measurement of one. The median ignores those pauses; the mean
    would not.
    """
    times: list[list[float]] = [[] for _ in sentences]
    for _ in range(repeats):
        for index, sentence in enumerate(sentences):
            start = clock()
            run(sentence)
            times[index].append(clock() - start)
    return [statistics.median(measured) for measured in times]


def timed(load: Callable[[], object], clock: Callable[[], float] = time.perf_counter):
    """Run load() and return (its result, the seconds it took)."""
    start = clock()
    result = load()
    return result, clock() - start


def long_sentence(words: int) -> str:
    """A sentence of es.gram with at least `words` words, made longer with "en la casa"."""
    base, phrase = BASE.split(), PHRASE.split()
    repeats = max(0, math.ceil((words - len(base)) / len(phrase)))
    return " ".join(base + phrase * repeats)


# ---------- LLM, from its logs ----------

def read_jsonl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def llm_usage(entries: list[dict]) -> dict[str, float]:
    """Calls, tokens and an estimate of the seconds per call, from the log of one mode.

    The log keeps the time of each call, to the second, but not how long it
    took. The calls ran one after another, so the gap between two calls in a
    row is an estimate of the second one: the median of those gaps.
    """
    inputs = [entry["usage"]["input_tokens"] for entry in entries]
    outputs = [entry["usage"]["output_tokens"] for entry in entries]
    dates = sorted(datetime.fromisoformat(entry["date"]) for entry in entries)
    gaps = [(later - earlier).total_seconds() for earlier, later in zip(dates, dates[1:])]
    return {
        "calls": len(entries),
        "input_tokens": sum(inputs),
        "output_tokens": sum(outputs),
        "input_tokens_per_call": statistics.median(inputs),
        "output_tokens_per_call": statistics.median(outputs),
        "seconds_per_call": statistics.median(gaps) if gaps else None,
    }


def dollars(input_tokens: int, output_tokens: int) -> float:
    return (input_tokens * PRICE_INPUT + output_tokens * PRICE_OUTPUT) / 1_000_000


# ---------- Sizes ----------

def folder_megabytes(folder: Path) -> float:
    return sum(path.stat().st_size for path in folder.rglob("*") if path.is_file()) / 1e6


def parser_size() -> dict[str, int]:
    from verifier.grammar import read_grammar

    with open(LEXICON, encoding="utf-8") as file:
        words = sum(1 for line in file if line.strip()) - 1     # minus the header
    return {"productions": len(read_grammar(GRAMMAR).productions), "lexicon_words": words}


# ---------- Measuring each tool ----------

def parser_runner() -> Callable[[str], object]:
    """The parser of P2. A rejected sentence also costs time, so errors are kept."""
    from minicpp.errors import LexicalError, SyntacticError
    from spanish import analyze

    def run(sentence: str) -> None:
        try:
            analyze(sentence)
        except (LexicalError, SyntacticError):
            pass

    return run


def row(tool: str, metric: str, value, unit: str) -> dict:
    return {"tool": tool, "metric": metric, "value": value, "unit": unit}


def measure(sentences: list[str]) -> tuple[list[dict], list[dict]]:
    """Cost rows and scaling rows of the parser, spaCy and BETO."""
    import importlib.util

    from experiments.run_nlp import SPACY_MODEL, extract_hf, load_hf, load_spacy

    nlp, spacy_load = timed(load_spacy)
    (tokenizer, model), hf_load = timed(load_hf)
    runners = {
        "parser": parser_runner(),
        "spacy": lambda sentence: nlp(sentence),
        "hf": lambda sentence: extract_hf(tokenizer, model, sentence),
    }
    spacy_folder = Path(importlib.util.find_spec(SPACY_MODEL).submodule_search_locations[0])
    sizes = parser_size()
    cost = [
        row("parser", "productions", sizes["productions"], "reglas"),
        row("parser", "lexicon_words", sizes["lexicon_words"], "palabras"),
        row("spacy", "load_time", round(spacy_load, 2), "s"),
        row("spacy", "model_size", round(folder_megabytes(spacy_folder), 1), "MB"),
        row("hf", "load_time", round(hf_load, 2), "s"),
        row("hf", "parameters", round(model.num_parameters() / 1e6, 1), "millones"),
        row("hf", "model_size", round(sum(p.numel() * p.element_size()
                                          for p in model.parameters()) / 1e6, 1), "MB"),
    ]
    scaling = []
    long = [long_sentence(words) for words in LENGTHS]
    for tool, run in runners.items():
        per_sentence = median_seconds(run, sentences)
        typical = statistics.median(per_sentence) * 1000
        cost.append(row(tool, "time_per_sentence", round(typical, 3), "ms"))
        cost.append(row(tool, "time_test_set", round(sum(per_sentence), 3), "s"))
        for sentence, seconds in zip(long, median_seconds(run, long)):
            scaling.append({"tool": tool, "words": len(sentence.split()),
                            "seconds": round(seconds, 6)})
    return cost, scaling


def llm_rows(folder: Path = LOGS) -> list[dict]:
    rows = []
    for tool, name in LLM_LOGS.items():
        path = folder / name
        if not path.exists():
            continue
        usage = llm_usage(read_jsonl(path))
        rows += [
            row(tool, "calls", usage["calls"], "llamadas"),
            row(tool, "input_tokens", usage["input_tokens"], "tokens"),
            row(tool, "output_tokens", usage["output_tokens"], "tokens"),
            row(tool, "input_tokens_per_call", usage["input_tokens_per_call"], "tokens"),
            row(tool, "output_tokens_per_call", usage["output_tokens_per_call"], "tokens"),
            row(tool, "dollars", round(dollars(usage["input_tokens"], usage["output_tokens"]), 4),
                "USD"),
            row(tool, "seconds_per_call", usage["seconds_per_call"], "s (estimado)"),
        ]
    return rows


# ---------- Output ----------

def machine() -> str:
    """Where the times were measured: processor, system and Python."""
    processor = platform.processor() or platform.machine()
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        names = [line.split(":", 1)[1].strip() for line in cpuinfo.read_text().splitlines()
                 if line.startswith("model name")]
        processor = names[0] if names else processor
    return (f"Procesador: {processor}\nSistema: {platform.platform()}\n"
            f"Python: {platform.python_version()}\nRepeticiones por medición: {REPEATS} "
            f"(se reporta la mediana)\n")


def write_csv(path: Path, rows: Iterable[dict], fields: list[str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    sentences = [item["sentence"] for item in read_jsonl(TEST_SET)]
    cost, scaling = measure(sentences)
    cost += llm_rows()
    write_csv(RESULTS / "cost.csv", cost, ["tool", "metric", "value", "unit"])
    write_csv(RESULTS / "scaling.csv", scaling, ["tool", "words", "seconds"])
    (RESULTS / "machine.txt").write_text(machine(), encoding="utf-8")
    for line in cost:
        print(f"{line['tool']:9} {line['metric']:23} {line['value']} {line['unit']}")
    print("\nEscrito: results/cost.csv, results/scaling.csv y results/machine.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

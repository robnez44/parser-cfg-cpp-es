"""Runs the NLP tools over the test set (CONTRATO_FASE2.md, section 10).

spaCy with es_core_news_md writes results/spacy.jsonl in the common format of
section 8. The HuggingFace model is added later in the same way.

The work is split in two steps, so the tests never need a model:

1. extract: the model turns a sentence into plain dictionaries, one per token,
   with text, pos, morph, dep and head (the index of the token it depends on).
2. convert: those dictionaries become one line of results. This step is pure
   Python and is the one tests/test_nlp_convert.py checks.

    uv run python -m experiments.run_nlp
"""

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_SET = ROOT / "data" / "test_set.jsonl"
RESULTS = ROOT / "results"

SPACY_MODEL = "es_core_news_md"
NOUNS = {"NOUN", "PROPN"}            # a determiner or adjective agrees with these (decision 1)
VERBS = {"VERB", "AUX"}
AGREEING = {"DET", "ADJ"}
NAMES = {"Gender": "género", "Number": "número"}


# ---------- Step 1: extract (needs the model) ----------

def extract_spacy(nlp, sentence: str) -> list[dict]:
    """The analysis of spaCy as plain dictionaries, one per token."""
    return [{"text": token.text, "pos": token.pos_, "morph": token.morph.to_dict(),
             "dep": token.dep_, "head": token.head.i} for token in nlp(sentence)]


# ---------- Step 2: convert (pure Python) ----------

def without_final_period(tokens: list[dict]) -> list[dict]:
    """The words of the sentence: the set labels them without the final period."""
    if tokens and tokens[-1]["text"] == ".":
        return tokens[:-1]
    return tokens


def head_of(tokens: list[dict], token: dict) -> dict | None:
    """The token this one depends on, or None if it is the root or its head was removed."""
    index = token["head"]
    if 0 <= index < len(tokens) and tokens[index] is not token:
        return tokens[index]
    return None


def clash(word: dict, other: dict, feature: str) -> bool:
    """True only if both words have the feature and the values differ.

    A missing feature is not a disagreement: spaCy did not detect any error
    there (decision 2).
    """
    first, second = word["morph"].get(feature), other["morph"].get(feature)
    return first is not None and second is not None and first != second


def agreement_errors(tokens: list[dict]) -> list[str]:
    """Agreement errors that spaCy's own analysis shows (section 10, task A).

    Each determiner and adjective must agree in gender and number with the noun
    it depends on, and the subject (nsubj) in number with its verb.
    """
    errors = []
    for token in tokens:
        head = head_of(tokens, token)
        if head is None:
            continue
        if token["pos"] in AGREEING and head["pos"] in NOUNS:
            checks = ["Gender", "Number"]
        elif token["dep"] == "nsubj" and head["pos"] in VERBS:
            checks = ["Number"]
        else:
            continue
        for feature in checks:
            if clash(token, head, feature):
                errors.append(f"'{token['text']}' no concuerda en {NAMES[feature]} "
                              f"con '{head['text']}'")
    return errors


def attachment_of(tokens: list[dict]) -> str | None:
    """Where the first prepositional phrase after the verb is attached (task C).

    In the dependencies the preposition (case) hangs from the noun of its
    phrase, and that noun hangs from the word it modifies: "noun" if it is a
    noun, "verb" if it is a verb. The same rule the LLM validator uses.
    """
    verb = next((i for i, token in enumerate(tokens) if token["pos"] in VERBS), None)
    if verb is None:
        return None
    for token in tokens[verb + 1:]:
        if token["pos"] == "ADP" and token["dep"] == "case":
            phrase = head_of(tokens, token)
            modified = head_of(tokens, phrase) if phrase is not None else None
            if modified is None:
                return None
            if modified["pos"] in NOUNS:
                return "noun"
            if modified["pos"] in VERBS:
                return "verb"
            return None
    return None


def convert_spacy(item_id: str, tokens: list[dict]) -> dict:
    """One line of results/spacy.jsonl (section 8).

    The categories are spaCy's own UPOS, without translating them (decision 3).
    spaCy gives dependencies, not a parse tree, so tree is null.
    """
    words = without_final_period(tokens)
    errors = agreement_errors(words)
    return {
        "id": item_id,
        "tool": "spacy",
        "accepted": not errors,
        "upos": [word["pos"] for word in words],
        "attachment": attachment_of(words),
        "tree": None,
        "error": "; ".join(errors) or None,
    }


# ---------- Running ----------

def read_jsonl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def write_jsonl(path: Path, lines: list[dict]) -> None:
    with open(path, "w", encoding="utf-8") as file:
        for line in lines:
            file.write(json.dumps(line, ensure_ascii=False) + "\n")


def run_spacy(test_set: list[dict]) -> list[dict]:
    """Load the model and analyze every sentence. spaCy is imported here, not at the top,
    so the tests can import this module without loading the model."""
    import spacy

    nlp = spacy.load(SPACY_MODEL)
    return [convert_spacy(item["id"], extract_spacy(nlp, item["sentence"]))
            for item in test_set]


def main() -> int:
    test_set = read_jsonl(TEST_SET)
    start = time.perf_counter()
    lines = run_spacy(test_set)
    seconds = time.perf_counter() - start
    write_jsonl(RESULTS / "spacy.jsonl", lines)
    accepted = sum(line["accepted"] for line in lines)
    print(f"spacy: {len(lines)} oraciones, {accepted} aceptadas, {seconds:.1f} s "
          f"(con la carga del modelo) -> results/spacy.jsonl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

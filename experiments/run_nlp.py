"""Runs the NLP tools over the test set (CONTRATO_FASE2.md, section 10).

spaCy with es_core_news_md writes results/spacy.jsonl, and the HuggingFace model
results/hf.jsonl, both in the common format of section 8.

The work is split in two steps, so the tests never need a model:

1. extract: the model turns a sentence into plain data. For spaCy, one
   dictionary per token with text, pos, morph, dep and head (the index of the
   token it depends on). For HuggingFace, the predicted label of each piece of
   word and which word each piece belongs to.
2. convert: that data becomes one line of results. This step is pure Python and
   is the one tests/test_nlp_convert.py checks.

    uv run python -m experiments.run_nlp            # both tools
    uv run python -m experiments.run_nlp hf         # only one
"""

import argparse

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_SET = ROOT / "data" / "test_set.jsonl"
RESULTS = ROOT / "results"

SPACY_MODEL = "es_core_news_md"
HF_MODEL = "mrm8488/bert-spanish-cased-finetuned-pos-16-tags"
# The HF model uses the UD v1 name of the coordinating conjunction. UD v2 renamed it
# CCONJ, the name of the test set. Only the name changes, not the category.
HF_RENAMES = {"CONJ": "CCONJ"}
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


# ---------- HuggingFace ----------

def words_of(sentence: str) -> list[str]:
    """The words of a test set sentence, without the final period.

    The model gets these words already split, so its labels line up with the
    words of the set by construction.
    """
    return sentence.rstrip(".").split()


def first_piece_labels(word_ids: list[int | None], label_ids: list[int],
                       id2label: dict[int, str]) -> list[str]:
    """One label per word: the label of the first piece of each word.

    The tokenizer cuts some words into pieces ("rápidamente" can become
    "rápida" + "##mente") and adds special tokens with no word ([CLS], [SEP]),
    whose word id is None. Taking the first piece is the usual way to get back
    to one label per word.
    """
    labels, seen = [], set()
    for word_id, label_id in zip(word_ids, label_ids):
        if word_id is not None and word_id not in seen:
            seen.add(word_id)
            labels.append(id2label[label_id])
    return labels


def convert_hf(item_id: str, labels: list[str]) -> dict:
    """One line of results/hf.jsonl. The model only labels categories, so it takes part
    in task B only: accepted and attachment are null (section 10)."""
    return {
        "id": item_id,
        "tool": "hf",
        "accepted": None,
        "upos": [HF_RENAMES.get(label, label) for label in labels],
        "attachment": None,
        "tree": None,
        "error": None,
    }


def extract_hf(tokenizer, model, sentence: str) -> list[str]:
    """The label of each word of the sentence, predicted by the model."""
    import torch

    encoded = tokenizer(words_of(sentence), is_split_into_words=True, return_tensors="pt")
    with torch.no_grad():
        label_ids = model(**encoded).logits.argmax(dim=-1)[0].tolist()
    return first_piece_labels(encoded.word_ids(), label_ids, model.config.id2label)


# ---------- Running ----------

def read_jsonl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def write_jsonl(path: Path, lines: list[dict]) -> None:
    with open(path, "w", encoding="utf-8") as file:
        for line in lines:
            file.write(json.dumps(line, ensure_ascii=False) + "\n")


def load_spacy():
    """spaCy and transformers are imported inside the functions, not at the top, so
    the tests can import this module without loading any model."""
    import spacy

    return spacy.load(SPACY_MODEL)


def load_hf():
    from transformers import AutoModelForTokenClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(HF_MODEL)
    model = AutoModelForTokenClassification.from_pretrained(HF_MODEL).eval()
    return tokenizer, model


def run_spacy(test_set: list[dict], nlp) -> list[dict]:
    return [convert_spacy(item["id"], extract_spacy(nlp, item["sentence"]))
            for item in test_set]


def run_hf(test_set: list[dict], loaded) -> list[dict]:
    tokenizer, model = loaded
    return [convert_hf(item["id"], extract_hf(tokenizer, model, item["sentence"]))
            for item in test_set]


TOOLS = {"spacy": (load_spacy, run_spacy), "hf": (load_hf, run_hf)}


def chosen_tools(argv: list[str] | None = None) -> list[str]:
    """The tools named in the command line, or all of them if none is named.

    The default goes after parsing: argparse checks a list default against the
    choices as a whole and rejects it.
    """
    parser = argparse.ArgumentParser(description="Corre spaCy y HuggingFace sobre el set.")
    parser.add_argument("tools", nargs="*", choices=list(TOOLS),
                        help="herramientas a correr (por defecto, las dos)")
    return parser.parse_args(argv).tools or list(TOOLS)


def main(argv: list[str] | None = None) -> int:
    test_set = read_jsonl(TEST_SET)
    for tool in chosen_tools(argv):
        load, run = TOOLS[tool]
        start = time.perf_counter()
        loaded = load()
        loading = time.perf_counter() - start
        start = time.perf_counter()
        lines = run(test_set, loaded)
        analyzing = time.perf_counter() - start
        write_jsonl(RESULTS / f"{tool}.jsonl", lines)
        print(f"{tool}: {len(lines)} oraciones en {analyzing:.2f} s "
              f"(más {loading:.1f} s de carga del modelo) -> results/{tool}.jsonl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

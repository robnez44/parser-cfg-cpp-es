"""Tests for the conversion step of experiments/run_nlp.py.

The token dictionaries are written by hand, so no model is loaded or downloaded.
head is the index of the token each one depends on; the root points to itself.
"""

import pytest

from experiments.run_nlp import (agreement_errors, attachment_of, chosen_tools, clash,
                                 convert_hf, convert_spacy, first_piece_labels,
                                 without_final_period, words_of)


def tok(text: str, pos: str, dep: str, head: int, **morph) -> dict:
    return {"text": text, "pos": pos, "morph": morph, "dep": dep, "head": head}


# el niño come una manzana .
GOOD = [
    tok("el", "DET", "det", 1, Gender="Masc", Number="Sing"),
    tok("niño", "NOUN", "nsubj", 2, Gender="Masc", Number="Sing"),
    tok("come", "VERB", "ROOT", 2, Number="Sing"),
    tok("una", "DET", "det", 4, Gender="Fem", Number="Sing"),
    tok("manzana", "NOUN", "obj", 2, Gender="Fem", Number="Sing"),
    tok(".", "PUNCT", "punct", 2),
]


def leyo_la_carta(phrase_head: int) -> list[dict]:
    """la maestra leyó la carta en la escuela, with "escuela" hanging from phrase_head."""
    return [
        tok("la", "DET", "det", 1, Gender="Fem", Number="Sing"),
        tok("maestra", "NOUN", "nsubj", 2, Gender="Fem", Number="Sing"),
        tok("leyó", "VERB", "ROOT", 2, Number="Sing"),
        tok("la", "DET", "det", 4, Gender="Fem", Number="Sing"),
        tok("carta", "NOUN", "obj", 2, Gender="Fem", Number="Sing"),
        tok("en", "ADP", "case", 7),
        tok("la", "DET", "det", 7, Gender="Fem", Number="Sing"),
        tok("escuela", "NOUN", "obl" if phrase_head == 2 else "nmod", phrase_head,
            Gender="Fem", Number="Sing"),
    ]


# ---------- without_final_period ----------
def test_without_final_period_drops_only_the_period():
    assert [t["text"] for t in without_final_period(GOOD)] == ["el", "niño", "come", "una",
                                                              "manzana"]
    assert without_final_period(GOOD[:5]) == GOOD[:5]


# ---------- clash ----------
@pytest.mark.parametrize("first, second, result", [
    ({"Number": "Plur"}, {"Number": "Sing"}, True),
    ({"Number": "Sing"}, {"Number": "Sing"}, False),
    ({"Number": "Plur"}, {}, False),
])
def test_clash_needs_both_values(first, second, result):
    assert clash({"morph": first}, {"morph": second}, "Number") is result


# ---------- agreement_errors ----------
def test_agreement_errors_accepts_a_correct_sentence():
    assert agreement_errors(without_final_period(GOOD)) == []


def test_agreement_errors_determiner_and_noun_gender():
    tokens = [tok("la", "DET", "det", 1, Gender="Fem", Number="Sing"),
              tok("niño", "NOUN", "nsubj", 2, Gender="Masc", Number="Sing"),
              tok("come", "VERB", "ROOT", 2, Number="Sing")]
    assert agreement_errors(tokens) == ["'la' no concuerda en género con 'niño'"]


def test_agreement_errors_adjective_and_noun_number():
    tokens = [tok("el", "DET", "det", 1, Gender="Masc", Number="Sing"),
              tok("perro", "NOUN", "nsubj", 3, Gender="Masc", Number="Sing"),
              tok("negros", "ADJ", "amod", 1, Gender="Masc", Number="Plur"),
              tok("duerme", "VERB", "ROOT", 3, Number="Sing")]
    assert agreement_errors(tokens) == ["'negros' no concuerda en número con 'perro'"]


def test_agreement_errors_subject_and_verb_number():
    tokens = [tok("el", "DET", "det", 1, Gender="Masc", Number="Sing"),
              tok("niño", "NOUN", "nsubj", 2, Gender="Masc", Number="Sing"),
              tok("comen", "VERB", "ROOT", 2, Number="Plur")]
    assert agreement_errors(tokens) == ["'niño' no concuerda en número con 'comen'"]


def test_agreement_errors_checks_a_proper_noun_too():
    # decision 1: a PROPN counts as a noun
    tokens = [tok("los", "DET", "det", 1, Gender="Masc", Number="Plur"),
              tok("perro", "PROPN", "nsubj", 2, Number="Sing"),
              tok("duerme", "VERB", "ROOT", 2, Number="Sing")]
    assert agreement_errors(tokens) == ["'los' no concuerda en número con 'perro'"]


def test_agreement_errors_ignores_a_missing_feature():
    # decision 2: what spaCy really gave for "los perro duerme": perro without features
    tokens = [tok("los", "DET", "det", 1, Gender="Masc", Number="Plur"),
              tok("perro", "PROPN", "nsubj", 2),
              tok("duerme", "VERB", "ROOT", 2, Number="Sing")]
    assert agreement_errors(tokens) == []


def test_agreement_errors_subject_of_a_word_that_is_not_a_verb():
    # spaCy tagged "come" as NOUN in "el niño la come": there is no verb to agree with
    tokens = [tok("el", "DET", "det", 1, Gender="Masc", Number="Sing"),
              tok("niño", "NOUN", "nsubj", 3, Gender="Masc", Number="Sing"),
              tok("la", "PRON", "obj", 3, Number="Sing"),
              tok("come", "NOUN", "ROOT", 3, Gender="Masc", Number="Sing")]
    assert agreement_errors(tokens) == []


# ---------- attachment_of ----------
def test_attachment_of_a_phrase_that_hangs_from_the_verb():
    assert attachment_of(leyo_la_carta(phrase_head=2)) == "verb"


def test_attachment_of_a_phrase_that_hangs_from_the_noun():
    assert attachment_of(leyo_la_carta(phrase_head=4)) == "noun"


def test_attachment_of_a_sentence_without_prepositional_phrase():
    assert attachment_of(without_final_period(GOOD)) is None


def test_attachment_of_a_sentence_without_verb():
    assert attachment_of([tok("el", "DET", "det", 1), tok("perro", "NOUN", "ROOT", 1)]) is None


# ---------- convert_spacy ----------
def test_convert_spacy_writes_the_common_format():
    assert convert_spacy("L1-02", GOOD) == {
        "id": "L1-02", "tool": "spacy", "accepted": True,
        "upos": ["DET", "NOUN", "VERB", "DET", "NOUN"],
        "attachment": None, "tree": None, "error": None,
    }


def test_convert_spacy_rejects_with_the_reason():
    tokens = [tok("la", "DET", "det", 1, Gender="Fem", Number="Sing"),
              tok("niño", "NOUN", "nsubj", 2, Gender="Masc", Number="Sing"),
              tok("come", "VERB", "ROOT", 2, Number="Sing")]
    line = convert_spacy("L2-15", tokens)
    assert line["accepted"] is False
    assert line["error"] == "'la' no concuerda en género con 'niño'"


def test_convert_spacy_keeps_the_categories_of_spacy():
    # decision 3: PROPN stays PROPN, so it counts as an error against NOUN in task B
    tokens = [tok("los", "DET", "det", 1, Number="Plur"), tok("perro", "PROPN", "nsubj", 2),
              tok("duerme", "VERB", "ROOT", 2, Number="Sing")]
    assert convert_spacy("L2-16", tokens)["upos"] == ["DET", "PROPN", "VERB"]


# ---------- HuggingFace ----------
def test_words_of_splits_without_the_final_period():
    assert words_of("el perro duerme.") == ["el", "perro", "duerme"]
    assert words_of("el perro duerme") == ["el", "perro", "duerme"]


def test_first_piece_labels_keeps_one_label_per_word():
    # [CLS] el niño corre rápida ##mente [SEP]: "rápidamente" is cut in two pieces
    word_ids = [None, 0, 1, 2, 3, 3, None]
    label_ids = [0, 6, 7, 15, 3, 1, 0]
    id2label = {0: "O", 1: "ADJ", 3: "ADV", 6: "DET", 7: "NOUN", 15: "VERB"}
    assert first_piece_labels(word_ids, label_ids, id2label) == ["DET", "NOUN", "VERB", "ADV"]


def test_convert_hf_takes_part_only_in_task_b():
    line = convert_hf("L3-02", ["DET", "NOUN", "CONJ", "DET", "NOUN", "VERB"])
    assert line == {
        "id": "L3-02", "tool": "hf", "accepted": None,
        "upos": ["DET", "NOUN", "CCONJ", "DET", "NOUN", "VERB"],
        "attachment": None, "tree": None, "error": None,
    }


def test_convert_hf_renames_only_conj():
    assert convert_hf("X", ["PROPN", "AUX", "CONJ"])["upos"] == ["PROPN", "AUX", "CCONJ"]


# ---------- Command line ----------
@pytest.mark.parametrize("argv, tools", [([], ["spacy", "hf"]), (["hf"], ["hf"]),
                                         (["spacy", "hf"], ["spacy", "hf"])])
def test_chosen_tools_defaults_to_both(argv, tools):
    assert chosen_tools(argv) == tools


def test_chosen_tools_rejects_an_unknown_tool():
    with pytest.raises(SystemExit):
        chosen_tools(["nltk"])

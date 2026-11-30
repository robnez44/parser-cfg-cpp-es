"""Tests for experiments/cost.py, without loading any model or calling the API."""

import pytest

from experiments.cost import dollars, llm_usage, long_sentence, median_seconds, timed
from spanish import analyze


def fake_clock(ticks):
    """A clock that returns the given times in order, so durations are known."""
    values = iter(ticks)
    return lambda: next(values)


# ---------- Timing ----------
def test_median_seconds_ignores_one_slow_measurement():
    # two sentences, 3 passes; each pass measures A then B. B is slow once (9 s).
    clock = fake_clock([0, 1, 1, 2,      # pass 1: A 1 s, B 1 s
                        2, 3, 3, 12,     # pass 2: A 1 s, B 9 s
                        12, 13, 13, 14])  # pass 3: A 1 s, B 1 s
    assert median_seconds(lambda sentence: None, ["A", "B"], repeats=3, clock=clock) == [1, 1]


def test_median_seconds_runs_every_sentence_in_each_pass():
    seen = []
    median_seconds(seen.append, ["A", "B"], repeats=2, clock=fake_clock(range(100)))
    assert seen == ["A", "B", "A", "B"]


def test_timed_returns_the_result_and_the_seconds():
    assert timed(lambda: "modelo", clock=fake_clock([10, 12.5])) == ("modelo", 2.5)


@pytest.mark.parametrize("words, length", [(10, 11), (50, 50), (400, 401), (3, 5)])
def test_long_sentence_has_at_least_the_words_asked(words, length):
    assert len(long_sentence(words).split()) == length


def test_long_sentence_is_accepted_by_the_grammar():
    analyze(long_sentence(100))          # raises if the parser rejects it


# ---------- LLM ----------
def entry(date: str, inputs: int, outputs: int) -> dict:
    return {"date": date, "usage": {"input_tokens": inputs, "output_tokens": outputs}}


def test_llm_usage_adds_tokens_and_estimates_seconds_per_call():
    entries = [entry("2026-11-27T17:00:00+00:00", 1000, 100),
               entry("2026-11-27T17:00:03+00:00", 2000, 300),
               entry("2026-11-27T17:00:07+00:00", 3000, 200)]
    assert llm_usage(entries) == {
        "calls": 3, "input_tokens": 6000, "output_tokens": 600,
        "input_tokens_per_call": 2000, "output_tokens_per_call": 200,
        "seconds_per_call": 3.5,          # gaps of 3 s and 4 s
    }


def test_llm_usage_of_one_call_has_no_time_estimate():
    assert llm_usage([entry("2026-11-27T17:00:00+00:00", 10, 5)])["seconds_per_call"] is None


def test_dollars_uses_the_input_and_output_prices():
    # 1 million input tokens at $0.10 and 1 million output tokens at $0.50
    assert dollars(1_000_000, 1_000_000) == pytest.approx(0.60)

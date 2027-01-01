# Copyright (c) 2027 Daniil Bezmelnitsev. All rights reserved.
# Provided to dubdub for evaluation only. See LICENSE.
"""The creator's numeric memory: how likely each persona is to solve a word.

A word is described by three features the creator controls:
  match  - is the word's topic one this persona reads in full? (1/0)
  vis    - is the answer in the headline (H) or only in the article body (B)?
  level  - how hard the clue is, 1 (direct) to 3 (needs a detail), set by the creator.

Each of the 2*2*3 = 12 cells keeps a Beta(solved+1, missed+1) count. It starts at
p = 0.5 everywhere: the first creator knows nothing. After each round it counts
what actually happened. Words a persona never reached because it gave up are
skipped (censored), so giving up does not teach the model that a word was hard.
"""
from __future__ import annotations

PERSONAS = {
    "sports_fan": ("sports", 3),
    "entertainment_fan": ("entertainment", 4),
    "current_affairs_fan": ("current_affairs", 6),
}
TARGET = (5, 6)


def cell(persona: str, word: dict) -> str:
    match = int(word["topic"] == PERSONAS[persona][0])
    return f"{match}|{word['vis']}|{word['level']}"


def empty_model() -> dict:
    return {f"{m}|{v}|{l}": [1.0, 1.0] for m in (0, 1) for v in "HB" for l in (1, 2, 3)}


def p_solve(model: dict, persona: str, word: dict) -> float:
    a, b = model[cell(persona, word)]
    return a / (a + b)


def expected(model: dict, words: list[dict]) -> dict[str, float]:
    return {p: sum(p_solve(model, p, w) for w in words) for p in PERSONAS}


def update(model: dict, words: list[dict], plays: list[dict]) -> dict:
    """Returns a new model with this round's evidence added."""
    new = {k: list(v) for k, v in model.items()}
    by_id = {w["id"]: w for w in words}
    for play in plays:
        persona = play["persona"]
        tried = {a["word"]: a["guess"] for a in play["attempts"]}
        for wid, w in by_id.items():
            if wid not in tried and play["gave_up"]:
                continue  # never reached: no evidence either way
            solved = tried.get(wid, "") == w["answer"]
            new[cell(persona, w)][0 if solved else 1] += 1
    return new


def describe_shift(old: dict, new: dict, min_delta: float = 0.08) -> list[str]:
    names = {"1": "own topic", "0": "other topic"}
    out = []
    for k in new:
        po, pn = old[k][0] / sum(old[k]), new[k][0] / sum(new[k])
        if abs(pn - po) >= min_delta:
            m, v, l = k.split("|")
            where = "headline" if v == "H" else "body only"
            n = int(sum(new[k]) - 2)
            out.append(f"p(solve | {names[m]}, answer in {where}, clue level {l}) {po:.2f} -> {pn:.2f} (n={n})")
    return out

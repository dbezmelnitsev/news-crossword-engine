# Copyright (c) 2027 Daniil Bezmelnitsev. All rights reserved.
# Provided to dubdub for evaluation only. See LICENSE.
"""The player agent. Fixed: no memory, no learning, never sees the answers.

How one persona plays a puzzle, the way a person with a pencil would:
  pass 1  read all clues, write in the ones it feels sure about, most confident first;
          if two guesses clash in the grid, the less confident one is erased;
  pass 2  go back to the blanks, now with the letters it pencilled in from crossings
          (its own letters, which may be wrong), and try again.
Attempts are recorded in that order. A wrong or empty answer is a miss; after
N misses in a row the persona gives up and the rest is never attempted.

What the persona knows: full text of today's articles on its topics, and only the
headlines of everything else. Plus general knowledge, like a real person.
"""
from __future__ import annotations

import json
import re

from .llm import chat_json
from .model import PERSONAS

LABEL = {
    "sports_fan": "a sports fan who follows cricket, football and other sports",
    "entertainment_fan": "an entertainment fan who follows films, music and celebrities",
    "current_affairs_fan": "a current affairs fan who follows politics, business and tech",
}

SYSTEM = """You are {label}, solving today's news crossword in the evening.
Today you read the articles below in full and only skimmed the headlines of the rest.
You may use your general knowledge, but about today's events you know only what is in
your reading below. You cannot look anything up.

Answer like a real solver: write an answer only if you actually think you know it.
If you have no real idea, leave the guess empty. Answers are single words, letters only,
and must have exactly the number of letters shown.

Reply with JSON only: {{"answers": [{{"id": "...", "guess": "...", "confidence": 0-100}}]}}

YOUR READING FOR TODAY
{reading}"""


def reading(articles: list[dict], topic: str) -> str:
    full = [a for a in articles if a["topic"] == topic]
    rest = [a for a in articles if a["topic"] != topic]
    parts = ["ARTICLES YOU READ IN FULL:"]
    for a in full:
        parts.append(f"\n### {a['title']}\n{a['trail']}\n{a['body']}")
    parts.append("\nHEADLINES YOU SKIMMED (you did not read these articles):")
    parts += [f"- {a['title']}" for a in rest]
    return "\n".join(parts)


def _letters(s) -> str:
    return re.sub(r"[^A-Z]", "", str(s or "").upper())


def _cells(w: dict) -> list[tuple[int, int]]:
    dr, dc = (0, 1) if w["direction"] == "across" else (1, 0)
    return [(w["row"] + dr * i, w["col"] + dc * i) for i in range(len(w["answer"]))]


def play(puzzle: dict, articles: list[dict], persona: str, llm=chat_json) -> dict:
    topic, limit = PERSONAS[persona]
    system = SYSTEM.format(label=LABEL[persona], reading=reading(articles, topic))
    words = {w["id"]: w for w in puzzle["words"]}
    clue_lines = "\n".join(f'{i}: {w["clue"]} ({len(w["answer"])} letters)' for i, w in words.items())
    r1 = llm(system, f"Clues:\n{clue_lines}\n\nGive an entry for every id.", role="player", temperature=0)
    guesses = {}
    for a in r1.get("answers", []):
        g, wid = _letters(a.get("guess")), str(a.get("id", "")).strip().upper()
        if wid in words and g and len(g) == len(words[wid]["answer"]):
            guesses[wid] = (g, float(a.get("confidence") or 0))

    pencil: dict[tuple[int, int], str] = {}
    attempts, later = [], []
    for wid, (g, conf) in sorted(guesses.items(), key=lambda kv: -kv[1][1]):
        cells = _cells(words[wid])
        if any(pencil.get(c, ch) != ch for c, ch in zip(cells, g)):
            later.append(wid)  # clashes with a surer answer: erase, retry in pass 2
            continue
        pencil.update(zip(cells, g))
        attempts.append({"word": wid, "guess": g})
    later += [wid for wid in words if wid not in guesses]

    if later:
        lines = []
        for wid in later:
            pat = "".join(pencil.get(c, "_") for c in _cells(words[wid]))
            lines.append(f'{wid}: {words[wid]["clue"]} ({len(pat)} letters) pattern {pat}')
        r2 = llm(system, "You filled some of the grid. These clues are still blank. The pattern shows the "
                         "letters you already pencilled in from crossing answers (_ is unknown).\n"
                         + "\n".join(lines) + "\n\nGive an entry for every id; the guess must fit the pattern.",
                 role="player", temperature=0)
        got = {}
        for a in r2.get("answers", []):
            wid = str(a.get("id", "")).strip().upper()
            if wid not in later:
                continue
            g = _letters(a.get("guess"))
            pat = [pencil.get(c) for c in _cells(words[wid])]
            if len(g) != len(pat) or any(p and p != ch for p, ch in zip(pat, g)):
                g = ""
            got[wid] = (g, float(a.get("confidence") or 0))
        order = sorted(later, key=lambda w: (got.get(w, ("", 0))[0] == "", -got.get(w, ("", 0))[1]))
        attempts += [{"word": w, "guess": got.get(w, ("", 0))[0]} for w in order]

    return score_attempts(puzzle, persona, attempts, limit)


def score_attempts(puzzle: dict, persona: str, attempts: list[dict], limit: int) -> dict:
    """Apply the give-up rule: stop right after `limit` misses in a row."""
    answer = {w["id"]: w["answer"] for w in puzzle["words"]}
    kept, streak, solved = [], 0, 0
    for a in attempts:
        if streak >= limit:
            break
        kept.append(a)
        if a["guess"] == answer[a["word"]]:
            solved += 1
            streak = 0
        else:
            streak += 1
    return {"persona": persona, "attempts": kept, "gave_up": streak >= limit, "words_solved": solved}

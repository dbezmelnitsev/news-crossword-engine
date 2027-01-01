# Copyright (c) 2027 Daniil Bezmelnitsev. All rights reserved.
# Provided to dubdub for evaluation only. See LICENSE.
"""The creator agent: news -> candidate words -> 9x9 puzzle, and learning between rounds.

  1. LLM proposes ~30 answers with clues, each tied to one article, following the
     creator's current policy (topic mix, lessons learned so far).
  2. Code checks every candidate: single word A-Z, 3-9 letters, literally present in
     that article's text, clue does not contain the answer. Code also decides whether
     the answer is visible in the headline, instead of trusting the model.
  3. grid.find_layouts() builds thousands of valid 8-word layouts.
  4. Each layout is scored with the numeric model: expected words solved per persona
     should land in the 5-6 band for all three. The best layout becomes the puzzle.

Learning after a round (learn()):
  a) numeric: model.update() counts who solved what, by word features;
  b) verbal: the LLM reads the play log and rewrites its own policy and lessons,
     which go into the next round's generation prompt. Code bounds what it may change.
"""
from __future__ import annotations

import copy
import json
import re
import unicodedata

from . import grid, model
from .llm import chat_json

TOPICS = ("sports", "entertainment", "current_affairs", "other")

INITIAL_STATE = {
    "version": 0,
    "policy": {
        "topic_mix": {"sports": 2, "entertainment": 2, "current_affairs": 2, "other": 2},
        "lessons": [],
        "generation_notes": "",
    },
    "model": model.empty_model(),
}

GEN_SYSTEM = """You write clues for a daily news crossword. All answers and clues must come from today's
articles listed below. Each article has an id, a topic, a headline and its text.

Propose {n} candidate answers. Rules:
- an answer is ONE word exactly as it appears in that article's headline or text
  (a surname, a place, a team, a title word, a noun), 3 to 9 letters, no spaces;
- prefer words a solver can recall from the story: names, places, key nouns; avoid dull words
  like SAID, YEAR, PEOPLE;
- the clue is a short crossword clue (max 14 words) about the story, true to the article,
  and must not contain the answer or an obvious form of it;
- rate the clue: level 1 = direct, the headline fact points to it; level 2 = needs the gist
  of the story; level 3 = needs a detail that is only in the article body;
- mix of topics to aim for across the candidates (proportions): {mix};
- give each candidate 2 clue versions when you can: one at level 1 and one at level 2 or 3.

{policy}

Reply with JSON only:
{{"candidates": [{{"answer": "...", "article_id": "...", "clues": [{{"clue": "...", "level": 1}}]}}]}}"""

REFLECT_SYSTEM = """You are the creator of a daily news crossword and you improve yourself between rounds.
Three solver personas played your puzzle. The goal: every persona solves 5 or 6 of the 8 words.
Fewer means too hard for them, more means too easy.

Each persona reads full articles only on its own topic and just headlines for everything else:
sports_fan (gives up after 3 misses in a row), entertainment_fan (4), current_affairs_fan (6).
Each solver picks its own order (surest answers first), so you cannot control the order of clues;
you control only which words go in and how hard each clue is.

You get your current policy, the per-word results with each persona's guesses, and what your
numeric model learned. Work out what to change in HOW YOU PICK WORDS AND WRITE CLUES.
Be concrete and general (lessons must apply to any future day's news, not to today's stories).

Reply with JSON only:
{{"diagnosis": "2-3 sentences",
  "topic_mix": {{"sports": n, "entertainment": n, "current_affairs": n, "other": n}},
  "lessons": ["up to 8 short rules for writing candidates, replacing the old list"],
  "generation_notes": "max 3 sentences of extra guidance for the next puzzle",
  "changes": ["what you changed and why, one line each"]}}"""


def _norm_tokens(text: str) -> set[str]:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().upper()
    return set(re.sub(r"[^A-Z]+", " ", t.replace("'", "")).split())


def _policy_text(policy: dict) -> str:
    parts = []
    if policy["lessons"]:
        parts.append("Lessons from earlier puzzles (follow them):\n" + "\n".join(f"- {l}" for l in policy["lessons"]))
    if policy["generation_notes"]:
        parts.append("Notes: " + policy["generation_notes"])
    return "\n".join(parts)


def _articles_text(articles: list[dict]) -> str:
    return "\n\n".join(f"[{a['id']}] topic={a['topic']}\nHEADLINE: {a['title']}\n{a['trail']}\n{a['body']}"
                       for a in articles)


def candidates(articles: list[dict], state: dict, llm=chat_json, n: int = 30) -> list[dict]:
    by_id = {a["id"]: a for a in articles}
    mix = ", ".join(f"{k} {v}/8" for k, v in state["policy"]["topic_mix"].items())
    system = GEN_SYSTEM.format(n=n, mix=mix, policy=_policy_text(state["policy"]))
    out, seen, rejected = [], set(), []
    for attempt in range(2):
        resp = llm(system, "TODAY'S ARTICLES\n\n" + _articles_text(articles), role="creator", temperature=0.7)
        for c in resp.get("candidates", []):
            ans = re.sub(r"[^A-Z]", "", str(c.get("answer", "")).upper())
            art = by_id.get(str(c.get("article_id", "")).strip())
            if not art or not (3 <= len(ans) <= 9) or ans in seen or " " in str(c.get("answer", "")).strip():
                rejected.append(f"{c.get('answer')}: bad shape or unknown article")
                continue
            if ans not in _norm_tokens(art["title"] + " " + art["trail"] + " " + art["body"]):
                rejected.append(f"{ans}: not in the article text")
                continue
            vis = "H" if ans in _norm_tokens(art["title"]) else "B"
            for cl in c.get("clues") or []:
                clue = re.sub(r"\s+", " ", str(cl.get("clue", ""))).strip()
                if not clue or ans.lower() in re.sub(r"[^a-z]", "", clue.lower()):
                    continue
                level = min(3, max(1, int(cl.get("level") or 2)))
                out.append({"answer": ans, "clue": clue, "level": level, "vis": vis, "topic": art["topic"],
                            "article": art["id"]})
            seen.add(ans)
        if len(seen) >= 16:
            break
    return out, rejected


def score_layout(words: list[dict], state: dict) -> tuple[float, dict]:
    exp = model.expected(state["model"], words)
    lo, hi = model.TARGET
    pen = sum(max(0, lo + 0.3 - e) ** 2 + max(0, e - hi + 0.3) ** 2 for e in exp.values())
    mix = state["policy"]["topic_mix"]
    counts = {t: sum(w["topic"] == t for w in words) for t in TOPICS}
    pen += 0.15 * sum((counts[t] - mix.get(t, 0)) ** 2 for t in TOPICS)
    per_article = {}
    for w in words:
        per_article[w["article"]] = per_article.get(w["article"], 0) + 1
    pen += 0.5 * sum(max(0, k - 2) for k in per_article.values())
    pen -= 0.02 * sum(len(w["answer"]) for w in words)  # longer words are more fun, tiny tie-breaker
    return -pen, exp


def build_puzzle(articles: list[dict], cands: list[dict], state: dict, puzzle_id: str, day: str,
                 seed: int = 0) -> tuple[dict, dict]:
    by_answer: dict[str, list[dict]] = {}
    for c in cands:
        by_answer.setdefault(c["answer"], []).append(c)
    layouts = grid.find_layouts(list(by_answer), tries=8000, seed=seed)
    if not layouts:
        raise RuntimeError("no valid 8-word layout from the candidates")
    best = None
    for lay in layouts:
        # each answer may have several clue versions: choose the combination greedily per layout
        chosen = []
        for ans, *_ in lay.words:
            chosen.append(by_answer[ans][0])
        score, exp = score_layout(chosen, state)
        for i, (ans, *_) in enumerate(lay.words):
            for alt in by_answer[ans][1:]:
                trial = chosen[:i] + [alt] + chosen[i + 1:]
                s2, e2 = score_layout(trial, state)
                if s2 > score:
                    chosen, score, exp = trial, s2, e2
        if best is None or score > best[0]:
            best = (score, lay, chosen, exp)
    score, lay, chosen, exp = best
    rows = lay.rows()
    info = {c["answer"]: c for c in chosen}
    by_art = {a["id"]: a for a in articles}
    words = []
    for wid, (d, r, c, ans) in grid.runs(rows).items():
        cand = info[ans]
        art = by_art[cand["article"]]
        words.append({"id": wid, "direction": d, "row": r, "col": c, "answer": ans, "clue": cand["clue"],
                      "topic": cand["topic"],
                      "source": {"title": art["title"], "url": art["url"], "published_date": art["published_date"]},
                      # creator's own features, kept for learning; extra keys are allowed by the checker
                      "vis": cand["vis"], "level": cand["level"]})
    puzzle = {"puzzle_id": puzzle_id, "news_date": day, "grid": rows, "words": words, "plays": [],
              "created_by": "crossword-engine (c) 2027 Daniil Bezmelnitsev"}
    meta = {"layouts_considered": len(layouts), "candidates": len(by_answer),
            "expected_solved": {k: round(v, 2) for k, v in exp.items()}, "score": round(score, 3)}
    return puzzle, meta


def _bounded_mix(mix) -> dict:
    try:
        m = {t: max(1, min(4, int(mix.get(t, 2)))) for t in TOPICS}
    except (AttributeError, TypeError, ValueError):
        return None
    while sum(m.values()) > 8:
        t = max(m, key=m.get); m[t] -= 1
    while sum(m.values()) < 8:
        t = min(m, key=m.get); m[t] += 1
    return m


def learn(state: dict, puzzle: dict, plays: list[dict], llm=chat_json) -> tuple[dict, dict]:
    """Returns the next state and a log entry of what changed."""
    new = copy.deepcopy(state)
    new["version"] = state["version"] + 1
    new["model"] = model.update(state["model"], puzzle["words"], plays)
    shifts = model.describe_shift(state["model"], new["model"])

    table = []
    for w in puzzle["words"]:
        row = {"id": w["id"], "answer": w["answer"], "clue": w["clue"], "topic": w["topic"],
               "answer_in_headline": w["vis"] == "H", "clue_level": w["level"], "results": {}}
        for p in plays:
            a = next((x for x in p["attempts"] if x["word"] == w["id"]), None)
            row["results"][p["persona"]] = ("not reached (gave up)" if a is None else
                                            "SOLVED" if a["guess"] == w["answer"] else
                                            f"missed, wrote '{a['guess']}'" if a["guess"] else "missed, left blank")
        table.append(row)
    user = json.dumps({
        "current_policy": state["policy"],
        "solved_per_persona": {p["persona"]: p["words_solved"] for p in plays},
        "gave_up": {p["persona"]: p["gave_up"] for p in plays},
        "words": table,
        "numeric_model_now_believes": {
            k: round(v[0] / sum(v), 2) for k, v in new["model"].items()},
        "numeric_model_key": "own_topic(1/0)|answer in Headline or Body|clue level",
    }, ensure_ascii=False, indent=1)
    resp = llm(REFLECT_SYSTEM, user, role="creator", temperature=0.3)
    changes = [str(c)[:240] for c in (resp.get("changes") or [])][:8]
    mix = _bounded_mix(resp.get("topic_mix") or {})
    if mix:
        new["policy"]["topic_mix"] = mix
    lessons = [str(l).strip()[:220] for l in (resp.get("lessons") or []) if str(l).strip()][:8]
    if lessons:
        new["policy"]["lessons"] = lessons
    new["policy"]["generation_notes"] = str(resp.get("generation_notes") or "")[:600]
    entry = {"diagnosis": str(resp.get("diagnosis") or "")[:600], "policy_changes": changes,
             "topic_mix": {"before": state["policy"]["topic_mix"], "after": new["policy"]["topic_mix"]},
             "lessons_now": new["policy"]["lessons"], "model_shifts": shifts}
    return new, entry


def make_puzzle(articles, state, puzzle_id, day, llm=chat_json, seed=0):
    cands, rejected = candidates(articles, state, llm=llm)
    puzzle, meta = build_puzzle(articles, cands, state, puzzle_id, day, seed=seed)
    meta["rejected_candidates"] = len(rejected)
    return puzzle, meta

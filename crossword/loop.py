# Copyright (c) 2027 Daniil Bezmelnitsev. All rights reserved.
# Provided to dubdub for evaluation only. See LICENSE.
"""Training rounds and the final run. No human steps in between rounds."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from . import creator, model, player
from check_puzzle import check  # the checker dubdub sent, unchanged
from .llm import USAGE, chat_json
from .news import fetch_day

ROOT = Path(__file__).resolve().parent.parent


def _save(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def _public(puzzle: dict) -> dict:
    """The submitted file: the required format, plus creator features (allowed extra keys)."""
    return puzzle


def play_all(puzzle: dict, articles: list[dict], llm) -> list[dict]:
    plays = []
    for persona in model.PERSONAS:
        plays.append(player.play(puzzle, articles, persona, llm=llm))
        print(f"    {persona}: solved {plays[-1]['words_solved']}/8"
              f"{' (gave up)' if plays[-1]['gave_up'] else ''}")
    return plays


def band_distance(solved: dict) -> int:
    lo, hi = model.TARGET
    return sum(max(0, lo - v) + max(0, v - hi) for v in solved.values())


def one_puzzle(day: str, state: dict, puzzle_id: str, out: Path, llm, news_dir: Path, seed: int):
    articles = fetch_day(day, news_dir)
    puzzle, meta = creator.make_puzzle(articles, state, puzzle_id, day, llm=llm, seed=seed)
    print(f"  puzzle {puzzle_id} ({day}): {meta['candidates']} candidates, "
          f"{meta['layouts_considered']} layouts, expected {meta['expected_solved']}")
    puzzle["plays"] = play_all(puzzle, articles, llm)
    errs = check(puzzle)
    if errs:
        raise RuntimeError(f"{puzzle_id} failed check_puzzle: {errs}")
    _save(out, _public(puzzle))
    return puzzle, meta


def train(days: list[str], out_dir: Path, llm=chat_json, news_dir: Path | None = None) -> dict:
    news_dir = news_dir or ROOT / "data" / "news"
    state = copy.deepcopy(creator.INITIAL_STATE)
    _save(out_dir / "state" / "state_0.json", state)
    log = []
    # resume after a crash (e.g. API quota): finished rounds are not redone, nothing is edited by hand
    log_path = out_dir / "improvement_log.json"
    if log_path.exists():
        old = json.loads(log_path.read_text(encoding="utf-8"))
        done = [e for e in old if e["news_date"] == days[e["round"] - 1]] if len(old) <= len(days) else []
        if done and (out_dir / "state" / f"state_{len(done)}.json").exists():
            log = done
            state = json.loads((out_dir / "state" / f"state_{len(done)}.json").read_text(encoding="utf-8"))
            print(f"Resuming after round {len(done)}")
    for i, day in enumerate(days, 1):
        if i <= len(log):
            continue
        print(f"\nROUND {i}/{len(days)}  news of {day}")
        puzzle, meta = one_puzzle(day, state, f"round-{i}", out_dir / "rounds" / f"round-{i}.json",
                                  llm, news_dir, seed=i)
        solved = {p["persona"]: p["words_solved"] for p in puzzle["plays"]}
        state, change = creator.learn(state, puzzle, puzzle["plays"], llm=llm)
        _save(out_dir / "state" / f"state_{i}.json", state)
        log.append({"round": i, "news_date": day, "solved": solved,
                    "in_band": sum(5 <= v <= 6 for v in solved.values()),
                    "distance_from_band": band_distance(solved),
                    "expected_before_play": meta["expected_solved"],
                    "words": [{"id": w["id"], "answer": w["answer"], "topic": w["topic"],
                               "in_headline": w["vis"] == "H", "clue_level": w["level"]} for w in puzzle["words"]],
                    **change})
        print(f"  learned: {change['diagnosis'][:160]}")
        _save(out_dir / "improvement_log.json", log)
        write_log_md(log, out_dir / "improvement_log.md")
    return state


def final(days: list[str], state: dict, out_dir: Path, llm=chat_json, news_dir: Path | None = None,
          baseline: bool = True) -> dict:
    news_dir = news_dir or ROOT / "data" / "news"
    report = {"learned": {}, "baseline": {}}
    runs = [("learned", state, out_dir / "final")]
    if baseline:
        runs.append(("baseline", copy.deepcopy(creator.INITIAL_STATE), out_dir / "baseline"))
    for name, st, folder in runs:
        print(f"\nFINAL RUN with the {name} creator")
        for i, day in enumerate(days, 1):
            pz, _ = one_puzzle(day, st, f"final-{i}", folder / f"final-{i}.json", llm, news_dir, seed=100 + i)
            report[name][day] = {p["persona"]: p["words_solved"] for p in pz["plays"]}
    _save(out_dir / "final_comparison.json", report)
    write_final_md(report, out_dir / "final_comparison.md")
    return report


def write_log_md(log: list[dict], path: Path):
    lines = ["# Improvement log", "",
             "Written by the code after every round. Target: each persona solves 5 or 6 of 8 words.", "",
             "| Round | News date | Sports | Entertainment | Current affairs | Personas in 5-6 | Distance from band |",
             "|---|---|---|---|---|---|---|"]
    for e in log:
        s = e["solved"]
        lines.append(f"| {e['round']} | {e['news_date']} | {s['sports_fan']} | {s['entertainment_fan']} | "
                     f"{s['current_affairs_fan']} | {e['in_band']}/3 | {e['distance_from_band']} |")
    for e in log:
        lines += ["", f"## Round {e['round']} ({e['news_date']})", "",
                  f"Solved: {e['solved']}. The creator expected {e['expected_before_play']} before play.", "",
                  f"Diagnosis: {e['diagnosis']}", "", "What the creator changed:"]
        lines += [f"- {c}" for c in e["policy_changes"]] or ["- nothing"]
        if e["topic_mix"]["before"] != e["topic_mix"]["after"]:
            lines.append(f"- topic mix {e['topic_mix']['before']} -> {e['topic_mix']['after']}")
        lines += ["", "What its numeric model learned:"]
        lines += [f"- {s}" for s in e["model_shifts"]] or ["- no big shifts"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_final_md(report: dict, path: Path):
    lines = ["# Final run: learned creator vs the untrained creator on the same 3 unseen days", "",
             "| Creator | News date | Sports | Entertainment | Current affairs | Personas in 5-6 |",
             "|---|---|---|---|---|---|"]
    for name, days in report.items():
        for day, s in days.items():
            lines.append(f"| {name} | {day} | {s['sports_fan']} | {s['entertainment_fan']} | "
                         f"{s['current_affairs_fan']} | {sum(5 <= v <= 6 for v in s.values())}/3 |")
    for name, days in report.items():
        if days:
            tot = sum(sum(5 <= v <= 6 for v in s.values()) for s in days.values())
            dist = sum(band_distance(s) for s in days.values())
            lines.append(f"\n{name}: {tot}/{3 * len(days)} persona-puzzles in the 5-6 band, total distance {dist}")
    lines.append(f"\nLLM calls in this run: {USAGE['calls']}, tokens in/out: "
                 f"{USAGE['prompt_tokens']}/{USAGE['completion_tokens']}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

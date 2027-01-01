# Crossword engine that learns

A creator agent turns one day's news into a 9x9 crossword with 8 connected words.
A fixed player agent solves it as three personas. After each round the creator reads how
they played and changes itself, with no human in between.

Built by **Daniil Bezmelnitsev** for the dubdub AI Engineer (Intern, Content Engine) assignment.

> © 2027 Daniil Bezmelnitsev. All rights reserved. This code is shared only so dubdub can
> evaluate my application. See [LICENSE](LICENSE). No reuse without my written permission.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: 1_setup.bat does all of this
pip install -r requirements.txt
cp .env.example .env        # add LLM_API_KEY (Gemini, free) and GUARDIAN_API_KEY (free)
python run.py               # 5 training rounds + final run on the 3 days before today
python check_puzzle.py output/final/*.json
```

`python run.py train` runs only the 5 rounds, `python run.py final` only the final run.
Days: `--train-days 2026-12-14,...` and `--final-days ...`. Tests, offline: `python -m pytest -q`.

## What comes out

| File | What it is |
|---|---|
| `output/final/final-{1,2,3}.json` | The 3 submitted puzzles, with how each persona played |
| `output/improvement_log.md` / `.json` | Written by the code: one entry per round, solved words per persona, what the creator changed |
| `output/final_comparison.md` | Learned creator vs the untrained creator on the same 3 unseen days |
| `output/rounds/round-N.json` | The training puzzles |
| `output/state/state_N.json` | The creator's full memory after each round |

## Results of the submitted run

| | Personas in the 5-6 band | Distance from band | Gave up |
|---|---|---|---|
| Learned creator, 29-31 Dec 2026 | 6 / 9 | 3 | 0 times |
| Untrained creator, same days | 4 / 9 | 6 | 3 times |

Training rounds (14-18 Dec) are in [output/improvement_log.md](output/improvement_log.md).
Choices, what was rejected and the honest caveats: [docs/one_pager.md](docs/one_pager.md).
The run used 81 LLM calls on free Gemini models.

## How it works

```
news of day D (Guardian API: sections -> sports / entertainment / current_affairs / other)
   │
   ▼
CREATOR ── LLM proposes ~30 answers + clues (2 clue levels each), guided by its policy and lessons
   │        code rejects anything not literally in the article, not 3-9 letters, or clue leaking the answer
   │        grid.py builds thousands of valid 8-word 9x9 layouts (no LLM, pure search)
   │        each layout is scored by the numeric model: expected solved words per persona -> 5-6
   ▼
PLAYER (fixed, no memory) ── per persona: full articles on its topics, headlines for the rest
   │        pass 1: writes in answers it is sure of, most confident first
   │        pass 2: retries blanks with letters from its own crossing answers
   │        gives up after 3 / 4 / 6 misses in a row
   ▼
LEARN ── numeric: 12-cell solve-rate table (own topic? answer in headline? clue level) updated from plays
         verbal:  LLM reads every guess, rewrites its topic mix, lessons and notes for the next puzzle
```

Why split it like that:
- **The LLM never builds the grid.** Models are unreliable at spatial layout; a search finds valid grids every time.
- **The LLM never decides difficulty alone.** Its sense of "easy" is not the players'. The numeric model
  measures it from real plays, so the improvement can be checked, not just claimed.
- **Grounding is checked by code**, not by asking the model: every answer must appear in its source article.

## Project layout

```
run.py                  one command
crossword/news.py       Guardian fetch, daily article pool, cache in data/news (not committed)
crossword/creator.py    candidates, layout scoring, learning step
crossword/grid.py       9x9 layout search and numbering
crossword/model.py      the numeric difficulty model
crossword/player.py     the fixed player, three personas
crossword/loop.py       rounds, final run, logs
check_puzzle.py         dubdub's checker, unchanged
tests/                  offline tests with a fake LLM and fake news
```

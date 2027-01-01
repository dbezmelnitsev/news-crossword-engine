# Copyright (c) 2027 Daniil Bezmelnitsev. All rights reserved.
# Provided to dubdub for evaluation only. See LICENSE.
"""One command for everything.

  python run.py            5 training rounds, then the final run on 3 unseen days
  python run.py train      only the 5 rounds
  python run.py final      only the final run, using the last trained state

Days can be set with --train-days and --final-days (comma-separated YYYY-MM-DD).
By default the final days are the 3 days before today, so the last one is
"the day before you submit".
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from crossword import loop  # noqa: E402
from crossword.llm import USAGE  # noqa: E402

TRAIN_DAYS = ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"]


class _Tee:
    """Print to the console and to output/run_log.txt at the same time."""
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.f, self.out = open(path, "a", encoding="utf-8"), sys.stdout
    def write(self, s):
        self.out.write(s); self.f.write(s); self.f.flush()
    def flush(self):
        self.out.flush()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", nargs="?", default="all", choices=["all", "train", "final"])
    ap.add_argument("--train-days", default=",".join(TRAIN_DAYS))
    ap.add_argument("--final-days", default="")
    ap.add_argument("--out", default=str(ROOT / "output"))
    ap.add_argument("--no-baseline", action="store_true", help="skip the untrained-creator comparison")
    a = ap.parse_args()
    out = Path(a.out)
    sys.stdout = _Tee(out / "run_log.txt")
    train_days = a.train_days.split(",")
    final_days = a.final_days.split(",") if a.final_days else \
        [(date.today() - timedelta(days=k)).isoformat() for k in (3, 2, 1)]
    if set(train_days) & set(final_days):
        sys.exit("final days must be days the creator has not seen in training")

    if a.what in ("all", "train"):
        state = loop.train(train_days, out)
    else:
        states = sorted((out / "state").glob("state_*.json"), key=lambda p: int(p.stem.split("_")[1]))
        if not states:
            sys.exit("no trained state yet: run `python run.py train` first")
        state = json.loads(states[-1].read_text(encoding="utf-8"))
    if a.what in ("all", "final"):
        loop.final(final_days, state, out, baseline=not a.no_baseline)
    print(f"Models: " + ", ".join(f"{k[6:]}={v}" for k, v in USAGE.items() if k.startswith("model_")))
    print(f"\nDone. LLM calls: {USAGE['calls']}, tokens in/out: {USAGE['prompt_tokens']}/{USAGE['completion_tokens']}")
    print(f"Results are in {out}")


if __name__ == "__main__":
    main()

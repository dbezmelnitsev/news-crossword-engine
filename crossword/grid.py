# Copyright (c) 2027 Daniil Bezmelnitsev. All rights reserved.
# Provided to dubdub for evaluation only. See LICENSE.
"""9x9 grid construction. Pure Python, no LLM.

The LLM is bad at spatial layout, so it never touches the grid. It proposes
answers and clues; this module finds many valid 8-word layouts by randomized
greedy placement, and the creator's scorer picks the best one.

A layout is valid only if every run of 2+ letters in the grid is one of the
placed words (no accidental words), which is exactly what check_puzzle.py checks.
"""
from __future__ import annotations

import random

SIZE = 9


def runs(grid: list[str]) -> dict[str, tuple[str, int, int, str]]:
    """Same numbering as check_puzzle.py: id -> (direction, row, col, word), 1-based."""
    at = lambda r, c: grid[r][c] if 0 <= r < SIZE and 0 <= c < SIZE else "#"
    out, n = {}, 0
    for r in range(SIZE):
        for c in range(SIZE):
            if at(r, c) == "#":
                continue
            starts = []
            for d, dr, dc in (("across", 0, 1), ("down", 1, 0)):
                if at(r - dr, c - dc) == "#" and at(r + dr, c + dc) != "#":
                    w, y, x = "", r, c
                    while at(y, x) != "#":
                        w += at(y, x); y += dr; x += dc
                    starts.append((d, w))
            if starts:
                n += 1
                for d, w in starts:
                    out[f"{n}{d[0].upper()}"] = (d, r + 1, c + 1, w)
    return out


class Layout:
    def __init__(self):
        self.cells: dict[tuple[int, int], str] = {}
        self.dirs: dict[tuple[int, int], set[str]] = {}
        self.words: list[tuple[str, int, int, str]] = []  # (answer, r, c, dir) 0-based

    def copy(self) -> "Layout":
        n = Layout()
        n.cells = dict(self.cells)
        n.dirs = {k: set(v) for k, v in self.dirs.items()}
        n.words = list(self.words)
        return n

    def fits(self, word: str, r: int, c: int, d: str) -> int:
        """-1 if the word can't go here, else the number of crossings."""
        dr, dc = (0, 1) if d == "A" else (1, 0)
        er, ec = r + dr * (len(word) - 1), c + dc * (len(word) - 1)
        if not (0 <= r and 0 <= c and er < SIZE and ec < SIZE):
            return -1
        if (r - dr, c - dc) in self.cells or (er + dr, ec + dc) in self.cells:
            return -1
        cross = 0
        for i, ch in enumerate(word):
            y, x = r + dr * i, c + dc * i
            if (y, x) in self.cells:
                if self.cells[(y, x)] != ch or d in self.dirs[(y, x)]:
                    return -1
                cross += 1
            else:
                # a new letter must not touch anything sideways, or it would form a stray word
                for ny, nx in ((y + dc, x + dr), (y - dc, x - dr)):
                    if (ny, nx) in self.cells:
                        return -1
        return cross

    def place(self, word: str, r: int, c: int, d: str):
        dr, dc = (0, 1) if d == "A" else (1, 0)
        for i, ch in enumerate(word):
            k = (r + dr * i, c + dc * i)
            self.cells[k] = ch
            self.dirs.setdefault(k, set()).add(d)
        self.words.append((word, r, c, d))

    def rows(self) -> list[str]:
        return ["".join(self.cells.get((r, c), "#") for c in range(SIZE)) for r in range(SIZE)]


def _positions(lay: Layout, word: str):
    out = []
    for (y, x), ch in lay.cells.items():
        for i, wc in enumerate(word):
            if wc != ch:
                continue
            for d in ("A", "D"):
                r, c = (y, x - i) if d == "A" else (y - i, x)
                k = lay.fits(word, r, c, d)
                if k > 0:
                    out.append((k, r, c, d))
    return list(set(out))


def find_layouts(answers: list[str], n_words: int = 8, tries: int = 6000, seed: int = 0) -> list[Layout]:
    """Randomized greedy search. Returns distinct valid layouts (by word set)."""
    rng = random.Random(seed)
    answers = list(dict.fromkeys(a for a in answers if 3 <= len(a) <= SIZE))
    found: dict[frozenset, Layout] = {}
    for _ in range(tries):
        order = answers[:]
        rng.shuffle(order)
        lay = Layout()
        first = order[0]
        d = rng.choice("AD")
        r = rng.randrange(SIZE) if d == "A" else rng.randrange(SIZE - len(first) + 1)
        c = rng.randrange(SIZE - len(first) + 1) if d == "A" else rng.randrange(SIZE)
        lay.place(first, r, c, d)
        for w in order[1:]:
            if len(lay.words) >= n_words:
                break
            pos = _positions(lay, w)
            if not pos:
                continue
            best = max(p[0] for p in pos)
            pick = rng.choice([p for p in pos if p[0] == best] if rng.random() < 0.5 else pos)
            lay.place(w, pick[1], pick[2], pick[3])
        if len(lay.words) != n_words:
            continue
        key = frozenset(w[0] for w in lay.words)
        if key in found:
            continue
        rs = runs(lay.rows())
        if sorted(v[3] for v in rs.values()) == sorted(key):
            found[key] = lay
    return list(found.values())

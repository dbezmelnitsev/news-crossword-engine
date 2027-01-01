# Copyright (c) 2027 Daniil Bezmelnitsev. All rights reserved.
# Provided to dubdub for evaluation only. See LICENSE.
"""One day of news from The Guardian Open Platform.

Why the Guardian: it serves the full article text by date and by section, for free,
so 'reads full articles on sport, headlines only for the rest' can be modelled exactly.
Sections map straight onto the four topics of the puzzle format.

The same daily pool is used by the creator and by the player: an article is its
headline plus its first ARTICLE_WORDS words. Articles are cached in data/news/
and are not committed to git (they are the Guardian's content, not mine).
"""
from __future__ import annotations

import html
import json
import os
import re
import time
from pathlib import Path

import requests

API = "https://content.guardianapis.com/search"
SECTIONS = {
    "sports": "sport|football",
    "entertainment": "film|music|tv-and-radio|culture|stage|books|games",
    "current_affairs": "politics|business|technology|world|uk-news|us-news|money",
    "other": "science|environment|lifeandstyle|society|education|travel|food|global-development",
}
PER_TOPIC = 18
ARTICLE_WORDS = 600


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def fetch_day(day: str, cache_dir: Path) -> list[dict]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{day}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    key = os.getenv("GUARDIAN_API_KEY")
    if not key:
        raise RuntimeError("GUARDIAN_API_KEY is missing in .env (free key: open-platform.theguardian.com/access)")
    arts, seen = [], set()
    for topic, sections in SECTIONS.items():
        params = {"section": sections, "from-date": day, "to-date": day, "use-date": "published",
                  "type": "article", "order-by": "newest", "page-size": 50,
                  "show-fields": "trailText,bodyText", "api-key": key}
        for wait in (0, 3, 10, 30):
            time.sleep(wait + 1.1)
            r = requests.get(API, params=params, timeout=40)
            if r.status_code not in (429, 500, 502, 503, 504):
                break
        if r.status_code != 200:
            raise RuntimeError(f"Guardian API answered {r.status_code} for {day}: {r.text[:200]}")
        n = 0
        for x in r.json()["response"]["results"]:
            f = x.get("fields") or {}
            body = _clean(f.get("bodyText"))
            if x["webUrl"] in seen or len(body.split()) < 250 or x["webPublicationDate"][:10] != day:
                continue
            seen.add(x["webUrl"])
            n += 1
            arts.append({
                "id": f"{topic[:2]}{n}", "topic": topic, "section": x.get("sectionName", ""),
                "title": _clean(x["webTitle"]), "url": x["webUrl"], "published_date": day,
                "trail": _clean(f.get("trailText")),
                "body": " ".join(body.split()[:ARTICLE_WORDS]),
            })
            if n >= PER_TOPIC:
                break
    if len(arts) < 20:
        raise RuntimeError(f"only {len(arts)} articles for {day}, check GUARDIAN_API_KEY or the date")
    path.write_text(json.dumps(arts, ensure_ascii=False, indent=1), encoding="utf-8")
    return arts

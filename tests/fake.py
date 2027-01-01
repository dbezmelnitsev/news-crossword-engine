"""Offline stand-ins for the news API and the LLM, so the whole pipeline runs in tests."""
import json, random, re

TOPICS = ["sports", "entertainment", "current_affairs", "other"]
VOCAB = ("ARSENAL WICKET STADIUM TROPHY STRIKER MEDAL ALBUM SINGER TRAILER CINEMA OSCAR "
         "BUDGET SENATE TARIFF MINISTER MARKET ROBOT CLIMATE GLACIER ORBIT PLANET FOREST "
         "RIVER HARBOUR CAPTAIN LEAGUE TENNIS BOXER GUITAR DRAMA COMEDY BALLET ELECTION "
         "REFORM INFLATION STARTUP CHIP OCEAN COMET VACCINE GARDEN").split()

def articles(day, seed=0):
    rng = random.Random(f"{day}{seed}")
    out = []
    for t in TOPICS:
        for i in range(8):
            words = rng.sample(VOCAB, 6)
            out.append({"id": f"{t[:2]}{i+1}", "topic": t, "section": t, "title": f"{words[0].title()} and {words[1].title()} news",
                        "url": f"https://example.com/{day}/{t}/{i}", "published_date": day, "trail": "",
                        "body": " ".join(w.lower() for w in words) + " lorem ipsum"})
    return out

class FakeLLM:
    def __init__(self, arts): self.arts = {a["id"]: a for a in arts}; self.calls = 0
    def __call__(self, system, user, role, temperature, **kw):
        self.calls += 1
        if "Propose" in system:
            self.arts = {}
            for m in re.finditer(r"\[(\w+)\] topic=\w+\nHEADLINE: (.*)\n(.*)\n(.*)", user):
                self.arts[m.group(1)] = {"id": m.group(1), "body": m.group(4)}
            cands = []
            for a in self.arts.values():
                for w in a["body"].upper().split()[:3]:
                    if w.isalpha() and len(w) >= 4:
                        cands.append({"answer": w, "article_id": a["id"],
                                      "clues": [{"clue": f"Thing from story {a['id']}", "level": 1},
                                                {"clue": f"Detail from story {a['id']}", "level": 3}]})
            return {"candidates": cands[:40]}
        if "improve yourself" in system:
            return {"diagnosis": "fake", "topic_mix": {"sports": 3, "entertainment": 2, "current_affairs": 2, "other": 1},
                    "lessons": ["use headline words"], "generation_notes": "", "changes": ["more sports"]}
        # player: know a word if it is in the reading and clue is level-1 style
        reading = system.upper()
        ans = []
        for line in user.splitlines():
            m = re.match(r"(\d+[AD]): (.*) \((\d+) letters\)", line)
            if not m: continue
            wid, clue, n = m.group(1), m.group(2), int(m.group(3))
            guess = ""
            story = re.search(r"story (\w+)", clue)
            if story and "Thing" in clue:
                a = self.arts[story.group(1)]
                for w in a["body"].upper().split():
                    if len(w) == n and w in reading: guess = w; break
            ans.append({"id": wid, "guess": guess, "confidence": 80 if guess else 0})
        return {"answers": ans}

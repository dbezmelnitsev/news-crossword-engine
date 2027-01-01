import json, random
from check_puzzle import check
from crossword import grid, creator, loop, player, model
from tests.fake import FakeLLM, articles, VOCAB

def test_layouts_are_valid_crosswords():
    rng = random.Random(1)
    for s in range(20):
        words = rng.sample(VOCAB, 18)
        lays = grid.find_layouts(words, tries=1500, seed=s)
        assert lays, "should find at least one layout"
        for lay in lays[:30]:
            rs = grid.runs(lay.rows())
            assert len(rs) == 8
            assert sorted(v[3] for v in rs.values()) == sorted(w[0] for w in lay.words)

def test_give_up_rule():
    pz = {"words": [{"id": f"{i}A", "answer": "X"*3} for i in range(1, 9)]}
    att = [{"word": f"{i}A", "guess": ""} for i in range(1, 9)]
    r = player.score_attempts(pz, "sports_fan", att, 3)
    assert r["gave_up"] and len(r["attempts"]) == 3 and r["words_solved"] == 0
    att[0]["guess"] = "XXX"
    r = player.score_attempts(pz, "current_affairs_fan", att, 6)
    assert r["words_solved"] == 1 and len(r["attempts"]) == 7 and r["gave_up"]

def test_candidate_must_be_in_article():
    arts = articles("2026-12-01")
    class L:
        def __call__(self, *a, **k):
            return {"candidates": [{"answer": "ZEBRA", "article_id": "sp1", "clues": [{"clue": "x", "level": 1}]},
                                   {"answer": arts[0]["body"].split()[0], "article_id": "sp1",
                                    "clues": [{"clue": "a thing", "level": 1}]}]}
    c, rej = creator.candidates(arts, creator.INITIAL_STATE, llm=L())
    assert [x["answer"] for x in c] == [arts[0]["body"].split()[0].upper()]
    assert any("ZEBRA" in r for r in rej)

def test_full_pipeline_offline(tmp_path, monkeypatch):
    days = ["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05"]
    pool = {d: articles(d) for d in days + ["2026-12-10", "2026-12-11", "2026-12-12"]}
    monkeypatch.setattr(loop, "fetch_day", lambda d, _dir: pool[d])
    llm = FakeLLM([a for v in pool.values() for a in v])
    state = loop.train(days, tmp_path, llm=llm)
    assert state["version"] == 5
    log = json.loads((tmp_path / "improvement_log.json").read_text())
    assert len(log) == 5 and all("solved" in e for e in log)
    rep = loop.final(["2026-12-10", "2026-12-11", "2026-12-12"], state, tmp_path, llm=llm)
    for i in (1, 2, 3):
        p = json.loads((tmp_path / "final" / f"final-{i}.json").read_text())
        assert check(p) == []
    assert (tmp_path / "improvement_log.md").read_text().startswith("# Improvement log")

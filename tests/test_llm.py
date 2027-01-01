"""chat_json against a fake HTTP server: model ranking, retries, quota fallback."""
import json
from crossword import llm

class R:
    def __init__(self, code, body): self.status_code, self._b = code, body
    @property
    def text(self): return json.dumps(self._b)
    def json(self): return self._b

def test_quota_falls_back_to_next_model(monkeypatch, tmp_path):
    monkeypatch.setattr(llm, "_DEAD_FILE", str(tmp_path / "dead.json"))
    monkeypatch.setenv("LLM_API_KEY", "x"); monkeypatch.setenv("LLM_MIN_GAP_SEC", "0")
    monkeypatch.setattr(llm, "_MODEL_CACHE", {}); monkeypatch.setattr(llm, "_DEAD", set())
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    models = {"data": [{"id": "models/gemini-9-flash"}, {"id": "models/gemini-9-flash-lite"}, {"id": "models/gemini-9-flash-tts"}, {"id": "models/gemini-transcribe-1"}, {"id": "models/gemini-9-pro"}]}
    used = []
    monkeypatch.setattr(llm.requests, "get", lambda *a, **k: R(200, models))
    def post(url, headers, json, timeout):
        used.append(json["model"])
        if json["model"] == "gemini-9-flash":
            return R(429, {"error": {"message": "You exceeded your current quota"}})
        return R(200, {"choices": [{"message": {"content": '```json\n{"ok": 1}\n```'}}], "usage": {}})
    monkeypatch.setattr(llm.requests, "post", post)
    assert llm.chat_json("s", "u", role="creator", temperature=0) == {"ok": 1}
    assert used == ["gemini-9-flash", "gemini-9-flash", "gemini-9-flash-lite"]
    assert llm._ranked_models("b", "k", "player")[0] == "gemini-9-flash-lite"

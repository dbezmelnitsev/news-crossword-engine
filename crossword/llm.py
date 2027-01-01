# Copyright (c) 2027 Daniil Bezmelnitsev. All rights reserved.
# Provided to dubdub for evaluation only. See LICENSE.
"""One small client for any OpenAI-compatible chat API (Gemini by default).

No SDK on purpose: one HTTP call is easy to read, retry and swap providers.
Every call is logged with token usage, so the cost of a full run is visible.
"""
from __future__ import annotations

import json
import os
import re
import time

import requests


class LLMError(Exception):
    pass


_MODEL_CACHE: dict[str, str] = {}
_LAST_CALL = [0.0]
USAGE = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}


def _ranked_models(base: str, key: str, role: str) -> list[str]:
    """Model names change every few months, so 'auto' ranks what the provider offers now.
    Free tiers give each model its own quota, so the list is also the fallback order."""
    if role in _MODEL_CACHE:
        return _MODEL_CACHE[role]
    try:
        r = requests.get(f"{base.rstrip('/')}/models", headers={"Authorization": f"Bearer {key}"}, timeout=30)
        ids = [m["id"].split("/")[-1] for m in r.json().get("data", [])]
    except (requests.RequestException, ValueError, KeyError) as e:
        raise LLMError(f"could not list models: {e}") from e
    bad = ("image", "tts", "audio", "live", "embedding", "thinking", "robotics", "computer", "native")
    ok = [i for i in ids if not any(b in i for b in bad) and "flash" in i]
    if not ok:  # other OpenAI-compatible providers (gpt-4o-mini, deepseek-chat...)
        ok = [i for i in ids if not any(b in i for b in bad) and re.search(r"-mini|chat", i)]
    stable = lambda i: "exp" not in i and "preview" not in i
    full = sorted([i for i in ok if "lite" not in i and stable(i)], reverse=True)
    lite = sorted([i for i in ok if "lite" in i and stable(i)], reverse=True)
    rest = sorted([i for i in ok if not stable(i)], reverse=True)
    order = (lite + full + rest) if role == "player" else (full + lite + rest)
    if not order:
        raise LLMError(f"provider returned no usable models: {ids[:20]}")
    _MODEL_CACHE[role] = order
    return order


def _models_for(role: str, base: str, key: str) -> list[str]:
    env = os.getenv("PLAYER_MODEL") if role == "player" else os.getenv("CREATOR_MODEL")
    model = env or os.getenv("LLM_MODEL") or "auto"
    return _ranked_models(base, key, role) if model == "auto" else [model]


_DEAD_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "quota_dead.json")


def _load_dead() -> set[str]:
    """Models that ran out of daily quota today, remembered across restarts."""
    try:
        d = json.load(open(_DEAD_FILE, encoding="utf-8"))
        return set(d["models"]) if d.get("date") == time.strftime("%Y-%m-%d") else set()
    except (OSError, ValueError, KeyError):
        return set()


def _mark_dead(model: str, persist: bool):
    _DEAD.add(model)
    if persist:
        try:
            os.makedirs(os.path.dirname(_DEAD_FILE), exist_ok=True)
            old = _load_dead() | {model}
            json.dump({"date": time.strftime("%Y-%m-%d"), "models": sorted(old)}, open(_DEAD_FILE, "w", encoding="utf-8"))
        except OSError:
            pass


_DEAD: set[str] = set()  # models that can't be used in this run


def parse_json(text: str):
    """Models sometimes wrap JSON in ``` fences or add a sentence. Take the outermost object."""
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        return json.loads(t)
    except ValueError:
        m = re.search(r"\{.*\}", t, re.S)
        if not m:
            raise LLMError(f"no JSON in model answer: {text[:200]}")
        return json.loads(m.group(0))


def chat_json(system: str, user: str, role: str, temperature: float, max_tokens: int = 8192) -> dict:
    key = os.getenv("LLM_API_KEY")
    if not key:
        raise LLMError("LLM_API_KEY is missing in .env")
    base = os.getenv("LLM_BASE_URL") or "https://generativelanguage.googleapis.com/v1beta/openai"
    if not _DEAD:
        _DEAD.update(_load_dead())
    models = [m for m in _models_for(role, base, key) if m not in _DEAD]
    if not models:
        raise LLMError("every available model is out of quota for today")
    model = models[0]
    if USAGE.get(f"model_{role}") != model:
        if f"model_{role}" in USAGE:
            print(f"    [llm] {role} switches model {USAGE[f'model_{role}']} -> {model}")
        else:
            print(f"    [llm] {role} uses {model}")
        USAGE[f"model_{role}"] = model
    body = {"model": model, "temperature": temperature, "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    if "generativelanguage" in base:
        body["reasoning_effort"] = "low"
    gap = float(os.getenv("LLM_MIN_GAP_SEC", "6"))  # free tiers allow ~10 requests a minute
    last_err = ""
    for attempt, wait in enumerate((0, 10, 30, 60)):
        time.sleep(max(wait, _LAST_CALL[0] + gap - time.time(), 0))
        _LAST_CALL[0] = time.time()
        try:
            r = requests.post(f"{base.rstrip('/')}/chat/completions",
                              headers={"Authorization": f"Bearer {key}"}, json=body, timeout=180)
        except requests.RequestException as e:
            last_err = f"network: {e}"
            continue
        if r.status_code == 429 and ("quota" in r.text.lower() or "exhausted" in r.text.lower()) and attempt >= 1:
            # a per-day or zero quota does not recover by waiting: move to the next model
            print(f"    [llm] {model}: quota exhausted, trying the next model")
            _mark_dead(model, persist=True)
            return chat_json(system, user, role, temperature, max_tokens)
        if r.status_code in (429, 500, 502, 503, 504):
            last_err = f"{r.status_code}: {r.text[:200]}"
            print(f"    [llm] {model}: {r.status_code}, retrying")
            continue
        if r.status_code in (400, 404) and len(models) > 1 and (
                "model" in r.text.lower() or "not enabled" in r.text.lower() or "not supported" in r.text.lower()):
            print(f"    [llm] {model} can't serve this request ({r.status_code}), trying the next model")
            _mark_dead(model, persist=True)
            return chat_json(system, user, role, temperature, max_tokens)
        if r.status_code != 200:
            raise LLMError(f"API {r.status_code}: {r.text[:300]}")
        data = r.json()
        u = data.get("usage") or {}
        USAGE["calls"] += 1
        USAGE["prompt_tokens"] += u.get("prompt_tokens", 0)
        USAGE["completion_tokens"] += u.get("completion_tokens", 0)
        text = (data["choices"][0]["message"].get("content") or "").strip()
        try:
            out = parse_json(text)
            if isinstance(out, list):  # some models drop the wrapper object
                first = out[0] if out and isinstance(out[0], dict) else {}
                key = "candidates" if "answer" in first else "answers" if "guess" in first else "items"
                out = {key: out}
            if not isinstance(out, dict):
                raise LLMError(f"unexpected JSON shape: {text[:120]}")
            return out
        except (LLMError, ValueError) as e:
            last_err = f"bad JSON: {e}"
            continue
    if len(models) > 1:
        print(f"    [llm] {model} keeps failing ({last_err[:60]}), trying the next model")
        _mark_dead(model, persist=False)
        return chat_json(system, user, role, temperature, max_tokens)
    raise LLMError(f"gave up after retries, last error {last_err}")

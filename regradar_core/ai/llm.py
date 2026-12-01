"""Minimal client for the local Ollama server (generation; Cortex is blocked on our trial)."""
import json
import re

import requests

from .config import LLM_MODEL, OLLAMA_URL


class LLMError(RuntimeError):
    pass


def chat(prompt, model=LLM_MODEL, json_mode=False, temperature=0.0, timeout=300, system=None):
    """One chat completion. temperature 0 -> repeatable answers (same as our eval)."""
    messages = ([{"role": "system", "content": system}] if system else []) + \
               [{"role": "user", "content": prompt}]
    body = {"model": model, "messages": messages, "stream": False,
            "options": {"temperature": temperature}}
    if json_mode:
        body["format"] = "json"
    try:
        r = requests.post(f"{OLLAMA_URL}/api/chat", json=body, timeout=timeout)
    except requests.ConnectionError as e:
        raise LLMError("Ollama is not running. Open the Ollama app (llama icon) and retry.") from e
    if r.status_code == 404:
        raise LLMError(f"Model '{model}' not found. Run: ollama pull {model}")
    r.raise_for_status()
    return r.json()["message"]["content"].strip()


def chat_json(prompt, **kw):
    """Chat in JSON mode; returns a dict ({} if the model's output can't be parsed)."""
    text = chat(prompt, json_mode=True, **kw)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
    return {}

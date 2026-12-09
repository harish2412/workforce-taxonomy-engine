"""Provider-agnostic LLM client: free-tier backends, disk cache, token log.

Swap the backend with one line in config.yaml (llm.provider / llm.model).
Every response is cached on disk keyed by (provider, model, system, prompt), so re-runs are free.
Every real call is appended to the token log, which feeds the token-usage section of the report.

Keys come from environment variables only (never commit them):
  gemini     GEMINI_API_KEY      (Google AI Studio)
  groq       GROQ_API_KEY
  openrouter OPENROUTER_API_KEY
  github     GITHUB_TOKEN        (GitHub Models, Student Developer Pack)
  anthropic  ANTHROPIC_API_KEY   (Claude API, paid per token; use only if the course allows it)
  ollama     none (local)
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import threading

import requests

ROOT = Path(__file__).resolve().parents[1]

try:  # read API keys from the repo's .env file (gitignored)
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

OPENAI_COMPAT = {
    "groq": ("https://api.groq.com/openai/v1/chat/completions", "GROQ_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1/chat/completions", "OPENROUTER_API_KEY"),
    "github": ("https://models.github.ai/inference/chat/completions", "GITHUB_TOKEN"),
    "ollama": ("http://localhost:11434/v1/chat/completions", None),
}


_LOG_LOCK = threading.Lock()  # parallel callers share one token log


class LLMError(RuntimeError):
    pass


class QuotaExhausted(LLMError):
    """The provider's daily quota is used up: retrying today is pointless."""


class LLM:
    def __init__(self, cfg: dict):
        self.provider = cfg.get("provider", "gemini")
        self.model = cfg.get("model", "gemini-2.5-flash")
        self.temperature = cfg.get("temperature", 0)
        self.max_retries = cfg.get("max_retries", 5)
        self.max_tokens = cfg.get("max_tokens", 4096)
        self.cache_dir = ROOT / cfg.get("cache_dir", "outputs/llm_cache")
        self.token_log = ROOT / cfg.get("token_log", "outputs/logs/token_usage.csv")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.token_log.parent.mkdir(parents=True, exist_ok=True)
        self.cache_hits = 0

    # ---------- public ----------
    def _cache_path(self, prompt, system, json_mode, schema):
        parts = [self.provider, self.model, system, prompt, json_mode]
        if schema is not None:  # only added when used, so earlier cache entries keep their keys
            parts.append(schema)
        return self.cache_dir / f"{hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()}.json"

    def complete(self, prompt: str, system: str = "", json_mode: bool = False, tag: str = "misc",
                 schema: dict | None = None) -> str:
        """schema: optional JSON schema (Gemini responseSchema format); ignored by other providers."""
        path = self._cache_path(prompt, system, json_mode, schema)
        if path.exists():
            self.cache_hits += 1
            return json.loads(path.read_text())["text"]

        delay = 2.0
        last_err = None
        for _ in range(self.max_retries):
            try:
                if self.provider == "gemini":
                    text, pin, pout = self._gemini(prompt, system, json_mode, schema)
                elif self.provider == "anthropic":
                    text, pin, pout = self._anthropic(prompt, system, json_mode)
                elif self.provider in OPENAI_COMPAT:
                    text, pin, pout = self._openai_compat(prompt, system, json_mode)
                else:
                    raise LLMError(f"Unknown provider '{self.provider}'")
                break
            except _RateLimited as e:  # back off and retry, quota-safe
                last_err = e
                time.sleep(delay)
                delay = min(delay * 2, 60)
        else:
            raise LLMError(f"Rate-limited after {self.max_retries} retries: {last_err}")

        path.write_text(json.dumps({"provider": self.provider, "model": self.model, "tag": tag,
                                    "system": system, "prompt": prompt, "text": text}, indent=2))
        self._log(tag, pin, pout)
        return text

    def complete_json(self, prompt: str, system: str = "", tag: str = "misc", schema: dict | None = None):
        """Parsed JSON. A response that cannot be parsed is removed from the cache (so a re-run asks again)
        and raises LLMError; a response cut off mid-list is salvaged up to its last complete item."""
        raw = self.complete(prompt, system=system, json_mode=True, tag=tag, schema=schema)
        try:
            return parse_json(raw)
        except ValueError as e:
            self._cache_path(prompt, system, True, schema).unlink(missing_ok=True)
            raise LLMError(f"Unparseable JSON from {self.model}: {e}") from e

    # ---------- backends ----------
    def _gemini(self, prompt, system, json_mode, schema=None):
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise LLMError("GEMINI_API_KEY is not set")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        body = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": self.temperature, "maxOutputTokens": self.max_tokens},
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"
        if schema is not None:
            body["generationConfig"]["responseSchema"] = schema
        r = requests.post(url, params={"key": key}, json=body, timeout=180)
        if r.status_code == 400 and schema is not None and "schema" in r.text.lower():
            body["generationConfig"].pop("responseSchema")  # model or API version without schema support
            r = requests.post(url, params={"key": key}, json=body, timeout=180)
        if r.status_code == 429 and "perday" in r.text.lower().replace("_", ""):
            raise QuotaExhausted("Gemini daily quota used up for this model; it resets at midnight Pacific time")
        if r.status_code in (429, 500, 503):
            raise _RateLimited(r.text[:200])
        if r.status_code != 200:
            raise LLMError(f"Gemini {r.status_code}: {r.text[:300]}")
        data = r.json()
        cands = data.get("candidates") or []
        parts = (cands[0].get("content") or {}).get("parts") if cands else None
        if not parts:  # blocked or empty: raise before anything is cached
            reason = cands[0].get("finishReason") if cands else data.get("promptFeedback", {})
            raise LLMError(f"Gemini returned no content ({reason})")
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        usage = data.get("usageMetadata", {})
        return text, usage.get("promptTokenCount", 0), usage.get("candidatesTokenCount", 0)

    def _anthropic(self, prompt, system, json_mode):
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise LLMError("ANTHROPIC_API_KEY is not set")
        if json_mode:
            system = (system + "\n\n" if system else "") + "Respond with a single JSON object and nothing else."
        body = {"model": self.model, "max_tokens": self.max_tokens,  # Opus 5.5 rejects temperature
                "messages": [{"role": "user", "content": prompt}]}
        if system:
            body["system"] = system
        r = requests.post("https://api.anthropic.com/v1/messages", json=body, timeout=300,
                          headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                                   "content-type": "application/json"})
        if r.status_code in (429, 503, 529):
            raise _RateLimited(r.text[:200])
        if r.status_code != 200:
            raise LLMError(f"Anthropic {r.status_code}: {r.text[:300]}")
        data = r.json()
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        usage = data.get("usage", {})
        return text, usage.get("input_tokens", 0), usage.get("output_tokens", 0)

    def _openai_compat(self, prompt, system, json_mode):
        url, key_env = OPENAI_COMPAT[self.provider]
        headers = {"Content-Type": "application/json"}
        if key_env:
            key = os.environ.get(key_env)
            if not key:
                raise LLMError(f"{key_env} is not set")
            headers["Authorization"] = f"Bearer {key}"
        messages = ([{"role": "system", "content": system}] if system else []) + [
            {"role": "user", "content": prompt}
        ]
        body = {"model": self.model, "messages": messages, "temperature": self.temperature}
        if json_mode and self.provider != "github":
            body["response_format"] = {"type": "json_object"}
        r = requests.post(url, headers=headers, json=body, timeout=120)
        if r.status_code in (429, 503):
            raise _RateLimited(r.text[:200])
        if r.status_code != 200:
            raise LLMError(f"{self.provider} {r.status_code}: {r.text[:300]}")
        data = r.json()
        usage = data.get("usage", {})
        return (data["choices"][0]["message"]["content"],
                usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))

    # ---------- logging ----------
    def _log(self, tag, pin, pout):
        with _LOG_LOCK:
            self._write_log(tag, pin, pout)

    def _write_log(self, tag, pin, pout):
        new = not self.token_log.exists()
        with self.token_log.open("a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["timestamp", "tag", "provider", "model", "prompt_tokens", "completion_tokens"])
            w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), tag,
                        self.provider, self.model, pin, pout])


class _RateLimited(Exception):
    pass


def parse_json(raw: str):
    """json.loads after removing code fences; if the text was cut off inside a list, keep the
    complete items before the cut. Raises ValueError when nothing usable is left."""
    text = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    cut = text.rfind("}")
    while cut > 0:
        head = text[:cut + 1]
        for tail in ("]}", "]", "}", ""):
            try:
                return json.loads(head + tail)
            except json.JSONDecodeError:
                continue
        cut = text.rfind("}", 0, cut)
    raise ValueError(f"not valid JSON (starts: {text[:80]!r})")


def token_summary(log_path: Path | None = None):
    """Totals per tag/model, for the sprint report."""
    import pandas as pd
    log_path = log_path or ROOT / "outputs/logs/token_usage.csv"
    if not Path(log_path).exists():
        return None
    df = pd.read_csv(log_path)
    return (df.groupby(["tag", "provider", "model"])[["prompt_tokens", "completion_tokens"]]
              .agg(["sum", "count"]))


if __name__ == "__main__":
    print(token_summary())

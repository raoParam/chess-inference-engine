"""LLM-assisted Explanation Generator.

Layer: Layer 4 — Explanation
Responsibility: Calls an external LLM API (Claude Haiku) to generate conversational,
coaching explanations from the verified story prompt, with provider failover.
"""

import json
import logging
import time
from contextvars import ContextVar
from typing import Callable, Dict, Optional
import urllib.request
import urllib.error

logger = logging.getLogger(__name__)

_KEY_COOLDOWN_UNTIL: Dict[str, float] = {}
_GROQ_COOLDOWN_UNTIL: Dict[tuple[str, str], float] = {}
LAST_PROVIDER: ContextVar[str | None] = ContextVar("last_provider", default=None)


def _coach_json(prompt: str) -> bool:
    return "Return only a JSON object with string fields headline" in prompt


def _open_with_503_retry(request):
    try:
        return urllib.request.urlopen(request, timeout=10)
    except urllib.error.HTTPError as error:
        if error.code != 503:
            raise
        time.sleep(1)
        return urllib.request.urlopen(request, timeout=10)

from backend.config import (
    GEMINI_API_KEY_1,
    GEMINI_API_KEY_2,
    GROQ_API_KEY,
    GROQ_MODELS,
    LLM_API_URL,
)
GEMINI_MODEL = "gemini-3.6-flash"
ANTHROPIC_MODEL = "claude-haiku-4-5-20251001"
ATTEMPT_VALIDATOR: ContextVar[Callable[[str], tuple[bool, str]] | None] = ContextVar("attempt_validator", default=None)
LAST_ATTEMPTS: ContextVar[list[dict] | None] = ContextVar("last_attempts", default=None)
_ATTEMPT_DETAIL: ContextVar[dict | None] = ContextVar("attempt_detail", default=None)


def _detail(**fields):
    current = _ATTEMPT_DETAIL.get()
    if current is not None:
        current.update(fields)


def _call(prompt, key, provider, model, url, headers, payload, extract, cooldowns=None, cooldown_key=None):
    if not key or not prompt:
        _detail(error_class="MissingKey" if not key else "EmptyPrompt", message="API key is unset" if not key else "Prompt is empty")
        return None
    if cooldowns is not None and time.time() < cooldowns.get(cooldown_key, 0):
        _detail(error_class="Cooldown", retry_after=round(cooldowns[cooldown_key] - time.time(), 2), message="Provider is cooling down after a quota response")
        return None
    try:
        request = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        with _open_with_503_retry(request) as response:
            _detail(http_status=200)
            result = extract(json.loads(response.read().decode("utf-8")))
            if not result or not result.strip():
                _detail(error_class="EmptyResponse", message="Provider response contained no text")
                return None
            return result.strip()
    except urllib.error.HTTPError as error:
        body = ""
        try:
            body = error.read().decode("utf-8", errors="replace") if error.fp else ""
        except Exception:
            pass
        retry = error.headers.get("retry-after") if error.headers else None
        try:
            retry = int(retry) if retry is not None else None
        except (TypeError, ValueError):
            retry = None
        if error.code == 429 and cooldowns is not None:
            delay = retry if retry is not None else (10800 if provider == "gemini" and ("per day" in body.lower() or "perday" in body.lower()) else 60)
            cooldowns[cooldown_key] = time.time() + min(delay, 21600)
            retry = delay
        _detail(http_status=error.code, error_class=type(error).__name__, retry_after=retry, message=(body or str(error)).replace(key, "[redacted]")[:1000])
    except Exception as error:
        _detail(error_class=type(error).__name__, message=str(error).replace(key, "[redacted]")[:1000])
    return None


def call_anthropic(prompt: str, api_key: str) -> Optional[str]:
    payload = {"model": ANTHROPIC_MODEL, "max_tokens": 300, "messages": [{"role": "user", "content": prompt}]}
    if _coach_json(prompt):
        fields = ("headline", "because", "line", "lesson")
        payload["output_config"] = {"format": {"type": "json_schema", "schema": {
            "type": "object", "properties": {field: {"type": "string"} for field in fields},
            "required": list(fields), "additionalProperties": False}}}
    return _call(prompt, api_key, "anthropic", ANTHROPIC_MODEL, LLM_API_URL,
                 {"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                 payload, lambda data: next((block.get("text") for block in data.get("content", []) if block.get("text")), None))


def call_gemini(prompt: str, api_key: str) -> Optional[str]:
    payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"maxOutputTokens": 300}}
    if _coach_json(prompt):
        payload["generationConfig"].update(responseMimeType="application/json", maxOutputTokens=2048)
    def extract(data):
        return "".join(part["text"] for candidate in data.get("candidates", [])[:1]
                       for part in candidate.get("content", {}).get("parts", []) if part.get("text") and not part.get("thought"))
    return _call(prompt, api_key, "gemini", GEMINI_MODEL,
                 f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
                 {"x-goog-api-key": api_key, "content-type": "application/json"}, payload, extract,
                 _KEY_COOLDOWN_UNTIL, api_key)


def call_groq(prompt: str, api_key: str, model: str) -> Optional[str]:
    payload = {"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": 300, "temperature": .4}
    if model.startswith("openai/gpt-oss"):
        payload["reasoning_effort"] = "low"
    if _coach_json(prompt):
        payload.update(response_format={"type": "json_object"}, max_tokens=512)
    return _call(prompt, api_key, "groq", model, "https://api.groq.com/openai/v1/chat/completions",
                 {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "User-Agent": "movewise/1.0"},
                 payload, lambda data: next((choice.get("message", {}).get("content") for choice in data.get("choices", []) if choice.get("message", {}).get("content")), None),
                 _GROQ_COOLDOWN_UNTIL, (api_key, model))


def get_explanation(prompt: str, user_api_key=None, user_provider=None, api_key=None) -> Optional[str]:
    """Try the configured provider chain, recording each attempt and skip."""
    LAST_PROVIDER.set(None)
    attempts = []
    LAST_ATTEMPTS.set(attempts)
    if not prompt:
        return None
    chain = []
    key = user_api_key or api_key
    if key:
        provider = (user_provider or "anthropic").lower().strip()
        if provider == "groq":
            chain.extend(("groq", model, key, call_groq, f"user/groq/{model}") for model in GROQ_MODELS)
        elif provider == "gemini":
            chain.append(("gemini", GEMINI_MODEL, key, call_gemini, "user/gemini"))
        else:
            chain.append(("anthropic", ANTHROPIC_MODEL, key, call_anthropic, "user/anthropic"))
    chain.extend(("groq", model, GROQ_API_KEY, call_groq, f"groq/{model}") for model in GROQ_MODELS)
    chain.extend(("gemini", GEMINI_MODEL, key, call_gemini, f"gemini/{slot}") for key, slot in ((GEMINI_API_KEY_1, "primary"), (GEMINI_API_KEY_2, "secondary")))
    last_rejected = None
    validator = ATTEMPT_VALIDATOR.get()
    for provider, model, key, caller, label in chain:
        record = {"provider": provider, "model": model, "http_status": None, "error_class": None,
                  "retry_after": None, "elapsed_ms": 0, "prompt_chars": len(prompt), "message": ""}
        token = _ATTEMPT_DETAIL.set(record)
        start = time.perf_counter()
        result = None
        try:
            if key:
                result = caller(prompt, key, model) if provider == "groq" else caller(prompt, key)
            else:
                _detail(error_class="MissingKey", message=f"{label} API key is unset")
        except Exception as error:
            _detail(error_class=type(error).__name__, message=str(error))
        finally:
            record["elapsed_ms"] = round((time.perf_counter() - start) * 1000, 2)
            for secret in (key, user_api_key, api_key, GROQ_API_KEY, GEMINI_API_KEY_1, GEMINI_API_KEY_2):
                if secret:
                    record["message"] = record["message"].replace(secret, "[redacted]")
            if not result and not record["error_class"]:
                record.update(error_class="EmptyResponse", message="Provider returned an empty result")
            attempts.append(record)
            _ATTEMPT_DETAIL.reset(token)
        if result:
            LAST_PROVIDER.set(label)
            if validator is not None:
                passed, reason = validator(result)
                record["guard"] = {"passed": passed, "reason": reason}
                record["raw_output"] = result
                if not passed:
                    last_rejected = result
                    continue
            return result
    return last_rejected

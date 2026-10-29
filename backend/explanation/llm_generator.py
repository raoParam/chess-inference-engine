"""LLM-assisted Explanation Generator.

Layer: Layer 4 — Explanation
Responsibility: Calls an external LLM API (Claude Haiku) to generate conversational,
personalized coaching explanations and lessons based on grounded PositionDelta facts,
Stockfish data, and inferred chess concepts, with silent fallback to deterministic templates.
"""

import json
import logging
import time
from typing import Dict, List, Optional
import urllib.request
import urllib.error

logger = logging.getLogger(__name__)

_KEY_COOLDOWN_UNTIL: Dict[str, float] = {}
_GROQ_COOLDOWN_UNTIL: Dict[str, float] = {}

from backend.config import (
    GEMINI_API_KEY_1,
    GEMINI_API_KEY_2,
    GROQ_API_KEY,
    GROQ_MODELS,
    LLM_API_URL,
)
from backend.models import ConceptMatch, PositionDelta, StockfishResult


def build_llm_prompt(
    delta: PositionDelta,
    concepts: List[ConceptMatch],
    stockfish_before: StockfishResult,
    stockfish_after: StockfishResult,
    classification: str,
    player_level: str,
) -> str:
    """Builds the structured text prompt for the LLM chess coach."""
    # Build facts list
    facts: List[str] = []
    if delta.moved_piece_attacked:
        facts.append(f"{delta.piece_moved} on {delta.to_square} is attacked")
    if delta.moved_piece_defender_count_after == 0 and delta.moved_piece_attacked:
        facts.append(f"{delta.piece_moved} has no defenders")
    if delta.material_delta != 0:
        facts.append(f"material changed by {delta.material_delta / 100:.1f} pawns")
    if delta.forks_created:
        facts.append(f"fork created on {delta.forks_created[0]}")
    if delta.pins_created:
        facts.append(f"pin created: {delta.pins_created[0]}")
    if delta.is_check:
        facts.append("move delivers check")

    if not facts:
        facts.append(f"{delta.piece_moved} moved from {delta.from_square} to {delta.to_square}")

    facts_formatted = "\n".join(f"{i + 1}. {f}" for i, f in enumerate(facts))
    concept_ids = ", ".join(c.concept_id for c in concepts) if concepts else "none"
    pv_str = " ".join(stockfish_before.pv[:4]) if stockfish_before.pv else "none"

    return f"""You are a chess coach explaining a move to a {player_level} player.

Move: {delta.move_san}
Classification: {classification}

Engine data:
- Evaluation before: {stockfish_before.eval:+.2f}
- Evaluation after: {stockfish_after.eval:+.2f}
- Best move: {stockfish_before.best_move}
- Continuation: {pv_str}

Observed facts:
{facts_formatted}

Matched chess concepts: {concept_ids}

Instructions:
Write exactly 2-3 sentences explaining what happened and why it matters.
Focus on cause and effect. Use plain language for a {player_level} player.
End with one line starting with "Lesson:" containing a reusable chess principle.
Do not mention centipawns. Do not invent facts not listed above."""


def call_anthropic(prompt: str, api_key: str) -> Optional[str]:
    """Calls Anthropic Claude REST endpoint directly via urllib with error logging."""
    if not api_key or not prompt:
        logger.info("[LLM:Anthropic] Skipped: empty prompt or api_key")
        return None

    payload = {
        "model": "claude-haiku-4-5-20251001",
        "max_tokens": 300,
        "messages": [
            {
                "role": "user",
                "content": prompt,
            }
        ],
    }

    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }

    try:
        data_bytes = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            LLM_API_URL,
            data=data_bytes,
            headers=headers,
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=10) as response:
            res_body = response.read().decode("utf-8")
            res_json = json.loads(res_body)

            content_blocks = res_json.get("content", [])
            if not content_blocks:
                logger.warning(f"[LLM:Anthropic] Empty content blocks in response: {res_json}")
                return None

            text = content_blocks[0].get("text", "")
            if not text:
                logger.warning(f"[LLM:Anthropic] Empty text field in response: {res_json}")
                return None
            logger.info(f"[LLM:Anthropic] Success! Output: {text[:60]}...")
            return text

    except urllib.error.HTTPError as e:
        err_body = ""
        if hasattr(e, "read"):
            try:
                err_body = e.read().decode("utf-8", errors="ignore")
            except Exception:
                err_body = ""
        logger.error(f"[LLM:Anthropic] HTTPError {e.code}: {e.reason} | Response Body: {err_body}")
        return None
    except Exception as e:
        logger.error(f"[LLM:Anthropic] Exception ({type(e).__name__}): {e}")
        return None


def call_gemini(prompt: str, api_key: str) -> Optional[str]:
    """Calls Google Gemini REST endpoint directly via urllib with error logging."""
    if not api_key or not prompt:
        logger.info("[LLM:Gemini] Skipped: empty prompt or api_key")
        return None

    if time.time() < _KEY_COOLDOWN_UNTIL.get(api_key, 0.0):
        logger.info("[LLM:Gemini] Skipped: key is cooling down after quota error")
        return None

    endpoint = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.6-flash:generateContent"
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
            }
        ]
    }
    headers = {
        "x-goog-api-key": api_key,
        "content-type": "application/json",
    }

    def _execute_request() -> Optional[str]:
        data_bytes = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=data_bytes,
            headers=headers,
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=10) as response:
            res_body = response.read().decode("utf-8")
            res_json = json.loads(res_body)

            candidates = res_json.get("candidates", [])
            if not candidates:
                logger.warning(f"[LLM:Gemini] Empty candidates in response: {res_json}")
                return None

            content = candidates[0].get("content", {})
            parts = content.get("parts", [])
            if not parts:
                logger.warning(f"[LLM:Gemini] Empty parts in candidate: {content}")
                return None

            text = parts[0].get("text", "")
            if not text:
                logger.warning(f"[LLM:Gemini] Empty text in parts: {parts}")
                return None
            logger.info(f"[LLM:Gemini] Success! Output: {text[:60]}...")
            return text

    try:
        return _execute_request()
    except urllib.error.HTTPError as e:
        err_body = ""
        if hasattr(e, "read") and getattr(e, "fp", None) is not None:
            try:
                err_body = e.read().decode("utf-8", errors="ignore")
            except Exception:
                err_body = ""
        logger.error(f"[LLM:Gemini] HTTPError {e.code}: {e.reason} | Response Body: {err_body}")

        if e.code == 429:
            body = err_body.lower()
            _KEY_COOLDOWN_UNTIL[api_key] = time.time() + (3 * 3600 if ("per day" in body or "perday" in body) else 60)
            return None

        if e.code == 503:
            logger.info("[LLM:Gemini] 503 Service Unavailable encountered. Retrying once after 1s...")
            time.sleep(1)
            try:
                return _execute_request()
            except urllib.error.HTTPError as retry_e:
                retry_err_body = ""
                if hasattr(retry_e, "read") and getattr(retry_e, "fp", None) is not None:
                    try:
                        retry_err_body = retry_e.read().decode("utf-8", errors="ignore")
                    except Exception:
                        retry_err_body = ""
                logger.error(f"[LLM:Gemini] Retry HTTPError {retry_e.code}: {retry_e.reason} | Response Body: {retry_err_body}")
                if retry_e.code == 429:
                    r_body = retry_err_body.lower()
                    _KEY_COOLDOWN_UNTIL[api_key] = time.time() + (3 * 3600 if ("per day" in r_body or "perday" in r_body) else 60)
                return None
            except Exception as retry_exc:
                logger.error(f"[LLM:Gemini] Retry Exception ({type(retry_exc).__name__}): {retry_exc}")
                return None

        return None
    except Exception as e:
        logger.error(f"[LLM:Gemini] Exception ({type(e).__name__}): {e}")
        return None


def call_groq(prompt: str, api_key: str, model: str) -> Optional[str]:
    """Calls Groq Cloud REST endpoint via urllib with model-level cooldown and error handling."""
    if not api_key or not prompt:
        logger.info("[LLM:Groq] Skipped: empty prompt or api_key")
        return None

    if time.time() < _GROQ_COOLDOWN_UNTIL.get(model, 0.0):
        logger.info(f"[LLM:Groq] Skipped: model '{model}' is cooling down")
        return None

    endpoint = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": "movewise/1.0",
    }
    body: Dict[str, object] = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 600,
        "temperature": 0.4,
    }
    if model.startswith("openai/gpt-oss"):
        body["reasoning_effort"] = "low"

    try:
        data_bytes = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=data_bytes,
            headers=headers,
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=10) as response:
            res_body = response.read().decode("utf-8")
            res_json = json.loads(res_body)

            choices = res_json.get("choices", [])
            if not choices:
                logger.warning(f"[LLM:Groq] Empty choices in response for model '{model}': {res_json}")
                return None

            content = choices[0].get("message", {}).get("content", "")
            if not content or not content.strip():
                logger.warning(f"[LLM:Groq] Empty content for model '{model}'")
                return None

            content_str = content.strip()
            logger.info(f"[LLM:Groq] Success ({model})! Output: {content_str[:60]}...")
            return content_str

    except urllib.error.HTTPError as e:
        err_msg = ""
        if hasattr(e, "read") and getattr(e, "fp", None) is not None:
            try:
                err_text = e.read().decode("utf-8", errors="ignore")
                err_json = json.loads(err_text)
                if isinstance(err_json, dict):
                    err_error = err_json.get("error")
                    if isinstance(err_error, dict):
                        err_msg = err_error.get("message", err_text)
                    else:
                        err_msg = err_json.get("message", err_text)
                else:
                    err_msg = err_text
            except Exception:
                err_msg = ""
        logger.error(f"[LLM:Groq] HTTPError {e.code} for model '{model}': {err_msg}")

        if e.code == 429:
            try:
                raw_retry = e.headers.get("retry-after", 60) if e.headers else 60
                retry_after = int(raw_retry)
            except (ValueError, TypeError):
                retry_after = 60
            cooldown = min(retry_after, 21600)
            _GROQ_COOLDOWN_UNTIL[model] = time.time() + cooldown
        return None
    except Exception as e:
        logger.error(f"[LLM:Groq] Exception ({type(e).__name__}) for model '{model}': {e}")
        return None


def get_explanation(
    prompt: str,
    user_api_key: Optional[str] = None,
    user_provider: Optional[str] = None,
) -> Optional[str]:
    """Retrieves an AI explanation adhering to provider priority and fallback rules.

    Priority order:
    1. If user_api_key is provided: call matching provider (call_gemini if user_provider == "gemini",
       call_groq if user_provider == "groq", existing Anthropic caller if user_provider == "anthropic" or None).
       Return result if not None.
    2. Else try Groq models sequentially with GROQ_API_KEY. Return result if not None.
    3. Else try call_gemini(prompt, GEMINI_API_KEY_1). Return result if not None.
    4. Else try call_gemini(prompt, GEMINI_API_KEY_2). Return result if not None.
    5. Else return None (caller falls back to deterministic templates).
    """
    if not prompt:
        logger.info("[LLM:Router] Skipped: empty prompt")
        return None

    # Step 1: User-supplied API key
    if user_api_key:
        provider = (user_provider or "anthropic").lower().strip()
        logger.info(f"[LLM:Router] Step 1: Attempting user-supplied API key with provider '{provider}'...")
        if provider == "gemini":
            result = call_gemini(prompt, user_api_key)
        elif provider == "groq":
            result = call_groq(prompt, user_api_key, GROQ_MODELS[0])
        else:
            result = call_anthropic(prompt, user_api_key)

        if result is not None:
            logger.info("[LLM:Router] Step 1 (User Key) Succeeded!")
            return result
        logger.warning("[LLM:Router] Step 1 (User Key) Failed. Proceeding...")

    # Server Groq models
    if GROQ_API_KEY:
        mask_groq = f"{GROQ_API_KEY[:4]}...{GROQ_API_KEY[-4:]}" if len(GROQ_API_KEY) > 8 else "***"
        logger.info(f"[LLM:Router] Attempting server GROQ_API_KEY ({mask_groq})...")
        for model in GROQ_MODELS:
            result = call_groq(prompt, GROQ_API_KEY, model)
            if result is not None:
                logger.info(f"[LLM:Router] Server Groq model '{model}' Succeeded!")
                return result

    # Primary Gemini API key from environment
    if GEMINI_API_KEY_1:
        mask_k1 = f"{GEMINI_API_KEY_1[:4]}...{GEMINI_API_KEY_1[-4:]}" if len(GEMINI_API_KEY_1) > 8 else "***"
        logger.info(f"[LLM:Router] Step 2: Attempting server GEMINI_API_KEY_1 ({mask_k1})...")
        result = call_gemini(prompt, GEMINI_API_KEY_1)
        if result is not None:
            logger.info("[LLM:Router] Step 2 (Server Key 1) Succeeded!")
            return result
        logger.warning("[LLM:Router] Step 2 (Server Key 1) Failed. Proceeding to Step 3...")
    else:
        logger.info("[LLM:Router] Step 2: Skipped (GEMINI_API_KEY_1 is not set in environment).")

    # Step 3: Secondary Gemini API key from environment
    if GEMINI_API_KEY_2:
        mask_k2 = f"{GEMINI_API_KEY_2[:4]}...{GEMINI_API_KEY_2[-4:]}" if len(GEMINI_API_KEY_2) > 8 else "***"
        logger.info(f"[LLM:Router] Step 3: Attempting server GEMINI_API_KEY_2 ({mask_k2})...")
        result = call_gemini(prompt, GEMINI_API_KEY_2)
        if result is not None:
            logger.info("[LLM:Router] Step 3 (Server Key 2) Succeeded!")
            return result
        logger.warning("[LLM:Router] Step 3 (Server Key 2) Failed. Proceeding to Step 4...")
    else:
        logger.info("[LLM:Router] Step 3: Skipped (GEMINI_API_KEY_2 is not set in environment).")

    # Step 4: Fallback to None
    logger.info("[LLM:Router] Step 4: All LLM options failed or unset. Falling back to deterministic templates.")
    return None



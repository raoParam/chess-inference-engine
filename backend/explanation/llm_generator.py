"""LLM-assisted Explanation Generator.

Layer: Layer 4 — Explanation
Responsibility: Calls an external LLM API (Claude Haiku) to generate conversational,
personalized coaching explanations and lessons based on grounded PositionDelta facts,
Stockfish data, and inferred chess concepts, with silent fallback to deterministic templates.
"""

import json
import logging
import time
from contextvars import ContextVar
from typing import Dict, List, Optional, Tuple
import urllib.request
import urllib.error

logger = logging.getLogger(__name__)

_KEY_COOLDOWN_UNTIL: Dict[str, float] = {}
_GROQ_COOLDOWN_UNTIL: Dict[str, float] = {}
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
    MATE_EVAL_MAX,
)
from backend.engine.position_parser import pv_to_san
from backend.models import ConceptMatch, PositionDelta, StockfishResult


def _eval_phrase(ev: float) -> str:
    a = abs(ev)
    side = "White" if ev > 0 else "Black"
    if a >= MATE_EVAL_MAX - 100:
        return f"a forced checkmate for {side}"
    if a < 0.3: return "roughly equal"
    if a < 0.8: return f"a slight edge for {side}"
    if a < 1.8: return f"a clear edge for {side}"
    if a < 4.0: return f"a big advantage for {side}"
    return f"a winning advantage for {side}"


LABEL_MEANING = {
    "BRILLIANT": "a standout move", "GREAT": "a very strong move", "BEST": "the engine's top choice",
    "EXCELLENT": "nearly as good as the best move", "GOOD": "a solid move", "BOOK": "a known opening-theory move",
    "INACCURACY": "a small slip", "MISS": "it missed a better option", "MISTAKE": "a clear error", "BLUNDER": "a serious error",
}


def build_llm_prompt(
    delta, concepts, stockfish_before, stockfish_after, classification,
    fen_before: str = "", opening_name: Optional[str] = None, book_moves: Optional[List[str]] = None,
    cause_facts: Optional[Tuple[List[str], List[str]]] = None,
    player_level: Optional[str] = None,
) -> str:
    color = "White" if delta.color == "white" else "Black"
    sign = 1 if delta.color == "white" else -1
    before = stockfish_before.eval
    after = stockfish_after.eval
    change = (after - before) * sign
    if abs(change) < 0.15: change_txt = f"The move left things about the same for {color}."
    elif change > 0: change_txt = f"The move improved {color}'s position by about {abs(change):.1f} pawns."
    else: change_txt = f"The move cost {color} about {abs(change):.1f} pawns."

    facts = []
    played = f"{color} played {delta.move_san} ({delta.piece_moved} from {delta.from_square} to {delta.to_square}"
    if delta.captured_piece: played += f", capturing a {delta.captured_piece}"
    facts.append(played + ").")
    label = classification.upper()
    facts.append(f"Quality label: {label} ({LABEL_MEANING.get(label, 'a move')}).")
    facts.append(f"Before the move the position was {_eval_phrase(before)}. After it: {_eval_phrase(after)}. {change_txt}")
    best = stockfish_before.best_move
    if best and best == delta.move_san: facts.append("The played move is the engine's first choice.")
    elif best: facts.append(f"The engine's first choice was {best}.")
    if opening_name and book_moves is not None:
        others = ", ".join(m for m in book_moves if m != delta.move_san)
        facts.append(f"This is a known opening move in the {opening_name}." + (f" Other book moves here: {others}." if others else ""))
    if delta.is_check: facts.append("The move gives check.")
    if delta.is_castling: facts.append("The move is castling.")
    if delta.is_promotion: facts.append("The move is a pawn promotion.")
    if delta.is_en_passant: facts.append("The move is an en passant capture.")
    if delta.moved_piece_attacked and delta.moved_piece_defender_count_after == 0:
        facts.append(f"The moved piece on {delta.to_square} is attacked and has no defenders.")
    if delta.new_doubled_pawns: facts.append(f"It leaves doubled pawns on: {', '.join(delta.new_doubled_pawns)}.")
    if delta.new_isolated_pawns: facts.append(f"It leaves isolated pawns on: {', '.join(delta.new_isolated_pawns)}.")

    cont = pv_to_san(fen_before, stockfish_before.pv, max_moves=3) if fen_before and stockfish_before.pv else ""
    cont_line = f"\n- The engine's line from the position before the move starts: {cont} (possible future moves, not yet played)." if cont else ""

    cause_block = ""
    if label in {"INACCURACY", "MISS", "MISTAKE", "BLUNDER"} and cause_facts:
        why, best_offered = cause_facts
        if why:
            cause_block += "\n\nWhy the move fails (verified from the engine's best reply):\n" + "\n".join(f"- {w}" for w in why)
        if best_offered:
            cause_block += "\n\nWhat the engine's first choice offered (verified):\n" + "\n".join(f"- {b}" for b in best_offered)

    facts_text = "\n".join(f"- {f}" for f in facts)

    return f"""You are a chess coach. Explain ONE move in 2-3 short sentences.

Verified facts:
{facts_text}{cont_line}{cause_block}

Rules:
1. Call the players "White" and "Black". Never say "you".
2. Use ONLY the facts above. Do not name any piece, square, move or tactic (fork, pin, skewer, discovered attack, trade, sacrifice) that is not stated above.
3. Never list move sequences. You may mention at most the first move of the engine line.
4. If the label is BRILLIANT, GREAT, BEST, EXCELLENT, GOOD or BOOK: say what the move achieves, using the facts. Do not describe it as a mistake or say it "reduces" an advantage.
   If the label is INACCURACY, MISS, MISTAKE or BLUNDER: explain the cause using ONLY the 'Why the move fails' facts, then name the engine's first choice and what it offered. If no cause facts are listed, say only that the engine prefers that move and the position got worse. Never invent a reason.
5. Do not mention numbers; use the plain-language evaluation phrases. No filler like "you can trust" or "perfectly".
6. End with one final line starting "Lesson:" stating a general principle. No square names in the lesson.
"""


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
    if _coach_json(prompt):
        fields = ("headline", "because", "line", "lesson")
        payload["output_config"] = {"format": {"type": "json_schema", "schema": {
            "type": "object", "properties": {field: {"type": "string"} for field in fields},
            "required": list(fields), "additionalProperties": False,
        }}}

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

        with _open_with_503_retry(req) as response:
            res_body = response.read().decode("utf-8")
            res_json = json.loads(res_body)

            content_blocks = res_json.get("content", [])
            if not content_blocks:
                logger.warning("[LLM:Anthropic] Empty content blocks")
                return None

            text = content_blocks[0].get("text", "")
            if not text:
                logger.warning("[LLM:Anthropic] Empty text field")
                return None
            logger.info("[LLM:Anthropic] Success")
            return text

    except urllib.error.HTTPError as e:
        err_body = ""
        if hasattr(e, "read"):
            try:
                err_body = e.read().decode("utf-8", errors="ignore")
            except Exception:
                err_body = ""
        logger.error(f"[LLM:Anthropic] HTTPError {e.code}")
        return None
    except Exception as e:
        logger.error(f"[LLM:Anthropic] Exception ({type(e).__name__})")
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
        ],
        "generationConfig": {"maxOutputTokens": 300}
    }
    if _coach_json(prompt):
        payload["generationConfig"].update(responseMimeType="application/json", maxOutputTokens=512)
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
                logger.warning("[LLM:Gemini] Empty candidates")
                return None

            content = candidates[0].get("content", {})
            parts = content.get("parts", [])
            if not parts:
                logger.warning("[LLM:Gemini] Empty parts in candidate")
                return None

            text = parts[0].get("text", "")
            if not text:
                logger.warning("[LLM:Gemini] Empty text in parts")
                return None
            logger.info("[LLM:Gemini] Success")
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
        logger.error(f"[LLM:Gemini] HTTPError {e.code}")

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
                logger.error(f"[LLM:Gemini] Retry HTTPError {retry_e.code}")
                if retry_e.code == 429:
                    r_body = retry_err_body.lower()
                    _KEY_COOLDOWN_UNTIL[api_key] = time.time() + (3 * 3600 if ("per day" in r_body or "perday" in r_body) else 60)
                return None
            except Exception as retry_exc:
                logger.error(f"[LLM:Gemini] Retry Exception ({type(retry_exc).__name__})")
                return None

        return None
    except Exception as e:
        logger.error(f"[LLM:Gemini] Exception ({type(e).__name__})")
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
        "max_tokens": 300,
        "temperature": 0.4,
    }
    if model.startswith("openai/gpt-oss"):
        body["reasoning_effort"] = "low"
    if _coach_json(prompt):
        body["response_format"] = {"type": "json_object"}
        body["max_tokens"] = 512

    try:
        data_bytes = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=data_bytes,
            headers=headers,
            method="POST",
        )

        with _open_with_503_retry(req) as response:
            res_body = response.read().decode("utf-8")
            res_json = json.loads(res_body)

            choices = res_json.get("choices", [])
            if not choices:
                logger.warning(f"[LLM:Groq] Empty choices for model '{model}'")
                return None

            content = choices[0].get("message", {}).get("content", "")
            if not content or not content.strip():
                logger.warning(f"[LLM:Groq] Empty content for model '{model}'")
                return None

            content_str = content.strip()
            logger.info(f"[LLM:Groq] Success ({model})")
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
        logger.error(f"[LLM:Groq] HTTPError {e.code} for model '{model}'")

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
        logger.error(f"[LLM:Groq] Exception ({type(e).__name__}) for model '{model}'")
        return None


def get_explanation(
    prompt: str,
    user_api_key: Optional[str] = None,
    user_provider: Optional[str] = None,
    api_key: Optional[str] = None,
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
    LAST_PROVIDER.set(None)
    if not prompt:
        logger.info("[LLM:Router] Skipped: empty prompt")
        return None

    actual_key = user_api_key or api_key

    # Step 1: User-supplied API key
    if actual_key:
        provider = (user_provider or "anthropic").lower().strip()
        logger.info("[LLM:Router] Step 1: Attempting user-supplied provider")
        if provider == "gemini":
            result = call_gemini(prompt, actual_key)
        elif provider == "groq":
            result = None
            for model in GROQ_MODELS:
                result = call_groq(prompt, actual_key, model)
                if result is not None:
                    break
        else:
            result = call_anthropic(prompt, actual_key)

        if result is not None:
            LAST_PROVIDER.set(f"user/groq/{model}" if provider == "groq" else f"user/{provider}")
            logger.info("[LLM:Router] Step 1 (User Key) Succeeded!")
            return result
        logger.warning("[LLM:Router] Step 1 (User Key) Failed. Proceeding...")

    # Server Groq models
    if not GROQ_API_KEY:
        logger.info("[LLM:Router] Groq skipped: GROQ_API_KEY is not set")
    else:
        for model in GROQ_MODELS:
            logger.info(f"[LLM:Router] Attempting Groq model {model}")
            result = call_groq(prompt, GROQ_API_KEY, model)
            if result is not None:
                LAST_PROVIDER.set(f"groq/{model}")
                logger.info("[LLM:Router] Groq succeeded")
                return result

    # Primary Gemini API key from environment
    if GEMINI_API_KEY_1:
        logger.info("[LLM:Router] Step 2: Attempting primary Gemini provider")
        result = call_gemini(prompt, GEMINI_API_KEY_1)
        if result is not None:
            LAST_PROVIDER.set("gemini/primary")
            logger.info("[LLM:Router] Step 2 (Server Key 1) Succeeded!")
            return result
        logger.warning("[LLM:Router] Step 2 (Server Key 1) Failed. Proceeding to Step 3...")
    else:
        logger.info("[LLM:Router] Step 2: Skipped (GEMINI_API_KEY_1 is not set in environment).")

    # Step 3: Secondary Gemini API key from environment
    if GEMINI_API_KEY_2:
        logger.info("[LLM:Router] Step 3: Attempting secondary Gemini provider")
        result = call_gemini(prompt, GEMINI_API_KEY_2)
        if result is not None:
            LAST_PROVIDER.set("gemini/secondary")
            logger.info("[LLM:Router] Step 3 (Server Key 2) Succeeded!")
            return result
        logger.warning("[LLM:Router] Step 3 (Server Key 2) Failed. Proceeding to Step 4...")
    else:
        logger.info("[LLM:Router] Step 3: Skipped (GEMINI_API_KEY_2 is not set in environment).")

    # Step 4: Fallback to None
    logger.info("[LLM:Router] Step 4: All LLM options failed or unset. Falling back to deterministic templates.")
    return None



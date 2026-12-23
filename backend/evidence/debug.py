"""Opt-in serialization of verified explanation inputs and decisions."""
from dataclasses import asdict

import chess

from backend.config import GEMINI_API_KEY_1, GEMINI_API_KEY_2, GROQ_API_KEY
from backend.evidence.ledger import build_ledger
from backend.evidence.timeline import replay
from backend.evidence.types import VerifiedPack


def build_debug(verified: VerifiedPack) -> dict:
    pack = verified.pack
    before = chess.Board(pack.fen_before)
    after = before.copy()
    after.push_uci(pack.move_uci)

    def san_line(fen, line):
        return {**asdict(line), "san": [ply.san for ply in replay(fen, line.pv, max_plies=len(line.pv)).plies]}

    def highlights(board):
        ledger = build_ledger(board)
        return {color: {
            "hanging": {sq: asdict(piece) for sq, piece in side.pieces.items() if piece.status == "hanging"},
            "loose": side.loose_pieces,
            "pins": [asdict(pin) for pin in side.pins],
            "king_zone": asdict(side.king_zone),
        } for color, side in (("white", ledger.white), ("black", ledger.black))}

    return {
        "verified_pack": {**asdict(pack),
            "before_lines": [san_line(before.fen(), line) for line in pack.before_lines],
            "after_lines": [san_line(after.fen(), line) for line in pack.after_lines],
            "threat": {"fen": pack.threat.fen, "line": san_line(pack.threat.fen, pack.threat.line)} if pack.threat else None,
            "played_line": [ply.san for ply in replay(before.fen(), verified.played_line, max_plies=len(verified.played_line)).plies],
            "best_line": [ply.san for ply in replay(before.fen(), verified.best_line).plies],
            "reply_line": [ply.san for ply in replay(after.fen(), verified.reply_line).plies], "warnings": verified.warnings, "confidence": verified.confidence,
            "eval_basis": verified.eval_basis, "played_eval": asdict(verified.played_eval) if verified.played_eval else None, "compensation": verified.compensation, "notes": verified.notes},
        "timelines": {name: asdict(replay(fen, moves, max_plies=len(moves))) for name, fen, moves in (
            ("played", before.fen(), verified.played_line), ("best", before.fen(), verified.best_line),
            ("reply", after.fen(), verified.reply_line))},
        "ledger": {"before": highlights(before), "after": highlights(after)},
        "motifs": {"fired": [], "rejected": []},
        "static_effects": [], "router": [], "prompt": None, "raw_llm_output": None, "guard": None,
    }


def redact_debug(value, user_key: str | None):
    """Keep configured credentials out of all serialized debug strings."""
    keys = tuple(key for key in (user_key, GEMINI_API_KEY_1, GEMINI_API_KEY_2, GROQ_API_KEY) if key)

    def redact(item):
        if isinstance(item, str):
            for key in keys:
                item = item.replace(key, "[redacted]")
            return item
        if isinstance(item, dict):
            return {redact(key): redact(content) for key, content in item.items()}
        if isinstance(item, list):
            return [redact(content) for content in item]
        return item

    return redact(value)

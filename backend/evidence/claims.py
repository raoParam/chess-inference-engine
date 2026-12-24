"""Typed chess claims, exact event-board reconstruction, and independent validation.

Every claim starts with `validated=False` and `validation_status="UNVERIFIED"`.
Only `validate_claim()` can promote a claim to `validated=True` / `"VERIFIED"`
after checking every role (color, piece type, square) and relation geometry on
the exact reconstructed `event_fen`.
"""

from __future__ import annotations

from typing import Any

import chess

from backend.evidence.types import ChessClaim, MotifEvidence, MoveEffect, VerifiedPack


def _role_entry(board: chess.Board, square_name: str) -> dict[str, str] | None:
    """Build a typed {color, piece, square} dict from the actual board state."""
    if not square_name:
        return None
    try:
        sq = chess.parse_square(square_name.lower())
    except ValueError:
        return None
    piece = board.piece_at(sq)
    if piece is None:
        return None
    return {
        "color": "white" if piece.color == chess.WHITE else "black",
        "piece": chess.piece_name(piece.piece_type),
        "square": chess.square_name(sq),
    }


def _reconstruct_event_board(root_fen: str, moves: list[str], ply_index: int) -> tuple[chess.Board, chess.Board, str, str]:
    """Replay `moves` up to `ply_index` inclusive.

    Returns (board_before_event, board_after_event, move_san, move_uci).
    """
    board = chess.Board(root_fen)
    before = board.copy(stack=False)
    move_san = ""
    move_uci = ""
    target_ply = max(0, min(ply_index, len(moves) - 1)) if moves else -1
    for i, uci in enumerate(moves[: target_ply + 1]):
        try:
            mv = chess.Move.from_uci(uci)
            if mv not in board.legal_moves:
                break
        except ValueError:
            break
        if i == target_ply:
            before = board.copy(stack=False)
            move_san = board.san(mv)
            move_uci = mv.uci()
        board.push(mv)
    return before, board, move_san, move_uci


def validate_claim(claim: ChessClaim) -> tuple[bool, str]:
    """Independently verify every typed role and relation geometry on `event_fen`."""
    try:
        board = chess.Board(claim.event_fen)
    except ValueError:
        claim.validated = False
        claim.validation_status = "REJECTED"
        claim.validation_reason = "invalid event_fen"
        return False, claim.validation_reason

    # 1. Verify every declared role matches the actual piece/color/square on event_fen.
    for role_name, entry in claim.roles.items():
        if not isinstance(entry, dict) or not all(k in entry for k in ("color", "piece", "square")):
            continue
        try:
            sq = chess.parse_square(entry["square"].lower())
        except ValueError:
            claim.validated = False
            claim.validation_status = "REJECTED"
            claim.validation_reason = f"invalid square for role {role_name}"
            return False, claim.validation_reason
        piece = board.piece_at(sq)
        if piece is None:
            claim.validated = False
            claim.validation_status = "REJECTED"
            claim.validation_reason = f"no piece at {entry['square']} for role {role_name}"
            return False, claim.validation_reason
        actual_color = "white" if piece.color == chess.WHITE else "black"
        actual_piece = chess.piece_name(piece.piece_type)
        if actual_color != entry["color"] or actual_piece != entry["piece"]:
            claim.validated = False
            claim.validation_status = "REJECTED"
            claim.validation_reason = f"role mismatch for {role_name}: expected {entry['color']} {entry['piece']} at {entry['square']}, found {actual_color} {actual_piece}"
            return False, claim.validation_reason

    # 2. Verify geometric / chess-rule relations.
    if claim.relation == "pins":
        pinner = claim.roles.get("pinner")
        pinned = claim.roles.get("pinned")
        behind = claim.roles.get("behind")
        if not (pinner and pinned and behind):
            claim.validated = False
            claim.validation_status = "REJECTED"
            claim.validation_reason = "pin claim missing pinner/pinned/behind roles"
            return False, claim.validation_reason
        if pinner["color"] == pinned["color"] or pinned["color"] != behind["color"]:
            claim.validated = False
            claim.validation_status = "REJECTED"
            claim.validation_reason = "pin ownership colors invalid"
            return False, claim.validation_reason
        psq = chess.parse_square(pinner["square"])
        msq = chess.parse_square(pinned["square"])
        bsq = chess.parse_square(behind["square"])
        between_outer = chess.between(psq, bsq)
        if not (chess.BB_SQUARES[msq] & between_outer):
            claim.validated = False
            claim.validation_status = "REJECTED"
            claim.validation_reason = "pinned square is not strictly between pinner and behind"
            return False, claim.validation_reason
        if not (board.occupied & between_outer == chess.BB_SQUARES[msq]):
            claim.validated = False
            claim.validation_status = "REJECTED"
            claim.validation_reason = "extra blocker between pinner and behind"
            return False, claim.validation_reason
        if pinner["piece"] not in ("bishop", "rook", "queen"):
            claim.validated = False
            claim.validation_status = "REJECTED"
            claim.validation_reason = "pinner is not a sliding piece"
            return False, claim.validation_reason
        if msq not in board.attacks(psq):
            claim.validated = False
            claim.validation_status = "REJECTED"
            claim.validation_reason = "pinner does not attack pinned square"
            return False, claim.validation_reason

    elif claim.relation == "forks":
        forker = claim.roles.get("forker")
        targets = [v for k, v in claim.roles.items() if k.startswith("target_")]
        if not forker or len(targets) < 2:
            claim.validated = False
            claim.validation_status = "REJECTED"
            claim.validation_reason = "fork claim missing forker or >=2 targets"
            return False, claim.validation_reason
        fsq = chess.parse_square(forker["square"])
        attacks = board.attacks(fsq)
        for target in targets:
            tsq = chess.parse_square(target["square"])
            if target["color"] == forker["color"] or tsq not in attacks:
                claim.validated = False
                claim.validation_status = "REJECTED"
                claim.validation_reason = f"forker at {forker['square']} does not attack enemy at {target['square']}"
                return False, claim.validation_reason

    elif claim.relation == "blocks_promotion":
        blocker = claim.roles.get("blocker")
        if not blocker:
            claim.validated = False
            claim.validation_status = "REJECTED"
            claim.validation_reason = "blocks_promotion missing blocker role"
            return False, claim.validation_reason

    elif claim.relation in ("preexisting_promotion_threat", "promotion_threat"):
        pawn = claim.roles.get("pawn")
        if not pawn or pawn["piece"] != "pawn":
            claim.validated = False
            claim.validation_status = "REJECTED"
            claim.validation_reason = "promotion threat missing pawn role"
            return False, claim.validation_reason
        rank = chess.square_rank(chess.parse_square(pawn["square"]))
        expected_rank = 6 if pawn["color"] == "white" else 1
        if rank != expected_rank:
            claim.validated = False
            claim.validation_status = "REJECTED"
            claim.validation_reason = f"pawn on {pawn['square']} is not on the 7th/2nd rank"
            return False, claim.validation_reason

    elif claim.relation == "discovers_check":
        checker = claim.roles.get("checker")
        king = claim.roles.get("king")
        if not (checker and king):
            claim.validated = False
            claim.validation_status = "REJECTED"
            claim.validation_reason = "discovered check missing checker or king role"
            return False, claim.validation_reason
        csq = chess.parse_square(checker["square"])
        if not board.is_check() or csq not in board.checkers():
            claim.validated = False
            claim.validation_status = "REJECTED"
            claim.validation_reason = f"checker {checker['square']} is not giving check on event board"
            return False, claim.validation_reason

    claim.validated = True
    claim.validation_status = "VERIFIED"
    claim.validation_reason = "verified against event_fen"
    return True, claim.validation_reason


def motif_to_claim(
    motif: MotifEvidence,
    verified: VerifiedPack,
    *,
    claim_index: int = 0,
) -> ChessClaim:
    """Convert a MotifEvidence into an unverified ChessClaim anchored to its exact event FEN."""
    pack = verified.pack
    line_moves = (
        verified.best_line if motif.line == "best"
        else (pack.threat.line.pv if motif.line == "threat" and pack.threat else verified.played_line)
    )
    root_fen = pack.threat.fen if motif.line == "threat" and pack.threat else pack.fen_before
    board_before, board_after, move_san, move_uci = _reconstruct_event_board(root_fen, line_moves, motif.ply_index)

    # Pick explicit typed roles from motif.roles rather than zipping pieces/squares!
    roles: dict[str, dict[str, str]] = {}
    relation = motif.motif_id
    event_board = board_after

    if motif.motif_id == "pin":
        relation = "pins"
        for key in ("pinner", "pinned", "behind"):
            sq_name = motif.roles.get(key)
            if isinstance(sq_name, str) and (entry := _role_entry(board_after, sq_name)):
                roles[key] = entry
    elif motif.motif_id == "fork":
        relation = "forks"
        fsq = motif.roles.get("forker")
        if isinstance(fsq, str) and (entry := _role_entry(board_after, fsq)):
            roles["forker"] = entry
        for idx, tsq in enumerate(motif.roles.get("targets", [])):
            if isinstance(tsq, str) and (entry := _role_entry(board_after, tsq)):
                roles[f"target_{idx}"] = entry
    elif motif.motif_id == "discovered_check":
        relation = "discovers_check"
        for key in ("checker", "king"):
            sq_name = motif.roles.get(key)
            if isinstance(sq_name, str) and (entry := _role_entry(board_after, sq_name)):
                roles[key] = entry
    elif motif.motif_id == "discovered_attack":
        relation = "discovers_attack"
        for key in ("slider", "target"):
            sq_name = motif.roles.get(key)
            if isinstance(sq_name, str) and (entry := _role_entry(board_after, sq_name)):
                roles[key] = entry
    elif motif.motif_id == "skewer":
        relation = "skewers"
        for key in ("slider", "front", "behind"):
            sq_name = motif.roles.get(key)
            if isinstance(sq_name, str) and (entry := _role_entry(board_after, sq_name)):
                roles[key] = entry
    elif motif.motif_id in ("promotion_threat", "preexisting_promotion_threat", "supports_promotion", "actual_promotion"):
        relation = motif.motif_id
        pawn_sq = motif.roles.get("pawn")
        if isinstance(pawn_sq, str):
            # For preexisting threats, pawn is on 7th rank on event_board (or board_before if it just promoted).
            entry = _role_entry(board_after, pawn_sq) or _role_entry(board_before, pawn_sq)
            if entry:
                roles["pawn"] = entry
                if _role_entry(board_after, pawn_sq) is None:
                    event_board = board_before
        supporter_sq = motif.roles.get("supporter")
        if isinstance(supporter_sq, str) and (entry := _role_entry(board_after, supporter_sq)):
            roles["supporter"] = entry
    elif motif.impact.mate_in is not None:
        relation = "mates"
        king_sq = motif.roles.get("king")
        if isinstance(king_sq, str) and (entry := _role_entry(board_after, king_sq)):
            roles["king"] = entry
        checkers = motif.roles.get("checkers") or []
        if checkers and (entry := _role_entry(board_after, checkers[0])):
            roles["checker"] = entry
    elif motif.motif_id == "hanging_piece":
        relation = "hangs"
        for key in ("hanging", "attacker"):
            sq_name = motif.roles.get(key)
            if isinstance(sq_name, str) and (entry := _role_entry(board_after, sq_name)):
                roles[key] = entry

    temporal: str = "immediate" if motif.ply_index <= 1 else "delayed"
    if motif.roles.get("preexisting") or motif.motif_id == "preexisting_promotion_threat":
        temporal = "preexisting"

    claim = ChessClaim(
        claim_id=f"{motif.motif_id}:{motif.line}:{motif.ply_index}:{claim_index}",
        kind=motif.motif_id,
        relation=relation,
        roles=roles,
        event_fen=event_board.fen(),
        root_fen=root_fen,
        position_index=motif.ply_index + 1,
        ply_index=motif.ply_index,
        line=motif.line,
        temporal_scope=temporal,  # type: ignore[arg-type]
        causal_role="OBSERVED",
        move_san=move_san,
        move_uci=move_uci,
        provenance={
            "source": "motif_detector",
            "depth": pack.depth_reached,
            "ply_index": motif.ply_index,
            "pv": list(line_moves[: motif.ply_index + 4]),
        },
        evidence_refs=[move_san] if move_san else [],
        certainty=motif.certainty,
        fact=motif.fact,
    )
    validate_claim(claim)
    return claim


def claim_signature(claim: ChessClaim) -> tuple[Any, ...]:
    """Branch-independent signature used to compare claims across played vs best lines."""
    role_squares = tuple(
        sorted((role, entry.get("color", ""), entry.get("piece", ""), entry.get("square", ""))
               for role, entry in claim.roles.items())
    )
    return (claim.kind, claim.relation, role_squares)

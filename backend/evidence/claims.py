"""Fail-closed typed chess claims, exact event-board reconstruction, and pure relation validators.

Every claim starts with `validated=False` and `validation_status="UNVERIFIED"`.
`validate_claim()` ONLY returns True when:
1. `event_fen` parses to a valid legal chess board.
2. Every role entry in `claim.roles` passes strict `{color, piece, square}` schema
   AND matches actual board occupancy (no malformed entries silently skipped).
3. Provenance matches when supplied (`ROOT_OBSERVATION` matches `root_fen`;
   `PV_REPLAY` matches replaying `provenance["pv"]` from `root_fen` to `ply_index`).
4. `claim.relation` is explicitly registered in `RELATION_VALIDATORS` and its
   pure relation validator returns `(True, reason)`. Unknown relations REJECT.

`claim.validated=True` ONLY certifies the chess OBSERVATION on `event_fen`.
It never implies causation (see `causal_proof_status` in `causal.py`).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import chess

from backend.evidence.types import ChessClaim, MotifEvidence, VerifiedPack

ValidatorFn = Callable[[ChessClaim, chess.Board], tuple[bool, str]]

VALID_COLORS = frozenset({"white", "black"})
VALID_PIECES = frozenset({"pawn", "knight", "bishop", "rook", "queen", "king"})


def _reject(claim: ChessClaim, reason: str) -> tuple[bool, str]:
    claim.validated = False
    claim.validation_status = "REJECTED"
    claim.validation_reason = reason
    return False, reason


def _parse_valid_board(fen: str) -> chess.Board | None:
    if not fen:
        return None
    try:
        board = chess.Board(fen)
    except ValueError:
        return None
    if not board.is_valid():
        return None
    return board


def _role_entry(board: chess.Board, square_name: str) -> dict[str, str] | None:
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
    """Replay `moves` up to `ply_index` inclusive. Returns (before, after, san, uci)."""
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


def _validate_roles_schema_and_occupancy(claim: ChessClaim, board: chess.Board) -> tuple[bool, str]:
    """Strictly validate every role dict and verify actual board occupancy."""
    if not claim.roles:
        return False, "empty roles"
    for role_name, entry in claim.roles.items():
        if not isinstance(entry, dict):
            return False, f"malformed role {role_name}: expected dict"
        for field_name in ("color", "piece", "square"):
            if field_name not in entry or not isinstance(entry[field_name], str) or not entry[field_name]:
                return False, f"malformed role {role_name}: missing {field_name}"
        if entry["color"] not in VALID_COLORS:
            return False, f"invalid color for role {role_name}: {entry['color']}"
        if entry["piece"] not in VALID_PIECES:
            return False, f"invalid piece for role {role_name}: {entry['piece']}"
        try:
            sq = chess.parse_square(entry["square"].lower())
        except ValueError:
            return False, f"invalid square for role {role_name}: {entry['square']}"
        piece = board.piece_at(sq)
        if piece is None:
            return False, f"no piece at {entry['square']} for role {role_name}"
        actual_color = "white" if piece.color == chess.WHITE else "black"
        actual_piece = chess.piece_name(piece.piece_type)
        if actual_color != entry["color"] or actual_piece != entry["piece"]:
            return False, (
                f"role mismatch for {role_name}: expected {entry['color']} {entry['piece']} "
                f"at {entry['square']}, found {actual_color} {actual_piece}"
            )
    return True, "roles ok"


def _validate_provenance(claim: ChessClaim, event_board: chess.Board) -> tuple[bool, str]:
    """Verify event_fen matches root_fen (for ROOT_OBSERVATION) or replayed PV."""
    root = _parse_valid_board(claim.root_fen)
    if root is None:
        return False, "invalid root_fen"
    if claim.source_kind == "ROOT_OBSERVATION":
        if event_board.epd() != root.epd():
            return False, "ROOT_OBSERVATION event_fen differs from root_fen"
        return True, "root provenance ok"
    pv = claim.provenance.get("pv") if isinstance(claim.provenance, dict) else None
    if pv is None:
        # Without PV provenance, only accept claims anchored directly to root board.
        if event_board.epd() != root.epd():
            return False, "missing PV provenance for non-root event_fen"
        return True, "root fallback ok"
    if not isinstance(pv, list) or not pv:
        return False, "empty PV provenance"
    if claim.ply_index < 0 or claim.ply_index >= len(pv):
        return False, f"ply_index {claim.ply_index} out of range for PV len {len(pv)}"
    before, after, san, uci = _reconstruct_event_board(claim.root_fen, pv, claim.ply_index)
    if not uci:
        return False, "illegal move encountered replaying PV provenance"
    expected_board = before if claim.event_side == "pre" else after
    if event_board.epd() != expected_board.epd():
        return False, "event_fen does not match replayed PV board at ply_index"
    if claim.move_uci and claim.move_uci != uci:
        return False, f"move_uci mismatch: claim={claim.move_uci}, replay={uci}"
    return True, "pv provenance ok"


# ---------------------------------------------------------------------------
# Pure relation validators (all fail closed)
# ---------------------------------------------------------------------------

def _v_pins(claim: ChessClaim, board: chess.Board) -> tuple[bool, str]:
    pinner = claim.roles.get("pinner")
    pinned = claim.roles.get("pinned")
    behind = claim.roles.get("behind")
    if not (pinner and pinned and behind):
        return False, "pin missing pinner/pinned/behind"
    if pinner["color"] == pinned["color"] or pinned["color"] != behind["color"]:
        return False, "pin ownership colors invalid"
    if pinner["piece"] not in ("bishop", "rook", "queen"):
        return False, "pinner is not a sliding piece"
    psq = chess.parse_square(pinner["square"])
    msq = chess.parse_square(pinned["square"])
    bsq = chess.parse_square(behind["square"])
    between_outer = chess.between(psq, bsq)
    if not (chess.BB_SQUARES[msq] & between_outer):
        return False, "pinned square is not strictly between pinner and behind"
    if (board.occupied & between_outer) != chess.BB_SQUARES[msq]:
        return False, "extra blocker between pinner and behind"
    if msq not in board.attacks(psq):
        return False, "pinner does not attack pinned square"
    claim.evidence_level = "GEOMETRIC_OBSERVATION"
    claim.provenance["pin_kind"] = "absolute" if behind["piece"] == "king" else "relative"
    return True, f"{claim.provenance['pin_kind']} pin verified"


def _v_forks(claim: ChessClaim, board: chess.Board) -> tuple[bool, str]:
    forker = claim.roles.get("forker")
    targets = [v for k, v in claim.roles.items() if k.startswith("target_")]
    if not forker or len(targets) < 2:
        return False, "fork missing forker or >=2 targets"
    target_squares = {t["square"] for t in targets}
    if len(target_squares) < 2:
        return False, "fork targets must be distinct squares"
    fsq = chess.parse_square(forker["square"])
    attacks = board.attacks(fsq)
    for target in targets:
        tsq = chess.parse_square(target["square"])
        if target["color"] == forker["color"] or tsq not in attacks:
            return False, f"forker at {forker['square']} does not attack enemy at {target['square']}"
    claim.evidence_level = "TACTICAL_EVENT"
    claim.provenance.setdefault("material_gain_proven", False)
    return True, "fork geometry verified (material gain not implied)"


def _v_skewers(claim: ChessClaim, board: chess.Board) -> tuple[bool, str]:
    slider = claim.roles.get("slider")
    front = claim.roles.get("front")
    behind = claim.roles.get("behind")
    if not (slider and front and behind):
        return False, "skewer missing slider/front/behind"
    if slider["piece"] not in ("bishop", "rook", "queen"):
        return False, "skewer slider is not a sliding piece"
    if slider["color"] == front["color"] or front["color"] != behind["color"]:
        return False, "skewer ownership colors invalid"
    ssq = chess.parse_square(slider["square"])
    fsq = chess.parse_square(front["square"])
    bsq = chess.parse_square(behind["square"])
    between_outer = chess.between(ssq, bsq)
    if not (chess.BB_SQUARES[fsq] & between_outer):
        return False, "front piece is not strictly between slider and behind"
    if (board.occupied & between_outer) != chess.BB_SQUARES[fsq]:
        return False, "extra blocker on skewer ray"
    if fsq not in board.attacks(ssq):
        return False, "slider does not attack front piece"
    claim.evidence_level = "GEOMETRIC_OBSERVATION"
    claim.provenance.setdefault("material_gain_proven", False)
    return True, "skewer geometry verified (material gain not implied)"


def _v_blocks_promotion(claim: ChessClaim, board: chess.Board) -> tuple[bool, str]:
    blocker = claim.roles.get("blocker")
    pawn = claim.roles.get("pawn")
    if not (blocker and pawn):
        return False, "blocks_promotion missing blocker or pawn"
    if pawn["piece"] != "pawn":
        return False, "blocks_promotion pawn role is not a pawn"
    if blocker["color"] == pawn["color"]:
        return False, "blocker cannot be the same color as the pawn"
    pawn_sq = chess.parse_square(pawn["square"])
    blocker_sq = chess.parse_square(blocker["square"])
    expected_pawn_rank = 6 if pawn["color"] == "white" else 1
    expected_promo_rank = 7 if pawn["color"] == "white" else 0
    if chess.square_rank(pawn_sq) != expected_pawn_rank:
        return False, f"pawn on {pawn['square']} is not on penultimate rank"
    if chess.square_rank(blocker_sq) != expected_promo_rank:
        return False, f"blocker on {blocker['square']} is not on promotion rank"
    if chess.square_file(blocker_sq) != chess.square_file(pawn_sq):
        return False, "blocker is not on the pawn's file"
    return True, "promotion blockade verified"


def _v_discovers_check(claim: ChessClaim, board: chess.Board) -> tuple[bool, str]:
    checker = claim.roles.get("checker")
    king = claim.roles.get("king")
    if not (checker and king):
        return False, "discovers_check missing checker or king"
    if king["piece"] != "king":
        return False, "discovers_check king role is not a king"
    if checker["color"] == king["color"]:
        return False, "checker and king must be opposing colors"
    csq = chess.parse_square(checker["square"])
    ksq = chess.parse_square(king["square"])
    if not board.is_check() or csq not in board.checkers():
        return False, f"checker {checker['square']} is not giving check on event board"
    # Verify this is ACTUALLY a discovered check (not an ordinary direct check)
    # whenever PV provenance is available.
    pv = claim.provenance.get("pv") if isinstance(claim.provenance, dict) else None
    if isinstance(pv, list) and 0 <= claim.ply_index < len(pv):
        before, _, _, move_uci = _reconstruct_event_board(claim.root_fen, pv, claim.ply_index)
        if not move_uci:
            return False, "invalid triggering move for discovered check"
        mv = chess.Move.from_uci(move_uci)
        if mv.to_square == csq:
            return False, "direct check by the moved piece is not a discovered check"
        if csq in before.checkers():
            return False, "checker was already giving check before the move"
        if not (chess.BB_SQUARES[mv.from_square] & chess.between(csq, ksq)):
            return False, "moved piece did not vacate the checking ray"
        claim.evidence_level = "TACTICAL_EVENT"
        return True, "discovered check verified before/after"
    return False, "discovered check requires PV before/after provenance"


def _v_double_checks(claim: ChessClaim, board: chess.Board) -> tuple[bool, str]:
    king = claim.roles.get("king")
    c1 = claim.roles.get("checker_1")
    c2 = claim.roles.get("checker_2")
    if not (king and c1 and c2):
        return False, "double_checks missing king or checkers"
    if king["piece"] != "king":
        return False, "double_checks king role is not a king"
    if c1["square"] == c2["square"]:
        return False, "double_checks requires two distinct checking squares"
    if c1["color"] == king["color"] or c2["color"] == king["color"]:
        return False, "checkers and king must be opposing colors"
    checkers = board.checkers()
    if not board.is_check() or len(checkers) != 2:
        return False, f"event board does not have exactly two checkers ({len(checkers)})"
    s1, s2 = chess.parse_square(c1["square"]), chess.parse_square(c2["square"])
    if s1 not in checkers or s2 not in checkers:
        return False, "claimed checkers do not match legal checking pieces"
    ksq = chess.parse_square(king["square"])
    if board.king(board.turn) != ksq:
        return False, "king square does not match side to move"
    claim.evidence_level = "TACTICAL_EVENT"
    return True, "double check verified on event board"


def _v_discovers_attack(claim: ChessClaim, board: chess.Board) -> tuple[bool, str]:
    slider = claim.roles.get("slider")
    target = claim.roles.get("target")
    if not (slider and target):
        return False, "discovers_attack missing slider or target"
    if slider["piece"] not in ("bishop", "rook", "queen"):
        return False, "discovers_attack slider is not a sliding piece"
    if slider["color"] == target["color"]:
        return False, "slider and target must be opposing colors"
    ssq = chess.parse_square(slider["square"])
    tsq = chess.parse_square(target["square"])
    if tsq not in board.attacks(ssq):
        return False, f"slider {slider['square']} does not attack {target['square']}"
    pv = claim.provenance.get("pv") if isinstance(claim.provenance, dict) else None
    if isinstance(pv, list) and 0 <= claim.ply_index < len(pv):
        before, _, _, move_uci = _reconstruct_event_board(claim.root_fen, pv, claim.ply_index)
        if not move_uci:
            return False, "invalid triggering move for discovered attack"
        mv = chess.Move.from_uci(move_uci)
        if mv.to_square == ssq:
            return False, "direct attack by the moved slider is not a discovered attack"
        if tsq in before.attacks(ssq):
            return False, "slider already attacked target before the move"
        if not (chess.BB_SQUARES[mv.from_square] & chess.between(ssq, tsq)):
            return False, "moved piece did not vacate the attacking ray"
        claim.evidence_level = "TACTICAL_EVENT"
        return True, "discovered attack verified before/after"
    claim.evidence_level = "GEOMETRIC_OBSERVATION"
    return True, "slider attack observed (before/after provenance absent)"


def _v_promotion_threat(claim: ChessClaim, board: chess.Board) -> tuple[bool, str]:
    pawn = claim.roles.get("pawn")
    if not pawn or pawn["piece"] != "pawn":
        return False, "promotion threat missing pawn role"
    rank = chess.square_rank(chess.parse_square(pawn["square"]))
    expected_rank = 6 if pawn["color"] == "white" else 1
    if rank != expected_rank:
        return False, f"pawn on {pawn['square']} is not on penultimate rank"
    return True, "promotion threat verified"


def _v_supports_promotion(claim: ChessClaim, board: chess.Board) -> tuple[bool, str]:
    pawn = claim.roles.get("pawn")
    supporter = claim.roles.get("supporter")
    if not (pawn and supporter):
        return False, "supports_promotion missing pawn or supporter"
    if pawn["piece"] != "pawn":
        return False, "supports_promotion pawn role is not a pawn"
    if supporter["color"] != pawn["color"]:
        return False, "supporter must be same color as pawn"
    psq = chess.parse_square(pawn["square"])
    ssq = chess.parse_square(supporter["square"])
    expected_rank = 6 if pawn["color"] == "white" else 1
    if chess.square_rank(psq) != expected_rank:
        return False, f"pawn on {pawn['square']} is not on penultimate rank"
    promo_sq = chess.square(chess.square_file(psq), 7 if pawn["color"] == "white" else 0)
    supporter_attacks = board.attacks(ssq)
    if promo_sq not in supporter_attacks and psq not in supporter_attacks:
        return False, f"supporter at {supporter['square']} does not control pawn or promotion square"
    return True, "promotion support verified"


def _v_actual_promotion(claim: ChessClaim, board: chess.Board) -> tuple[bool, str]:
    promoted = claim.roles.get("promoted") or claim.roles.get("pawn")
    if not promoted:
        return False, "actual_promotion missing promoted role"
    rank = chess.square_rank(chess.parse_square(promoted["square"]))
    expected_rank = 7 if promoted["color"] == "white" else 0
    if rank != expected_rank:
        return False, f"promoted piece on {promoted['square']} is not on promotion rank"
    return True, "actual promotion verified"


def _v_mates(claim: ChessClaim, board: chess.Board) -> tuple[bool, str]:
    king = claim.roles.get("king")
    checker = claim.roles.get("checker")
    if not (king and checker):
        return False, "mates missing king or checker"
    if not board.is_checkmate():
        return False, "event board is not checkmate"
    if king["piece"] != "king" or checker["color"] == king["color"]:
        return False, "mates role types/colors invalid"
    ksq = chess.parse_square(king["square"])
    csq = chess.parse_square(checker["square"])
    if board.king(board.turn) != ksq:
        return False, "mated king square does not match side to move"
    if csq not in board.checkers():
        return False, "checker is not giving checkmate"
    return True, "checkmate verified"


def _v_hangs(claim: ChessClaim, board: chess.Board) -> tuple[bool, str]:
    from backend.evidence.timeline import see
    hanging = claim.roles.get("hanging")
    attacker = claim.roles.get("attacker")
    if not (hanging and attacker):
        return False, "hangs missing hanging or attacker"
    if hanging["color"] == attacker["color"]:
        return False, "hanging and attacker must be opposing colors"
    hsq = chess.parse_square(hanging["square"])
    asq = chess.parse_square(attacker["square"])
    if hsq not in board.attacks(asq):
        return False, f"attacker {attacker['square']} does not attack {hanging['square']}"
    attacker_color = attacker["color"] == "white"
    gain = see(board, hsq, attacker_color)
    claim.provenance["see_gain"] = gain
    if gain > 0:
        claim.evidence_level = "VERIFIED_CONSEQUENCE"
        claim.provenance["loss_established"] = True
        return True, f"hanging piece verified (SEE gain {gain})"
    claim.evidence_level = "GEOMETRIC_OBSERVATION"
    claim.provenance["loss_established"] = False
    return True, f"piece attacked but adequately defended (SEE {gain})"


def _v_forcing_attack(claim: ChessClaim, board: chess.Board) -> tuple[bool, str]:
    target = claim.roles.get("sacrifice_square") or claim.roles.get("king")
    if not target:
        return False, "forcing_attack missing sacrifice_square or king role"
    pv = claim.provenance.get("pv") if isinstance(claim.provenance, dict) else None
    if isinstance(pv, list) and len(pv) > claim.ply_index + 1:
        _, after_follow, _, _ = _reconstruct_event_board(claim.root_fen, pv, claim.ply_index + 1)
        if after_follow.is_check() or board.is_check():
            claim.evidence_level = "TACTICAL_EVENT"
            return True, "forcing attack with demonstrated checking continuation"
    claim.evidence_level = "GEOMETRIC_OBSERVATION"
    return True, "observed attack without demonstrated forcing continuation"


RELATION_VALIDATORS: dict[str, ValidatorFn] = {
    "pins": _v_pins,
    "forks": _v_forks,
    "skewers": _v_skewers,
    "blocks_promotion": _v_blocks_promotion,
    "discovers_check": _v_discovers_check,
    "double_checks": _v_double_checks,
    "discovers_attack": _v_discovers_attack,
    "preexisting_promotion_threat": _v_promotion_threat,
    "promotion_threat": _v_promotion_threat,
    "supports_promotion": _v_supports_promotion,
    "actual_promotion": _v_actual_promotion,
    "mates": _v_mates,
    "hangs": _v_hangs,
    "forcing_attack": _v_forcing_attack,
}


def validate_claim(claim: ChessClaim) -> tuple[bool, str]:
    """Fail-closed validation of claim observation, roles, provenance, and relation geometry.

    Always resets `validated=False` / `validation_status="UNVERIFIED"` at entry so
    stale verification flags cannot survive a failed re-check.
    """
    claim.validated = False
    claim.validation_status = "UNVERIFIED"
    claim.validation_reason = ""

    validator = RELATION_VALIDATORS.get(claim.relation)
    if validator is None:
        return _reject(claim, f"unsupported relation: {claim.relation}")

    board = _parse_valid_board(claim.event_fen)
    if board is None:
        return _reject(claim, "invalid or illegal event_fen")

    ok, reason = _validate_roles_schema_and_occupancy(claim, board)
    if not ok:
        return _reject(claim, reason)

    ok, reason = _validate_provenance(claim, board)
    if not ok:
        return _reject(claim, reason)

    ok, reason = validator(claim, board)
    if not ok:
        return _reject(claim, reason)

    claim.validated = True
    claim.validation_status = "VERIFIED"
    claim.validation_reason = reason
    return True, reason


def motif_to_claim(
    motif: MotifEvidence,
    verified: VerifiedPack,
    *,
    claim_index: int = 0,
) -> ChessClaim:
    """Convert a MotifEvidence into a ChessClaim anchored to its exact replayed event FEN."""
    pack = verified.pack
    line_moves = (
        verified.best_line if motif.line == "best"
        else (pack.threat.line.pv if motif.line == "threat" and pack.threat else verified.played_line)
    )
    root_fen = pack.threat.fen if motif.line == "threat" and pack.threat else pack.fen_before
    board_before, board_after, move_san, move_uci = _reconstruct_event_board(root_fen, line_moves, motif.ply_index)

    roles: dict[str, dict[str, str]] = {}
    relation = motif.motif_id
    event_board = board_after
    event_side: str = "post"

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
    elif motif.motif_id == "skewer":
        relation = "skewers"
        for key in ("slider", "front", "behind"):
            sq_name = motif.roles.get(key)
            if isinstance(sq_name, str) and (entry := _role_entry(board_after, sq_name)):
                roles[key] = entry
    elif motif.motif_id == "double_check":
        relation = "double_checks"
        king_sq = motif.roles.get("king")
        if isinstance(king_sq, str) and (entry := _role_entry(board_after, king_sq)):
            roles["king"] = entry
        checkers = motif.roles.get("checkers") or []
        for idx, sq_name in enumerate(checkers[:2], start=1):
            if isinstance(sq_name, str) and (entry := _role_entry(board_after, sq_name)):
                roles[f"checker_{idx}"] = entry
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
    elif motif.motif_id in ("promotion_threat", "preexisting_promotion_threat", "supports_promotion", "actual_promotion"):
        relation = motif.motif_id
        pawn_sq = motif.roles.get("pawn")
        if isinstance(pawn_sq, str):
            entry = _role_entry(board_after, pawn_sq)
            if entry is None:
                entry = _role_entry(board_before, pawn_sq)
                if entry is not None:
                    event_board = board_before
                    event_side = "pre"
            if entry is not None:
                roles["pawn"] = entry
        supporter_sq = motif.roles.get("supporter")
        if isinstance(supporter_sq, str) and (entry := _role_entry(event_board, supporter_sq)):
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
    elif motif.motif_id in ("forcing_attack", "sacrificial_fork"):
        relation = "forcing_attack"
        if motif.squares:
            if entry := _role_entry(board_after, motif.squares[0]):
                roles["sacrifice_square"] = entry
        king_sq = board_after.king(not board_after.turn) if board_after.is_check() else board_after.king(board_after.turn)
        if king_sq is not None and (entry := _role_entry(board_after, chess.square_name(king_sq))):
            roles["king"] = entry
    elif motif.motif_id == "missed_capture":
        relation = "hangs"
        target_sq = motif.roles.get("target")
        if isinstance(target_sq, str) and (entry := _role_entry(board_before, target_sq)):
            roles["hanging"] = entry
            event_board = board_before
            event_side = "pre"
        if move_uci:
            try:
                mv = chess.Move.from_uci(move_uci)
                if entry := _role_entry(board_before, chess.square_name(mv.from_square)):
                    roles["attacker"] = entry
            except ValueError:
                pass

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
        position_index=motif.ply_index + (0 if event_side == "pre" else 1),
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
            "material_swing": motif.impact.material_swing,
            "ignored_threat": bool(motif.roles.get("ignored_threat")),
        },
        evidence_refs=[move_san] if move_san else [],
        certainty=motif.certainty,
        fact=motif.fact,
        assertion_kind="OBSERVATION",
        causal_proof_status="UNPROVEN",
        event_side=event_side,  # type: ignore[arg-type]
        source_kind="PV_REPLAY",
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

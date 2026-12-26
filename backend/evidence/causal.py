"""Predicate-based paired-branch counterfactual comparator and claim-first coaching plan builder.

Strictly separates:
1. OBSERVATION (`claim.validated=True`): verified relation on exact `event_fen`.
2. COUNTERFACTUAL: difference in root-relative opportunity predicates between
   legally replayed `played` and `best` branches.
3. CAUSAL_EXPLANATION (`causal_proof_status="PROVEN"`): direct immediate board
   transition verified by a root predicate (`CausalProofRecord`), NOT inferred
   from `ply_index`, motif priority, or branch membership alone.
"""

from __future__ import annotations

import chess

from backend.evidence.claims import claim_signature, validate_claim
from backend.evidence.types import (
    CausalComparison,
    CausalProofRecord,
    ChessClaim,
    CoachingPlan,
    RenderStrategy,
    RootDelta,
    VerifiedPack,
)


# ---------------------------------------------------------------------------
# Root-relative testable opportunity predicates
# ---------------------------------------------------------------------------

def is_square_blockaded(board: chess.Board, promo_sq: chess.Square, defending_side: chess.Color) -> bool:
    """True iff `defending_side` physically occupies `promo_sq`."""
    piece = board.piece_at(promo_sq)
    return piece is not None and piece.color == defending_side


def has_penultimate_pawn_threat(board: chess.Board, attacking_side: chess.Color) -> list[tuple[chess.Square, chess.Square]]:
    """Return `(pawn_sq, promo_sq)` for pawns one step from promotion."""
    target_rank = 6 if attacking_side == chess.WHITE else 1
    promo_rank = 7 if attacking_side == chess.WHITE else 0
    threats: list[tuple[chess.Square, chess.Square]] = []
    for pawn_sq in board.pieces(chess.PAWN, attacking_side):
        if chess.square_rank(pawn_sq) != target_rank:
            continue
        promo_sq = chess.square(chess.square_file(pawn_sq), promo_rank)
        threats.append((pawn_sq, promo_sq))
    return threats


def _replay_san(root_fen: str, moves: list[str], max_plies: int = 8) -> list[str]:
    try:
        board = chess.Board(root_fen)
    except ValueError:
        return []
    sans: list[str] = []
    for uci in moves[:max_plies]:
        try:
            mv = chess.Move.from_uci(uci)
            if mv not in board.legal_moves:
                break
        except ValueError:
            break
        sans.append(board.san(mv))
        board.push(mv)
    return sans


def can_promote_immediately(board: chess.Board, pawn_sq: chess.Square, promo_sq: chess.Square) -> bool:
    """True iff the pawn on `pawn_sq` can legally push directly onto `promo_sq`."""
    piece = board.piece_at(pawn_sq)
    if piece is None or piece.piece_type != chess.PAWN:
        return False
    probe = board.copy(stack=False)
    probe.turn = piece.color
    try:
        promo_move = chess.Move(pawn_sq, promo_sq, promotion=chess.QUEEN)
        return promo_move in probe.legal_moves
    except ValueError:
        return False


def detect_promotion_blockade_claim(verified: VerifiedPack) -> ChessClaim | None:
    """Prove whether `best` directly occupies a promotion square absent at root and after `played`.

    Strictly distinguishes:
    - `OCCUPIES_PROMOTION_SQUARE`: physical occupancy on `promo_sq`.
    - `BLOCKS_IMMEDIATE_PROMOTION`: pawn cannot immediately promote & blocker is not lost via profitable capture.
    - `NEUTRALIZES_PROMOTION_THREAT`: never inferred from occupancy alone.
    """
    from backend.evidence.timeline import see

    if not verified.best_line:
        return None
    try:
        root = chess.Board(verified.pack.fen_before)
        if not root.is_valid():
            return None
        played_move = chess.Move.from_uci(verified.pack.move_uci)
        best_move = chess.Move.from_uci(verified.best_line[0])
        if played_move not in root.legal_moves or best_move not in root.legal_moves:
            return None
    except ValueError:
        return None

    if played_move == best_move:
        return None

    mover = root.turn
    enemy = not mover
    played_after = root.copy(stack=False)
    played_after.push(played_move)
    best_after = root.copy(stack=False)
    best_after.push(best_move)

    for pawn_sq, promo_sq in has_penultimate_pawn_threat(root, enemy):
        # Predicate evaluation across root, played_after, and best_after!
        root_blocked = is_square_blockaded(root, promo_sq, mover)
        played_blocked = is_square_blockaded(played_after, promo_sq, mover)
        best_blocked = is_square_blockaded(best_after, promo_sq, mover)
        if not best_blocked or root_blocked or played_blocked:
            continue

        # Also check enemy pawn still exists after best_move.
        if best_after.piece_at(pawn_sq) != chess.Piece(chess.PAWN, enemy):
            continue

        blocker_piece = best_after.piece_at(promo_sq)
        if blocker_piece is None or blocker_piece.color != mover:
            continue

        # Check whether the blocking piece can be captured profitably immediately!
        blocker_vulnerable = False
        for cap in best_after.generate_legal_captures():
            if cap.to_square == promo_sq and see(best_after, promo_sq, enemy) > 0:
                blocker_vulnerable = True
                break

        promo_immediately_blocked = not can_promote_immediately(best_after, pawn_sq, promo_sq)
        if blocker_vulnerable:
            blockade_level = "OCCUPIES_PROMOTION_SQUARE"
            proof_status = "SUPPORTED"
            assertion_kind = "COUNTERFACTUAL"
            evidence_level = "GEOMETRIC_OBSERVATION"
            fact_suffix = " (though the blocking piece can be challenged immediately)."
        elif promo_immediately_blocked:
            blockade_level = "BLOCKS_IMMEDIATE_PROMOTION"
            proof_status = "PROVEN"
            assertion_kind = "CAUSAL_EXPLANATION"
            evidence_level = "TACTICAL_EVENT"
            fact_suffix = " and blocks immediate promotion."
        else:
            blockade_level = "OCCUPIES_PROMOTION_SQUARE"
            proof_status = "SUPPORTED"
            assertion_kind = "COUNTERFACTUAL"
            evidence_level = "GEOMETRIC_OBSERVATION"
            fact_suffix = "."

        promo_name = chess.square_name(promo_sq)
        pawn_name = chess.square_name(pawn_sq)
        played_san = root.san(played_move)
        best_san = root.san(best_move)
        played_pv_san = _replay_san(root.fen(), verified.played_line, max_plies=6)
        best_pv_san = _replay_san(root.fen(), verified.best_line, max_plies=6)

        proof = CausalProofRecord(
            predicate=f"is_square_blockaded({promo_name}, {'white' if mover else 'black'})",
            root_result=False,
            played_after_result=False,
            best_after_result=True,
            root_delta="CREATED_BY_MOVE",
            proof_status=proof_status,  # type: ignore[arg-type]
            root_fen=root.fen(),
            played_move_uci=played_move.uci(),
            best_move_uci=best_move.uci(),
            supporting_pv_san=played_pv_san or best_pv_san,
            reason=f"{played_san} leaves {promo_name} unoccupied; {best_san} directly occupies {promo_name} ({blockade_level}).",
        )
        claim = ChessClaim(
            claim_id=f"blocks_promotion:best:0:{promo_name}",
            kind="blocks_promotion",
            relation="blocks_promotion",
            roles={
                "blocker": {
                    "color": "white" if mover == chess.WHITE else "black",
                    "piece": chess.piece_name(blocker_piece.piece_type),
                    "square": promo_name,
                },
                "pawn": {
                    "color": "white" if enemy == chess.WHITE else "black",
                    "piece": "pawn",
                    "square": pawn_name,
                },
            },
            event_fen=best_after.fen(),
            root_fen=root.fen(),
            position_index=1,
            ply_index=0,
            line="best",
            temporal_scope="immediate",
            causal_role="PREVENTED",
            move_san=best_san,
            move_uci=best_move.uci(),
            provenance={
                "source": "counterfactual_blockade",
                "depth": verified.pack.depth_reached,
                "pv": list(verified.best_line[:4]),
                "blockade_level": blockade_level,
                "blocker_vulnerable": blocker_vulnerable,
                "neutralizes_all_lines": False,
            },
            evidence_refs=[best_san, promo_name],
            certainty=0.98 if not blocker_vulnerable else 0.7,
            fact=f"{played_san} leaves the {promo_name} promotion square open; {best_san} places a {chess.piece_name(blocker_piece.piece_type)} directly on {promo_name}{fact_suffix}",
            assertion_kind=assertion_kind,  # type: ignore[arg-type]
            evidence_level=evidence_level,  # type: ignore[arg-type]
            causal_proof_status=proof_status,  # type: ignore[arg-type]
            causal_proof=proof,
            event_side="post",
            source_kind="COUNTERFACTUAL",
        )
        ok, _ = validate_claim(claim)
        return claim if ok else None
    return None


def _select_render_strategy(
    primary: ChessClaim | None,
    classification: str,
    *,
    has_positional_fact: bool = False,
) -> RenderStrategy:
    if classification == "FORCED":
        return "FORCED_MOVE"
    if primary is not None:
        if primary.causal_proof_status == "PROVEN" and primary.relation == "blocks_promotion":
            return "MISSED_DEFENSE"
        if primary.assertion_kind == "CAUSAL_EXPLANATION" and primary.causal_proof_status == "PROVEN":
            return "DIRECT_TACTIC"
        if primary.assertion_kind == "COUNTERFACTUAL" and primary.causal_proof_status == "SUPPORTED":
            return "COUNTERFACTUAL_DIFFERENCE"
        if (
            primary.causal_proof_status == "UNPROVEN"
            and primary.validated
            and primary.validation_status == "VERIFIED"
            and classification in {"BEST", "GREAT", "BRILLIANT", "EXCELLENT", "GOOD"}
            and primary.line == "played"
            and (
                primary.kind in {
                    "fork", "skewer", "discovered_check", "discovered_attack",
                    "double_check", "x_ray", "pin", "promotion_threat",
                    "forcing_attack", "sacrificial_fork",
                    "overloading", "deflection_decoy", "trapped_piece",
                    "zwischenzug", "attraction",
                }
                or primary.relation == "mates"
            )
        ):
            return "DIRECT_TACTIC"
    if has_positional_fact:
        return "POSITIONAL_OBSERVATION"
    return "EVIDENCE_INSUFFICIENT"


def compare_branches(
    verified: VerifiedPack,
    claims: list[ChessClaim],
) -> tuple[list[ChessClaim], CausalComparison]:
    """Compare verified observations across played and best branches without inventing causation."""
    root_fen = verified.pack.fen_before
    played_uci = verified.pack.move_uci
    best_uci = verified.best_line[0] if verified.best_line else None
    same_move = best_uci is not None and played_uci == best_uci

    verified_claims = [c for c in claims if c.validated and c.validation_status == "VERIFIED"]
    played_sigs = {claim_signature(c) for c in verified_claims if c.line == "played"}
    best_sigs = {claim_signature(c) for c in verified_claims if c.line == "best"}
    shared_sigs = played_sigs & best_sigs

    incidental_ids: list[str] = []
    prevented_ids: list[str] = []
    exposed_ids: list[str] = []

    blockade_claim = None if same_move else detect_promotion_blockade_claim(verified)
    if blockade_claim and blockade_claim.validated:
        verified_claims.append(blockade_claim)
        prevented_ids.append(blockade_claim.claim_id)

    has_played_promotion = any(
        c.line == "played" and c.kind in ("preexisting_promotion_threat", "promotion_threat", "supports_promotion", "actual_promotion")
        for c in verified_claims
    )

    for claim in verified_claims:
        if claim is blockade_claim:
            continue
        sig = claim_signature(claim)
        # Same exact verified relation on BOTH branches is INCIDENTAL unless context differs.
        if not same_move and sig in shared_sigs:
            claim.causal_role = "INCIDENTAL"
            claim.assertion_kind = "OBSERVATION"
            claim.causal_proof_status = "UNPROVEN"
            incidental_ids.append(claim.claim_id)
            continue

        # Preexisting threats already existed at root; never call them CREATED_BY_MOVE.
        if claim.kind == "preexisting_promotion_threat":
            claim.causal_role = "EXPOSED" if (claim.line == "played" and blockade_claim is not None) else "PREEXISTING"
            claim.assertion_kind = "COUNTERFACTUAL" if blockade_claim is not None else "OBSERVATION"
            claim.causal_proof_status = "SUPPORTED" if blockade_claim is not None else "UNPROVEN"
            if claim.causal_role == "EXPOSED":
                exposed_ids.append(claim.claim_id)
            continue

        # Immediate root mate is directly proven by terminal board checkmate.
        if claim.relation == "mates" and claim.ply_index == 0:
            claim.causal_role = "SUPPORTED_CAUSAL"
            claim.assertion_kind = "CAUSAL_EXPLANATION"
            claim.causal_proof_status = "PROVEN"
            continue

        # Do NOT infer causation from ply_index or branch name alone!
        # Delayed PV events remain DEMONSTRATED_LATER / COUNTERFACTUAL (SUPPORTED)
        # only when exclusive to one branch, else OBSERVATION (UNPROVEN).
        if not same_move and best_uci is not None:
            claim.assertion_kind = "COUNTERFACTUAL"
            claim.causal_proof_status = "SUPPORTED"
            if claim.line == "played":
                claim.causal_role = "EXPOSED" if claim.ply_index > 0 else "OBSERVED"
                if claim.causal_role == "EXPOSED":
                    exposed_ids.append(claim.claim_id)
            elif claim.line == "best":
                claim.causal_role = "PREVENTED"
                prevented_ids.append(claim.claim_id)
            else:
                claim.causal_role = "OBSERVED"
                claim.causal_proof_status = "UNPROVEN"
        else:
            claim.assertion_kind = "OBSERVATION"
            claim.causal_proof_status = "UNPROVEN"
            claim.causal_role = "OBSERVED"

    # Prefer strictly PROVEN causal claims over SUPPORTED counterfactuals over UNPROVEN observations.
    proof_rank = {"PROVEN": 0, "SUPPORTED": 1, "UNPROVEN": 2}
    primary = None
    if blockade_claim and has_played_promotion:
        primary = blockade_claim
    else:
        candidates = [
            c for c in verified_claims
            if c.causal_proof_status in ("PROVEN", "SUPPORTED")
            and c.causal_role not in ("INCIDENTAL", "REFUTED")
        ]
        if candidates:
            def _material_mag(c: ChessClaim) -> int:
                raw = c.provenance.get("material_swing", 0) if isinstance(c.provenance, dict) else 0
                return abs(raw) if isinstance(raw, (int, float)) else 0

            candidates.sort(key=lambda c: (
                proof_rank[c.causal_proof_status],
                c.relation != "mates",
                c.relation != "blocks_promotion",
                c.kind == "missed_capture" and any(
                    o.line == "played" and o.kind in ("hanging_piece", "bad_exchange")
                    and _material_mag(o) > _material_mag(c)
                    for o in candidates
                ),
                -_material_mag(c),
                c.ply_index,
                c.line != "played",
                -c.certainty,
            ))
            primary = candidates[0]

    comparison = CausalComparison(
        root_fen=root_fen,
        played_move_uci=played_uci,
        best_move_uci=best_uci,
        primary_relation=primary.causal_role if primary else "UNKNOWN",
        summary=primary.fact if primary else "",
        played_ply_index=primary.ply_index if primary else 0,
        trigger_move_san=primary.move_san or None if primary else None,
        evidence_status=verified.evidence_status,
        existed_before=bool(primary and primary.temporal_scope == "preexisting"),
        in_played=bool(primary and primary.line == "played") or (has_played_promotion and blockade_claim is not None),
        in_best=bool(primary and primary.line == "best"),
        incidental_claim_ids=incidental_ids,
        prevented_claim_ids=prevented_ids,
        exposed_claim_ids=exposed_ids,
        limitations=list(verified.warnings),
    )
    return verified_claims, comparison


def claim_matches_proof_line(
    claim: ChessClaim,
    root_fen: str,
    proof_line_uci: list[str],
    proof_line_source: str,
) -> bool:
    """Verify exact branch, ply_index, UCI move, and board state inside displayed proof line.

    Never relies on SAN string matching alone.
    """
    if claim.relation == "blocks_promotion" and claim.source_kind == "COUNTERFACTUAL":
        # Counterfactual blockade compares the played move against best_move at root.
        return bool(proof_line_uci)
    if claim.line != proof_line_source:
        return False
    if not proof_line_uci:
        return False
    if claim.event_side == "pre":
        if not (0 <= claim.ply_index <= len(proof_line_uci)):
            return False
    else:
        if not (0 <= claim.ply_index < len(proof_line_uci)):
            return False
    if claim.move_uci and claim.ply_index < len(proof_line_uci):
        if proof_line_uci[claim.ply_index] != claim.move_uci:
            return False
    # Reconstruct exact board position at event ply and confirm EPD matches.
    try:
        board = chess.Board(root_fen)
        event_board = chess.Board(claim.event_fen)
    except ValueError:
        return False
    limit = claim.ply_index if claim.event_side == "pre" else claim.ply_index + 1
    for uci in proof_line_uci[:limit]:
        try:
            mv = chess.Move.from_uci(uci)
            if mv not in board.legal_moves:
                return False
        except ValueError:
            return False
        board.push(mv)
    return board.epd() == event_board.epd()


def _is_causally_relevant_for_plan(
    claim: ChessClaim,
    *,
    classification: str,
    eligible_motif_keys: set[tuple[str, str, int]] | None,
    root_fen: str,
    proof_line_uci: list[str] | None,
    proof_line_source: str,
    played_move_uci: str,
) -> bool:
    """Separate verified motif existence from evidence that the motif explains the reviewed move."""
    if not claim.validated or claim.validation_status != "VERIFIED":
        return False
    if claim.causal_role in ("INCIDENTAL", "REFUTED"):
        return False

    # Check proof-line consistency whenever proof_line_uci is provided.
    if proof_line_uci is not None:
        if not claim_matches_proof_line(claim, root_fen, proof_line_uci, proof_line_source):
            return False

    # Proven direct outcomes (immediate mate or proven promotion blockade) are always relevant.
    if claim.causal_proof_status == "PROVEN" and claim.relation in ("mates", "blocks_promotion"):
        return True

    # On positive moves where played_move == best_move, compare_branches leaves verified
    # eligible tactics as UNPROVEN/OBSERVED because there is no distinct alternative branch.
    is_positive_same_move_tactic = (
        claim.causal_proof_status == "UNPROVEN"
        and classification in {"BEST", "GREAT", "BRILLIANT", "EXCELLENT", "GOOD"}
        and claim.line == "played"
        and eligible_motif_keys is not None
        and (claim.kind, claim.line, claim.ply_index) in eligible_motif_keys
    )
    if claim.causal_proof_status not in ("PROVEN", "SUPPORTED") and not is_positive_same_move_tactic:
        return False

    # Respect _select()'s beneficiary / EP-direction / significance eligibility filter when supplied.
    if eligible_motif_keys is not None and claim.relation != "blocks_promotion":
        if (claim.kind, claim.line, claim.ply_index) not in eligible_motif_keys:
            return False

    # Guard against incidental delayed geometric pins on distant PV moves.
    # The mere existence of an earlier check somewhere in the PV is NOT proof of
    # a causal connection to a later pin.
    if claim.kind == "pin" and claim.ply_index >= 3:
        is_positive = classification in {"BOOK", "GOOD", "EXCELLENT", "BEST", "GREAT", "BRILLIANT"}
        if is_positive:
            return False
        # Reject distant pins (ply >= 5) outright as primary explanations; they lack
        # a direct causal link to the reviewed move (e.g. P3-RB-1 Qc7 ply-8 pin,
        # P3-RB-2 Kh8 ply-7 pin in best line).
        if claim.ply_index >= 5:
            return False
        # For ply 3-4 pins on negative moves, require a direct forcing link
        # (a check or capture in the immediately preceding 1-2 plies leading into
        # the pin), rejecting quiet opening transpositions (e.g. P3-RB-3 1...e5 -> Bb4).
        if not proof_line_uci or len(proof_line_uci) <= claim.ply_index:
            return False
        try:
            probe = chess.Board(root_fen)
            immediately_forcing = False
            for i, uci in enumerate(proof_line_uci[: claim.ply_index + 1]):
                mv = chess.Move.from_uci(uci)
                if mv not in probe.legal_moves:
                    return False
                is_cap = probe.is_capture(mv)
                probe.push(mv)
                if i in (claim.ply_index - 2, claim.ply_index - 1) and (probe.is_check() or is_cap):
                    immediately_forcing = True
            if not immediately_forcing:
                return False
        except ValueError:
            return False

    # On positive BOOK/GOOD moves, only keep genuinely immediate or high-impact tactics
    # (never incidental delayed hanging pieces or quiet pins far down the line).
    if classification == "BOOK" and claim.ply_index >= 2:
        return False

    return True


def build_coaching_plan(
    verified: VerifiedPack,
    claims: list[ChessClaim],
    comparison: CausalComparison,
    *,
    preferred_san: str,
    proof_line_san: list[str],
    classification: str,
    mover: str,
    played_san: str,
    opening_name: str | None = None,
    named_line: str | None = None,
    fallback_fact: str = "",
    tactic_headline: str = "",
    verified_lesson: str = "",
    escape_summary: str = "",
    prior_defender_note: str = "",
    weak_square_note: str = "",
    better_move_note: str = "",
    key_reply_text: str = "",
    has_positional_fact: bool = False,
    eligible_motif_keys: set[tuple[str, str, int]] | None = None,
    proof_line_source: str = "played",
    proof_line_uci: list[str] | None = None,
) -> CoachingPlan:
    """Select the primary CoachingPlan strictly from verified, relevant, proof-line-consistent claims."""
    proof_rank = {"PROVEN": 0, "SUPPORTED": 1, "UNPROVEN": 2}
    resolved_proof_uci = list(proof_line_uci) if proof_line_uci is not None else (
        list(verified.best_line[:len(proof_line_san)]) if proof_line_source == "best"
        else list(verified.played_line[:len(proof_line_san)])
    )
    actionable = [
        c for c in claims
        if _is_causally_relevant_for_plan(
            c,
            classification=classification,
            eligible_motif_keys=eligible_motif_keys,
            root_fen=verified.pack.fen_before,
            proof_line_uci=resolved_proof_uci if proof_line_uci is not None else None,
            proof_line_source=proof_line_source,
            played_move_uci=verified.pack.move_uci,
        )
    ]
    def _claim_material_mag(c: ChessClaim) -> int:
        raw = c.provenance.get("material_swing", 0) if isinstance(c.provenance, dict) else 0
        return abs(raw) if isinstance(raw, (int, float)) else 0

    # Snapshot before sort: Python clears the list during list.sort(key=...).
    double_check_keys = {
        (o.line, o.ply_index) for o in actionable if o.kind == "double_check"
    }
    max_played_loss_mag = max(
        (
            _claim_material_mag(o)
            for o in actionable
            if o.line == "played" and o.kind in ("hanging_piece", "bad_exchange")
        ),
        default=0,
    )
    actionable.sort(key=lambda c: (
        proof_rank[c.causal_proof_status],
        c.relation != "mates",
        c.relation != "blocks_promotion",
        c.kind == "missed_capture" and max_played_loss_mag > _claim_material_mag(c),
        -_claim_material_mag(c),
        c.kind in ("overloading", "deflection_decoy"),
        c.ply_index,
        c.line != "played",
        c.kind == "discovered_check" and (c.line, c.ply_index) in double_check_keys,
        -c.certainty,
    ))
    primary = actionable[0] if actionable else None
    supporting = [c for c in actionable if c is not primary][:2]
    strategy = _select_render_strategy(primary, classification, has_positional_fact=has_positional_fact)
    effective_source = primary.line if (primary is not None and primary.line in ("played", "best")) else proof_line_source
    return CoachingPlan(
        plan_id=f"plan:{verified.pack.fen_before[:16]}:{verified.pack.move_uci}:{primary.claim_id if primary else 'none'}:{strategy}",
        primary_claim=primary,
        supporting_claims=supporting,
        causal_comparison=comparison,
        preferred_san=preferred_san,
        proof_line_san=list(proof_line_san),
        evidence_status=verified.evidence_status,
        limitations=list(verified.warnings),
        classification=classification,
        mover=mover,  # type: ignore[arg-type]
        played_san=played_san,
        opening_name=opening_name,
        named_line=named_line,
        render_strategy=strategy,
        fallback_fact=fallback_fact,
        tactic_headline=tactic_headline,
        verified_lesson=verified_lesson,
        escape_summary=escape_summary,
        prior_defender_note=prior_defender_note,
        weak_square_note=weak_square_note,
        better_move_note=better_move_note,
        key_reply_text=key_reply_text,
        proof_line_source=effective_source,  # type: ignore[arg-type]
        proof_line_uci=resolved_proof_uci,
        cache_version="v4",
    )

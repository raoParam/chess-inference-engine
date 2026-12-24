"""Paired-branch counterfactual comparator and claim-first coaching-plan selector.

Replaces post-hoc claim annotation with genuine paired-branch comparison:
1. Check whether each verified claim already existed on the root board.
2. Match claims across `played` and `best` branches by canonical role signature.
3. Mark identical tactics occurring on both branches as INCIDENTAL.
4. Detect promotion-square blockades (e.g. `Rd8` blockading `d8`) as PREVENTED.
5. Select the primary coaching claim strictly from supported causal claims.
"""

from __future__ import annotations

import chess

from backend.evidence.claims import claim_signature, validate_claim
from backend.evidence.types import CausalComparison, ChessClaim, CoachingPlan, VerifiedPack


def detect_promotion_blockade_claim(verified: VerifiedPack) -> ChessClaim | None:
    """Detect whether the best move directly blockades an opponent pawn on the 7th/2nd rank."""
    if not verified.best_line:
        return None
    root = chess.Board(verified.pack.fen_before)
    mover = root.turn
    enemy = not mover
    best_uci = verified.best_line[0]
    try:
        best_move = chess.Move.from_uci(best_uci)
        if best_move not in root.legal_moves:
            return None
    except ValueError:
        return None

    # Find enemy pawns already sitting one step from promotion before the move.
    target_rank = 1 if enemy == chess.BLACK else 6
    for pawn_sq in root.pieces(chess.PAWN, enemy):
        if chess.square_rank(pawn_sq) != target_rank:
            continue
        promo_sq = chess.square(
            chess.square_file(pawn_sq),
            0 if enemy == chess.BLACK else 7,
        )
        # Either the best move occupies the promotion square (blockade, e.g. Rd8)
        # or directly captures the passed pawn on the 7th/2nd rank.
        if best_move.to_square == promo_sq:
            after = root.copy(stack=False)
            after.push(best_move)
            blocker_piece = after.piece_at(promo_sq)
            if blocker_piece is None or blocker_piece.color != mover:
                continue
            promo_name = chess.square_name(promo_sq)
            pawn_name = chess.square_name(pawn_sq)
            san = root.san(best_move)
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
                event_fen=after.fen(),
                root_fen=root.fen(),
                position_index=1,
                ply_index=0,
                line="best",
                temporal_scope="immediate",
                causal_role="PREVENTED",
                move_san=san,
                move_uci=best_uci,
                provenance={"source": "counterfactual_blockade", "depth": verified.pack.depth_reached},
                evidence_refs=[san, promo_name],
                certainty=0.98,
                fact=f"{san} blockades the {promo_name} promotion square against the {pawn_name} pawn.",
            )
            validate_claim(claim)
            return claim
    return None


def compare_branches(
    verified: VerifiedPack,
    claims: list[ChessClaim],
) -> tuple[list[ChessClaim], CausalComparison]:
    """Compare verified claims across played and best branches and assign causal status."""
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
        # Same exact tactic/roles appearing on BOTH branches cannot explain why one move differs.
        if not same_move and sig in shared_sigs:
            claim.causal_role = "INCIDENTAL"
            incidental_ids.append(claim.claim_id)
            continue

        if claim.kind in ("preexisting_promotion_threat",) and claim.line == "played":
            if blockade_claim is not None:
                claim.causal_role = "EXPOSED"
                exposed_ids.append(claim.claim_id)
            else:
                claim.causal_role = "PREEXISTING"
            continue

        if claim.line == "played":
            if claim.ply_index == 0:
                claim.causal_role = "SUPPORTED_CAUSAL"
            elif claim.kind in ("promotion_threat", "supports_promotion", "actual_promotion") and blockade_claim is not None:
                claim.causal_role = "EXPOSED"
                exposed_ids.append(claim.claim_id)
            elif claim.ply_index >= 2:
                claim.causal_role = "ENABLED"
            else:
                claim.causal_role = "EXPOSED" if claim.kind != "mate_played" else "SUPPORTED_CAUSAL"
                if claim.causal_role == "EXPOSED":
                    exposed_ids.append(claim.claim_id)
        elif claim.line == "best":
            claim.causal_role = "PREVENTED" if not same_move else "SUPPORTED_CAUSAL"
            if claim.causal_role == "PREVENTED":
                prevented_ids.append(claim.claim_id)
        else:
            claim.causal_role = "OBSERVED"

    # Prefer the verified blockade claim when the played line allows promotion.
    primary = None
    if blockade_claim and has_played_promotion:
        primary = blockade_claim
    else:
        candidates = [
            c for c in verified_claims
            if c.causal_role in ("SUPPORTED_CAUSAL", "PREVENTED", "EXPOSED", "ENABLED")
        ]
        if candidates:
            candidates.sort(key=lambda c: (
                c.relation != "mates",
                c.relation != "blocks_promotion",
                c.kind not in ("promotion_threat", "preexisting_promotion_threat", "supports_promotion"),
                c.causal_role not in ("SUPPORTED_CAUSAL", "PREVENTED"),
                c.ply_index,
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
) -> CoachingPlan:
    """Select the primary CoachingPlan strictly from verified causal claims."""
    actionable = [
        c for c in claims
        if c.validated and c.causal_role in ("SUPPORTED_CAUSAL", "PREVENTED", "EXPOSED", "ENABLED")
    ]
    actionable.sort(key=lambda c: (
        c.relation != "mates",
        c.relation != "blocks_promotion",
        c.kind not in ("promotion_threat", "preexisting_promotion_threat", "supports_promotion"),
        c.causal_role not in ("SUPPORTED_CAUSAL", "PREVENTED"),
        c.ply_index,
        -c.certainty,
    ))
    primary = actionable[0] if actionable else None
    supporting = [c for c in actionable if c is not primary][:2]
    return CoachingPlan(
        plan_id=f"plan:{verified.pack.fen_before[:16]}:{verified.pack.move_uci}:{primary.claim_id if primary else 'none'}",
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
        cache_version="v3",
    )

"""Causal Chain Builder.

Layer: Layer 3 — Classification / Reasoning
Responsibility: Transforms objective position delta observations, matched concepts,
and evaluation shifts into a sequential, causal chain of human-readable reasoning steps.
"""

from typing import List, Optional, Tuple

from backend.explanation.refutation import continuation_facts, refutation_facts
from backend.models import ConceptMatch, PositionDelta, StockfishResult


def _format_attacker(raw_attacker: str) -> str:
    """Formats an attacker identifier (e.g. 'black_knight_f6') into readable text (e.g. 'Knight on f6')."""
    parts = raw_attacker.split("_")
    if len(parts) >= 3:
        piece = parts[1].capitalize()
        square = parts[2]
        return f"{piece} on {square}"
    if len(parts) == 2:
        return f"{parts[0].capitalize()} {parts[1]}"
    return raw_attacker.capitalize()


def build_reasoning_chain(
    delta: PositionDelta,
    concepts: List[ConceptMatch],
    classification: str,
    stockfish_before: StockfishResult,
    stockfish_after: StockfishResult,
    eval_delta: float,
    fen_before: Optional[str] = None,
    cause_facts: Optional[Tuple[List[str], List[str]]] = None,
) -> List[str]:
    """Builds an ordered list of human-readable causal reasoning steps.

    Inputs:
        delta: PositionDelta observations.
        concepts: Matched chess concepts.
        classification: Move classification string (e.g. 'BLUNDER', 'BEST').
        stockfish_before: Stockfish metrics prior to move.
        stockfish_after: Stockfish metrics after move.
        eval_delta: Evaluation change in pawns.
        fen_before: Optional FEN string prior to the move.
        cause_facts: Optional verified refutation and best move facts.

    Outputs:
        List[str]: Ordered causal reasoning steps (capped at 10 items).

    Design rules:
        - Plain English, one sentence per step.
        - Articulates what changed, why the move worked or failed, and what opponent can do next.
        - Derived strictly from factual data without speculation.
        - Never mention centipawns; always format as pawns.
        - Never use raw UCI move strings in explanations.
    """
    steps: List[str] = []

    # 1. Piece Movement (always included)
    piece_cap = delta.piece_moved.capitalize()
    steps.append(f"{piece_cap} moved from {delta.from_square} to {delta.to_square}")

    # 2. Capture details
    if delta.captured_piece:
        steps.append(f"Captured the {delta.captured_piece} on {delta.to_square}")

    # 3. New Attackers on moved piece
    if delta.moved_piece_attacked and delta.new_attackers_on_moved_piece:
        attacker_desc = _format_attacker(delta.new_attackers_on_moved_piece[0])
        steps.append(f"{attacker_desc} now attacks the {delta.piece_moved} on {delta.to_square}")

    # 4. Defender Count
    if delta.moved_piece_defender_count_after == 0 and delta.moved_piece_attacked:
        steps.append(f"The {delta.piece_moved} has no defenders on {delta.to_square}")

    # 5. Friendly pieces losing defenders
    if delta.pieces_losing_defenders:
        item = delta.pieces_losing_defenders[0]
        steps.append(f"This move left {item['piece']} on {item['square']} with fewer defenders")

    # 6. Tactical patterns created: Skewers, Forks, Pins
    skewers = getattr(delta, "skewers_created", [])
    if skewers:
        steps.append(f"The {delta.piece_moved} skewers aligned enemy pieces")
    elif delta.forks_created:
        steps.append(f"The {delta.piece_moved} now attacks multiple targets simultaneously")
    if delta.pins_created:
        steps.append("A pin was created restricting enemy piece movement")

    # 7. Check delivered
    if delta.is_check:
        steps.append("The move delivers check")

    # 8. Pawn structure impact
    if delta.new_passed_pawns:
        steps.append(f"Created a passed pawn on {delta.new_passed_pawns[0]}")
    elif delta.new_isolated_pawns:
        steps.append(f"Leaves an isolated pawn on {delta.new_isolated_pawns[0]}")

    # 9. Opponent's refutation / What opponent can do next
    is_suboptimal = classification.upper() in ("BLUNDER", "MISTAKE", "INACCURACY", "MISS")
    if is_suboptimal:
        if cause_facts is None and fen_before and stockfish_after.pv:
            cause_facts = refutation_facts(fen_before, delta.move_uci, stockfish_after.pv, stockfish_before.pv)
        if cause_facts and cause_facts[0]:
            # Add up to 2 key refutation facts
            for ref_fact in cause_facts[0][:2]:
                steps.append(ref_fact)
    elif classification.upper() in ("BRILLIANT", "GREAT", "BEST", "EXCELLENT"):
        if fen_before and stockfish_after.pv:
            c_facts = continuation_facts(fen_before, delta.move_uci, stockfish_after.pv)
            if c_facts:
                steps.append(c_facts[0])

    # Truncate intermediate observations to 8 steps to ensure evaluation and classification fit in <= 10 steps
    final_steps = steps[:8]

    # Evaluation Shift (always included)
    final_steps.append(
        f"Evaluation: {stockfish_before.eval:+.1f} → {stockfish_after.eval:+.1f} ({eval_delta:+.1f} pawns)"
    )

    # Classification Result (always included)
    final_steps.append(f"Classification: {classification}")

    return final_steps

    return steps[:10]

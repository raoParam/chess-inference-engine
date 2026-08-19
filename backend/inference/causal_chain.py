"""Causal Chain Builder.

Layer: Layer 3 — Classification / Reasoning
Responsibility: Transforms objective position delta observations, matched concepts,
and evaluation shifts into a sequential, causal chain of human-readable reasoning steps.
"""

from typing import List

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
) -> List[str]:
    """Builds an ordered list of human-readable causal reasoning steps.

    Inputs:
        delta: PositionDelta observations.
        concepts: Matched chess concepts.
        classification: Move classification string (e.g. 'BLUNDER', 'BEST').
        stockfish_before: Stockfish metrics prior to move.
        stockfish_after: Stockfish metrics after move.

    Outputs:
        List[str]: Ordered causal reasoning steps (capped at 10 items).

    Design rules:
        - Plain English, one sentence per step.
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

    # 6. Forks created
    if delta.forks_created:
        steps.append(f"The {delta.piece_moved} now attacks multiple targets simultaneously")

    # 7. Pins created
    if delta.pins_created:
        steps.append("A pin was created restricting enemy piece movement")

    # 8. Check delivered
    if delta.is_check:
        steps.append("The move delivers check")

    # 9. Evaluation Shift (always included)
    eval_delta = stockfish_after.eval - stockfish_before.eval
    steps.append(
        f"Evaluation: {stockfish_before.eval:+.1f} → {stockfish_after.eval:+.1f} ({eval_delta:+.1f} pawns)"
    )

    # 10. Classification Result (always included)
    steps.append(f"Classification: {classification}")

    return steps[:10]

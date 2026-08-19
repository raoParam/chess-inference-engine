"""Unit tests for backend data models.

Layer: Testing
Responsibility: Verifies that all dataclasses and Pydantic schemas can be instantiated
with representative chess data and serialized to JSON without error.
"""

import json
import os
import sys
from dataclasses import asdict

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.models import (
    PositionDelta,
    PositionDeltaSchema,
    StockfishResult,
    StockfishResultSchema,
    ConceptMatch,
    ConceptMatchSchema,
    MoveAnalysis,
    MoveAnalysisSchema,
    GameAnalysisSummary,
    GameAnalysisSummarySchema,
)


def test_position_delta_instantiation_and_serialization() -> None:
    """Tests PositionDelta dataclass and Pydantic schema serialization."""
    delta_dict = {
        "move_uci": "d1h5",
        "move_san": "Qh5",
        "color": "white",
        "piece_moved": "queen",
        "from_square": "d1",
        "to_square": "h5",
        "captured_piece": None,
        "new_attackers_on_moved_piece": ["black_knight_f6"],
        "removed_attackers_on_moved_piece": [],
        "new_pieces_attacked_by_move": ["black_pawn_e5", "black_pawn_f7"],
        "removed_pieces_attacked_by_move": [],
        "pieces_losing_defenders": [{"piece": "pawn", "square": "d2", "before": 2, "after": 1}],
        "pieces_gaining_defenders": [],
        "opened_files": [],
        "closed_files": [],
        "opened_diagonals": ["d1-h5"],
        "closed_diagonals": [],
        "mobility_delta": 4,
        "king_safety_delta": 0,
        "material_delta": 0,
        "pins_created": [],
        "forks_created": [],
        "discoveries_created": [],
        "checks_available": False,
        "moved_piece_attacked": True,
        "moved_piece_attacker_value": 3,
        "moved_piece_defender_count_after": 0,
        "piece_moved_value": 9,
        "new_isolated_pawns": [],
        "new_doubled_pawns": [],
        "new_passed_pawns": [],
        "castling_rights_changed": False,
        "is_check": False,
        "is_castling": False,
        "is_en_passant": False,
        "is_promotion": False,
    }

    # Test Dataclass
    dc = PositionDelta(**delta_dict)
    dc_json = json.dumps(asdict(dc))
    assert dc.move_san == "Qh5"
    assert "black_knight_f6" in dc_json

    # Test Pydantic Schema
    schema = PositionDeltaSchema(**delta_dict)
    schema_json = schema.model_dump_json()
    assert schema.move_uci == "d1h5"
    assert "black_knight_f6" in schema_json


def test_stockfish_result_and_concept_match() -> None:
    """Tests StockfishResult and ConceptMatch models."""
    # Stockfish
    sf_dc = StockfishResult(eval=+0.8, best_move="Nf3", pv=["Nf3", "Nc6"], depth=20, mate_in=None)
    sf_schema = StockfishResultSchema(eval=+0.8, best_move="Nf3", pv=["Nf3", "Nc6"], depth=20)
    assert sf_schema.model_dump()["eval"] == 0.8

    # Concept Match
    cm_dc = ConceptMatch(
        concept_id="hanging_piece",
        confidence="high",
        evidence=["piece_attacked == true", "defender_count_after == 0"],
        disqualifiers_present=[],
    )
    cm_schema = ConceptMatchSchema(
        concept_id="hanging_piece",
        confidence="high",
        evidence=["piece_attacked == true", "defender_count_after == 0"],
    )
    assert cm_schema.model_dump()["confidence"] == "high"


def test_move_and_game_analysis() -> None:
    """Tests MoveAnalysis and GameAnalysisSummary models."""
    delta_dict = {
        "move_uci": "d1h5",
        "move_san": "Qh5",
        "color": "white",
        "piece_moved": "queen",
        "from_square": "d1",
        "to_square": "h5",
        "captured_piece": None,
        "new_attackers_on_moved_piece": ["black_knight_f6"],
        "removed_attackers_on_moved_piece": [],
        "new_pieces_attacked_by_move": [],
        "removed_pieces_attacked_by_move": [],
        "pieces_losing_defenders": [],
        "pieces_gaining_defenders": [],
        "opened_files": [],
        "closed_files": [],
        "opened_diagonals": [],
        "closed_diagonals": [],
        "mobility_delta": 4,
        "king_safety_delta": 0,
        "material_delta": 0,
        "pins_created": [],
        "forks_created": [],
        "discoveries_created": [],
        "checks_available": False,
        "moved_piece_attacked": True,
        "moved_piece_attacker_value": 3,
        "moved_piece_defender_count_after": 0,
        "piece_moved_value": 9,
        "new_isolated_pawns": [],
        "new_doubled_pawns": [],
        "new_passed_pawns": [],
        "castling_rights_changed": False,
        "is_check": False,
        "is_castling": False,
        "is_en_passant": False,
        "is_promotion": False,
    }
    delta = PositionDelta(**delta_dict)
    concept = ConceptMatch(
        concept_id="hanging_piece",
        confidence="high",
        evidence=["piece_attacked == true"],
    )

    move_analysis = MoveAnalysis(
        move_san="Qh5",
        move_uci="d1h5",
        classification="BLUNDER",
        eval_before=0.8,
        eval_after=-3.5,
        eval_delta=-4.3,
        best_move="Nf3",
        best_move_explanation="Develops a piece",
        continuation=["Nxh5"],
        position_delta=delta,
        concepts_matched=[concept],
        reasoning_chain=["Queen moved to h5", "Attacked by knight", "BLUNDER"],
        explanation="Your queen is hanging.",
        lesson="Look before you leap.",
        explanation_source="template",
        player_level="intermediate",
    )

    # Convert to Pydantic
    delta_schema = PositionDeltaSchema(**delta_dict)
    concept_schema = ConceptMatchSchema(
        concept_id="hanging_piece",
        confidence="high",
        evidence=["piece_attacked == true"],
    )
    move_schema = MoveAnalysisSchema(
        move_san=move_analysis.move_san,
        move_uci=move_analysis.move_uci,
        classification=move_analysis.classification,
        eval_before=move_analysis.eval_before,
        eval_after=move_analysis.eval_after,
        eval_delta=move_analysis.eval_delta,
        best_move=move_analysis.best_move,
        best_move_explanation=move_analysis.best_move_explanation,
        continuation=move_analysis.continuation,
        position_delta=delta_schema,
        concepts_matched=[concept_schema],
        reasoning_chain=move_analysis.reasoning_chain,
        explanation=move_analysis.explanation,
        lesson=move_analysis.lesson,
        explanation_source=move_analysis.explanation_source,
        player_level=move_analysis.player_level,
    )

    game_summary = GameAnalysisSummary(
        total_blunders=1,
        total_mistakes=0,
        total_inaccuracies=0,
        key_moments=[move_analysis],
        recurring_weaknesses=["premature_queen_development"],
    )

    game_summary_schema = GameAnalysisSummarySchema(
        total_blunders=1,
        total_mistakes=0,
        total_inaccuracies=0,
        key_moments=[move_schema],
        recurring_weaknesses=["premature_queen_development"],
    )

    serialized = game_summary_schema.model_dump_json()
    assert "premature_queen_development" in serialized
    assert "BLUNDER" in serialized
    print("All model tests passed successfully!")


if __name__ == "__main__":
    test_position_delta_instantiation_and_serialization()
    test_stockfish_result_and_concept_match()
    test_move_and_game_analysis()

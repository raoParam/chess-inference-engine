"""Unit tests for the Concept Matcher engine.

Layer: Testing
Responsibility: Validates that concept_matcher.py correctly reads declarative JSON definitions,
evaluates PositionDelta and StockfishResult facts, and produces accurate ConceptMatch results.
"""

import os
import sys
import unittest

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import chess
from backend.engine.position_delta import compute_position_delta
from backend.inference.concept_matcher import evaluate_condition, match_concepts
from backend.models import ConceptMatch, PositionDelta, StockfishResult


class TestConceptMatcher(unittest.TestCase):
    """Test suite for Concept Matcher layer."""

    def test_evaluate_condition_types(self) -> None:
        """Tests condition evaluator with bools, ints, lists, field comparisons, and Stockfish."""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        delta = compute_position_delta(fen_before, "d1h5")
        sf_blunder = StockfishResult(eval=-2.5, best_move="Nf3", pv=["Nf3"], depth=20)
        sf_sacrifice = StockfishResult(eval=+3.0, best_move="d1h5", pv=["d1h5"], depth=20)

        # Bool evaluation
        self.assertTrue(evaluate_condition("moved_piece_attacked == true", delta, sf_blunder))
        self.assertFalse(evaluate_condition("moved_piece_attacked == false", delta, sf_blunder))

        # Int evaluation
        self.assertTrue(evaluate_condition("moved_piece_defender_count_after == 0", delta, sf_blunder))
        self.assertFalse(evaluate_condition("moved_piece_defender_count_after > 0", delta, sf_blunder))

        # List evaluation
        self.assertTrue(evaluate_condition("new_attackers_on_moved_piece > 0", delta, sf_blunder))
        self.assertFalse(evaluate_condition("forks_created > 0", delta, sf_blunder))

        # Field-to-field comparison (attacker value 3 < queen value 9)
        self.assertTrue(evaluate_condition("moved_piece_attacker_value < piece_moved_value", delta, sf_blunder))

        # Stockfish special condition
        self.assertFalse(evaluate_condition("stockfish_eval_positive_after", delta, sf_blunder))
        self.assertTrue(evaluate_condition("stockfish_eval_positive_after", delta, sf_sacrifice))

    def test_qh5_hanging_queen_scenario(self) -> None:
        """Tests that Qh5 when attacked by Nf6 matches hanging_piece with high confidence."""
        # 1. e4 e5 (Black has Nf6 out), White plays 3. Qh5
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        delta = compute_position_delta(fen_before, "d1h5")
        sf = StockfishResult(eval=-2.0, best_move="d2d4", pv=["d2d4"], depth=20)

        matches = match_concepts(delta, sf)
        matched_ids = [m.concept_id for m in matches]

        self.assertIn("hanging_piece", matched_ids)
        hanging_match = next(m for m in matches if m.concept_id == "hanging_piece")
        self.assertEqual(hanging_match.confidence, "high")
        self.assertEqual(hanging_match.disqualifiers_present, [])

        # Also matches premature_queen_movement
        self.assertIn("premature_queen_movement", matched_ids)

    def test_bc4_developing_bishop_scenario(self) -> None:
        """Tests that 2. Bc4 matches develops_piece and NOT hanging_piece."""
        # 1. e4 e5 2. Bc4
        fen_before = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
        delta = compute_position_delta(fen_before, "f1c4")
        sf = StockfishResult(eval=+0.3, best_move="f1c4", pv=["f1c4"], depth=20)

        matches = match_concepts(delta, sf)
        matched_ids = [m.concept_id for m in matches]

        self.assertIn("develops_piece", matched_ids)
        self.assertNotIn("hanging_piece", matched_ids)

    def test_fork_scenario(self) -> None:
        """Tests knight fork matching fork concept."""
        # White knight on e6 forks King on e8 and Rook on a8
        board_before = chess.Board("r3k2r/pppppppp/4N3/8/8/8/PPPPPPPP/RNBQKB1R w KQkq - 0 1")
        fen_before = board_before.fen()
        delta = compute_position_delta(fen_before, "e6c7")
        sf = StockfishResult(eval=+4.5, best_move="e6c7", pv=["e6c7"], depth=20)

        matches = match_concepts(delta, sf)
        matched_ids = [m.concept_id for m in matches]

        self.assertIn("fork", matched_ids)
        fork_match = next(m for m in matches if m.concept_id == "fork")
        self.assertEqual(fork_match.confidence, "high")

    def test_sacrifice_scenario_demotes_hanging_piece(self) -> None:
        """Tests that a sound tactical sacrifice with positive Stockfish eval demotes hanging_piece confidence to low."""
        # White places piece on attacked square with 0 defenders, but Stockfish eval is strongly positive (+3.0)
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        delta = compute_position_delta(fen_before, "d1h5")
        sf_sound_sacrifice = StockfishResult(eval=+3.0, best_move="d1h5", pv=["d1h5"], depth=20)

        matches = match_concepts(delta, sf_sound_sacrifice)
        matched_ids = [m.concept_id for m in matches]

        self.assertIn("hanging_piece", matched_ids)
        hanging_match = next(m for m in matches if m.concept_id == "hanging_piece")
        # Disqualifier stockfish_eval_positive_after was met -> demoted to low confidence
        self.assertEqual(hanging_match.confidence, "low")
        self.assertIn("stockfish_eval_positive_after", hanging_match.disqualifiers_present)


if __name__ == "__main__":
    unittest.main()

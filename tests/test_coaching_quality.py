"""Unit and integration tests for Chess Coaching Quality & Tactical/Positional Scenarios.

Layer: Testing — Phase E
Responsibility: Verifies:
1. Accurate move classifications based on expected points (win probability).
2. Tactical concept detection (skewer, fork, pin, discovered attack, hanging piece).
3. Positional concept detection (passed pawn, isolated pawn, weakened king shelter).
4. Causal explanations articulating what changed, why the move failed/worked, and what opponent can do next.
5. Evidence grounding and deterministic template fallback.
"""

import os
import sys
import unittest

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.api.routes.analyze import execute_move_analysis_pipeline
from backend.engine.position_delta import compute_position_delta
from backend.explanation.refutation import continuation_facts, refutation_facts
from backend.explanation.template_generator import generate_explanation
from backend.inference.causal_chain import build_reasoning_chain
from backend.inference.classifier import classify_move, expected_points
from backend.inference.concept_matcher import match_concepts
from backend.models import ConceptMatch, PositionDelta, StockfishResult


class TestCoachingQuality(unittest.TestCase):
    """Test suite validating coaching quality, inference depth, and causal refutations."""

    def test_skewer_detection_and_coaching(self) -> None:
        """Tests that a slider attacking through a piece to a piece behind it is detected as a skewer."""
        # White Bishop on a3 attacks Black King on c5, with Black Rook on e7 behind it along the diagonal.
        # FEN before: 8/4r3/8/2k5/8/8/8/B3K3 w - - 0 1
        # Move: a1c3? Wait, from a1 along diagonal: b2, c3, d4, e5, f6, g7, h8.
        # Let's set: White Bishop on a1, Black King on d4, Black Rook on g7.
        # Move is Bb2+ (a1b2):
        # From b2 along diagonal: c3, d4 (Black King), e5, f6, g7 (Black Rook).
        fen_before = "8/6r1/8/8/3k4/8/8/B3K3 w - - 0 1"
        delta = compute_position_delta(fen_before, "a1b2")

        self.assertTrue(len(delta.skewers_created) > 0, "Expected a skewer to be detected")
        self.assertTrue(delta.is_check, "Expected move to give check")

        sf_after = StockfishResult(eval=+5.0, best_move="d4e5", pv=["d4e5", "b2g7"], depth=15)
        concepts = match_concepts(delta, sf_after, fen_before=fen_before)
        matched_ids = [c.concept_id for c in concepts]
        self.assertIn("skewer", matched_ids, "Expected 'skewer' concept to be matched")

        explanation, lesson = generate_explanation(
            concepts=concepts,
            delta=delta,
            stockfish=sf_after,
            classification="BEST",
            eval_delta=+3.0,
            player_level="intermediate",
            fen_before=fen_before,
        )
        self.assertIn("skewer", explanation.lower())
        self.assertIn("b2", explanation)
        self.assertTrue(len(lesson) > 0)

    def test_passed_pawn_concept_and_coaching(self) -> None:
        """Tests that pushing a pawn into a passed pawn is detected and explained."""
        # White pawn on e4 with no Black pawns on d, e, or f files.
        # FEN: 4k3/8/8/8/4P3/8/8/4K3 w - - 0 1. Move: e4e5.
        fen_before = "4k3/8/8/8/4P3/8/8/4K3 w - - 0 1"
        delta = compute_position_delta(fen_before, "e4e5")

        self.assertTrue(len(delta.new_passed_pawns) > 0, "Expected new passed pawn on e5")
        self.assertIn("e5", delta.new_passed_pawns)

        sf_after = StockfishResult(eval=+2.5, best_move="e4e5", pv=["e4e5"], depth=15)
        concepts = match_concepts(delta, sf_after, fen_before=fen_before)
        matched_ids = [c.concept_id for c in concepts]
        self.assertIn("passed_pawn", matched_ids, "Expected 'passed_pawn' concept to be matched")

        explanation, lesson = generate_explanation(
            concepts=concepts,
            delta=delta,
            stockfish=sf_after,
            classification="BEST",
            eval_delta=+0.5,
            player_level="beginner",
            fen_before=fen_before,
        )
        self.assertIn("passed pawn", explanation.lower())
        self.assertIn("promote", lesson.lower())

    def test_isolated_pawn_concession_concept(self) -> None:
        """Tests that creating an isolated pawn is detected as a positional concept."""
        # White pawns on a2 and c2. White plays c2c4. Wait, c4 still has no b-pawn, but a2 and c4 are both isolated.
        # Let's say White has only one pawn on d4, moved from d3, with no c or e pawns.
        fen_before = "4k3/8/8/8/8/3P4/8/4K3 w - - 0 1"
        delta = compute_position_delta(fen_before, "d3d4")
        # On d3, pawn was already isolated.
        # What about pawn capturing away from friendly pawn:
        # e.g., Pawns on b2, c3. White plays c3d4 (capturing e.g. a black knight). Now b2 has no c-pawn, but b2 still has an a-pawn?
        # If White has pawns on f2, g2, h2. Black plays e.g. fxg6 leaving isolated h-pawn.
        # Let's test with Black having pawn on h7, g7 captures on f6 (g7xf6). Now h7 has no g-pawn.
        fen_before_iso = "4k3/7p/5p2/8/8/8/8/4K3 b - - 0 1"
        # In this position, Black has pawn on h7 and f6. No g-pawn. Both f6 and h7 are isolated!
        # If before: pawn was on g7, Black played g7xf6.
        fen_before_cap = "4k3/6pp/8/5n2/8/8/8/4K3 b - - 0 1"
        # Black has g7 and h7. g7 is not isolated.
        # Move: g7g5? Then on g5 it is still adjacent to h7.
        # Pawn on d2 captures on e3: c-file and f-file have no White pawns.
        # So after capturing on e3, White's pawn on e3 has no friendly pawns on d or f files.
        fen_iso = "4k3/8/8/8/8/4n3/3P4/4K3 w - - 0 1"
        delta_iso = compute_position_delta(fen_iso, "d2e3")
        # On e3, files d and f have no white pawns! So e3 is a new isolated pawn!
        self.assertIn("e3", delta_iso.new_isolated_pawns)

        sf_after = StockfishResult(eval=+1.0, best_move="d2e3", pv=["d2e3"], depth=15)
        concepts = match_concepts(delta_iso, sf_after, fen_before=fen_iso)
        matched_ids = [c.concept_id for c in concepts]
        self.assertIn("isolated_pawn", matched_ids)

    def test_weakened_king_shelter_concept(self) -> None:
        """Tests that pushing pawns directly in front of the castled king weakens shelter."""
        # White castled kingside: King on g1, pawns on f2, g2, h2.
        # Move: g2g4 pushes pawn and opens diagonals toward king.
        fen_before = "rnbq1rk1/pppp1ppp/4pn2/8/8/8/PPPPPPPP/RNBQ1RK1 w - - 0 5"
        delta = compute_position_delta(fen_before, "g2g4")
        self.assertLess(delta.king_safety_delta, 0, "Expected negative king safety delta")

        sf_after = StockfishResult(eval=-1.2, best_move="d2d4", pv=["d2d4"], depth=15)
        concepts = match_concepts(delta, sf_after, fen_before=fen_before)
        matched_ids = [c.concept_id for c in concepts]
        self.assertIn("weakened_king_shelter", matched_ids)

    def test_causal_chain_articulates_refutation_on_blunder(self) -> None:
        """Tests that when a blunder is committed, the causal chain explains what changed,
        why it failed, and what the opponent can do next."""
        # Qh5 blunder in Italian/Scotch setup:
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        delta = compute_position_delta(fen_before, "d1h5")
        sf_before = StockfishResult(eval=+0.8, best_move="d2d4", pv=["d2d4"], depth=20)
        sf_after = StockfishResult(eval=-3.5, best_move="f6h5", pv=["f6h5"], depth=20)

        concepts = match_concepts(delta, sf_after, fen_before=fen_before)
        label, _ = classify_move(delta, concepts, sf_before, sf_after)
        self.assertEqual(label, "BLUNDER")

        cause = refutation_facts(fen_before, "d1h5", sf_after.pv, sf_before.pv)
        self.assertTrue(len(cause[0]) > 0, "Expected why_it_fails facts from refutation")

        chain = build_reasoning_chain(
            delta, concepts, label, sf_before, sf_after, -4.3,
            fen_before=fen_before,
            cause_facts=cause,
        )

        chain_text = " ".join(chain)
        # 1. What changed
        self.assertIn("Queen moved from d1 to h5", chain[0])
        self.assertIn("no defenders on h5", chain_text.lower())
        # 2. What opponent can do next
        self.assertTrue(
            any("opponent's best reply" in step.lower() or "captures a queen" in step.lower() for step in chain),
            f"Expected opponent reply or capture in chain: {chain}",
        )
        # 3. Final steps
        self.assertTrue(chain[-1].startswith("Classification: BLUNDER"))

    def test_deterministic_explanation_includes_refutation_and_better_move(self) -> None:
        """Tests that fallback deterministic explanation includes the opponent's reply and better move."""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        delta = compute_position_delta(fen_before, "d1h5")
        sf_before = StockfishResult(eval=+0.8, best_move="d2d4", pv=["d2d4"], depth=20)
        sf_after = StockfishResult(eval=-3.5, best_move="f6h5", pv=["f6h5"], depth=20)

        concepts = match_concepts(delta, sf_after, fen_before=fen_before)
        cause = refutation_facts(fen_before, "d1h5", sf_after.pv, sf_before.pv)

        explanation, lesson = generate_explanation(
            concepts=concepts,
            delta=delta,
            stockfish=sf_after,
            classification="BLUNDER",
            eval_delta=-4.3,
            stockfish_before=sf_before,
            player_level="intermediate",
            fen_before=fen_before,
            cause_facts=cause,
        )

        self.assertIn("queen", explanation.lower())
        self.assertIn("h5", explanation)
        self.assertIn("opponent's best reply", explanation.lower())
        self.assertIn("instead,", explanation.lower())
        self.assertIn("d2d4", explanation)
        self.assertNotIn("?", explanation)
        self.assertTrue(len(lesson) > 0)

    def test_continuation_facts_for_winning_line(self) -> None:
        """Tests continuation_facts correctly identifies mate or material gain for positive moves."""
        # Scholar's mate move: Qxf7# delivers checkmate
        fen_before = "r1bqkb1r/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 0 4"
        facts = continuation_facts(fen_before, "f3f7", [])
        self.assertTrue(any("checkmate" in f.lower() for f in facts))

    def test_execute_pipeline_end_to_end_evidence_grounded(self) -> None:
        """Tests full end-to-end execute_move_analysis_pipeline with client evaluation."""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        sf_before = StockfishResult(eval=+0.8, best_move="d2d4", pv=["d2d4"], depth=18)
        sf_after = StockfishResult(eval=-3.5, best_move="f6h5", pv=["f6h5"], depth=18)

        analysis = execute_move_analysis_pipeline(
            fen_before=fen_before,
            move_input="Qh5",
            use_llm=False,
            sf_before=sf_before,
            sf_after=sf_after,
            eval_source="client",
            player_level="intermediate",
        )

        self.assertEqual(analysis.classification, "BLUNDER")
        self.assertEqual(analysis.explanation_source, "template")
        self.assertIn("Qh5", analysis.move_san)
        self.assertIn("d1h5", analysis.move_uci)
        self.assertIn("d2d4", analysis.best_move)
        self.assertTrue(len(analysis.reasoning_chain) >= 6)
        self.assertTrue(len(analysis.reasoning_chain) <= 10)
        self.assertIn("opponent's best reply", analysis.explanation.lower())


if __name__ == "__main__":
    unittest.main()

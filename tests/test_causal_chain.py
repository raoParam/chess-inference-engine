"""Unit tests for the Causal Chain Builder.

Layer: Testing
Responsibility: Validates that causal_chain.py produces human-readable, step-by-step
reasoning chains correctly derived from position facts and classifications.
"""

import os
import sys
import unittest

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.engine.position_delta import compute_position_delta
from backend.inference.causal_chain import build_reasoning_chain
from backend.inference.classifier import classify_move
from backend.inference.concept_matcher import match_concepts
from backend.models import ConceptMatch, PositionDelta, StockfishResult


class TestCausalChain(unittest.TestCase):
    """Test suite for Causal Chain Builder."""

    def test_build_reasoning_chain_qh5(self) -> None:
        """Tests reasoning chain generated for Qh5 blunder."""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        delta = compute_position_delta(fen_before, "d1h5")
        sf_before = StockfishResult(eval=+0.8, best_move="d2d4", pv=["d2d4"], depth=20)
        sf_after = StockfishResult(eval=-3.5, best_move="f6h5", pv=["f6h5"], depth=20)

        concepts = match_concepts(delta, sf_after)
        label, _ = classify_move(delta, concepts, sf_before, sf_after)
        chain = build_reasoning_chain(delta, concepts, label, sf_before, sf_after)

        # Minimum 6 steps
        self.assertGreaterEqual(len(chain), 6)
        # Capped at 10 steps
        self.assertLessEqual(len(chain), 10)

        # First step is move
        self.assertIn("Queen moved from d1 to h5", chain[0])

        # Attack and defense observations
        full_text = " ".join(chain)
        self.assertIn("attacks the queen on h5", full_text.lower())
        self.assertIn("queen has no defenders on h5", full_text.lower())

        # No centipawns mention
        self.assertNotIn("centipawn", full_text.lower())
        self.assertNotIn("cp", full_text.lower())

        # Last step is classification
        self.assertEqual(chain[-1], "Classification: BLUNDER")


if __name__ == "__main__":
    unittest.main()

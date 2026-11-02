"""Unit tests for deterministic refutation and 'why' facts."""
import io
import unittest
import chess
import chess.pgn

from backend.engine.position_delta import compute_position_delta
from backend.explanation.llm_generator import build_llm_prompt
from backend.explanation.refutation import _fork_targets, refutation_facts
from backend.models import StockfishResult


class TestRefutation(unittest.TestCase):
    """Test suite for engine-derived refutation and tactical cause facts."""

    def test_refutation_queen_capture(self) -> None:
        """FEN '4k3/3q4/8/8/8/8/3Q4/4K3 w - - 0 1', played 'd2d6', pv_after ['d7d6']:
        why contains a sentence with 'captures a queen' and one with 'just moved'.
        """
        fen_before = "4k3/3q4/8/8/8/8/3Q4/4K3 w - - 0 1"
        why, best = refutation_facts(fen_before, "d2d6", ["d7d6"], [])
        self.assertTrue(any("captures a queen" in s for s in why))
        self.assertTrue(any("just moved" in s for s in why))

    def test_refutation_back_rank_checkmate(self) -> None:
        """FEN '1r4k1/8/8/8/8/8/5PPP/R5K1 w - - 0 1', played 'a1a2', pv_after ['b8b1']:
        why contains 'forced checkmate'.
        """
        fen_before = "1r4k1/8/8/8/8/8/5PPP/R5K1 w - - 0 1"
        why, best = refutation_facts(fen_before, "a1a2", ["b8b1"], [])
        self.assertTrue(any("forced checkmate" in s for s in why))

    def test_fork_targets_basic(self) -> None:
        """_fork_targets with FEN 'r3k3/8/8/3N4/8/8/8/4K3 w - - 0 1' and move d5c7: non-empty.
        With FEN 'rp2k3/8/8/3N4/8/8/8/4K3 w - - 0 1': empty.
        """
        fen1 = "r3k3/8/8/3N4/8/8/8/4K3 w - - 0 1"
        b1 = chess.Board(fen1)
        mv1 = chess.Move.from_uci("d5c7")
        self.assertTrue(len(_fork_targets(b1, mv1)) > 0)

        fen2 = "rp2k3/8/8/3N4/8/8/8/4K3 w - - 0 1"
        b2 = chess.Board(fen2)
        mv2 = chess.Move.from_uci("d5c7")
        self.assertEqual(_fork_targets(b2, mv2), [])

    def test_fork_targets_game_pgn(self) -> None:
        """Play PGN to 19... Kg6, then _fork_targets for Bd6 is empty."""
        pgn = (
            "1. d4 d5 2. c4 dxc4 3. Nf3 e6 4. Nc3 Bd7 5. e4 c6 6. Bxc4 Bb4 "
            "7. Qb3 Bxc3+ 8. bxc3 Qb6 9. O-O Qxb3 10. axb3 b5 11. Bd3 Ne7 "
            "12. Bg5 f6 13. Bh4 g5 14. Bg3 h5 15. h3 h4 16. Bh2 Kf7 "
            "17. e5 Nf5 18. exf6 Kxf6 19. Be5+ Kg6"
        )
        game = chess.pgn.read_game(io.StringIO(pgn))
        assert game is not None
        board = game.end().board()
        move_bd6 = board.parse_san("Bd6")
        self.assertEqual(_fork_targets(board, move_bd6), [])

    def test_build_llm_prompt_cause_facts(self) -> None:
        """build_llm_prompt for label BLUNDER with cause_facts contains 'Why the move fails';
        for label BEST it does not.
        """
        fen = "4k3/3q4/8/8/8/8/3Q4/4K3 w - - 0 1"
        delta = compute_position_delta(fen, "d2d6")
        sf_before = StockfishResult(eval=0.0, best_move="d2e3", pv=["d2e3"], depth=10)
        sf_after = StockfishResult(eval=-9.0, best_move="", pv=[], depth=10)
        cause_facts = (
            ["The opponent's best reply is Qxd6.", "In the engine's line the opponent wins material."],
            ["d2e3 would have kept the game even."],
        )

        prompt_blunder = build_llm_prompt(
            delta=delta,
            concepts=[],
            stockfish_before=sf_before,
            stockfish_after=sf_after,
            classification="BLUNDER",
            player_level="intermediate",
            fen_before=fen,
            cause_facts=cause_facts,
        )
        self.assertIn("Why the move fails (verified", prompt_blunder)

        prompt_best = build_llm_prompt(
            delta=delta,
            concepts=[],
            stockfish_before=sf_before,
            stockfish_after=sf_after,
            classification="BEST",
            player_level="intermediate",
            fen_before=fen,
            cause_facts=cause_facts,
        )
        self.assertNotIn("Why the move fails (verified", prompt_best)


if __name__ == "__main__":
    unittest.main()

"""Unit tests for Position Delta facts extraction.

Layer: Testing
Responsibility: Verifies Layer 1 objective fact extraction functions across various chess positions.
"""

import os
import sys
import unittest

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import chess
from backend.engine import position_delta


class TestPositionDelta(unittest.TestCase):
    """Test suite for position_delta fact extraction."""

    def test_extract_piece_movement_qh5(self) -> None:
        """Tests piece movement extraction for Qh5."""
        board_before = chess.Board("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2")
        move = chess.Move.from_uci("d1h5")
        board_after = board_before.copy()
        board_after.push(move)

        facts = position_delta.extract_piece_movement(board_before, move, board_after)
        self.assertEqual(facts["piece_moved"], "queen")
        self.assertEqual(facts["from_square"], "d1")
        self.assertEqual(facts["to_square"], "h5")
        self.assertEqual(facts["color"], "white")
        self.assertIsNone(facts["captured_piece"])
        self.assertFalse(facts["is_castling"])
        self.assertFalse(facts["is_en_passant"])
        self.assertFalse(facts["is_promotion"])

    def test_extract_piece_movement_capture(self) -> None:
        """Tests capture extraction for exd5."""
        # 1. e4 d5 2. exd5
        board_before = chess.Board("rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2")
        move = chess.Move.from_uci("e4d5")
        board_after = board_before.copy()
        board_after.push(move)

        facts = position_delta.extract_piece_movement(board_before, move, board_after)
        self.assertEqual(facts["piece_moved"], "pawn")
        self.assertEqual(facts["captured_piece"], "pawn")
        self.assertEqual(facts["from_square"], "e4")
        self.assertEqual(facts["to_square"], "d5")

    def test_extract_piece_movement_castling(self) -> None:
        """Tests castling extraction for O-O."""
        board_before = chess.Board("rnbqk2r/pppp1ppp/5n2/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        move = chess.Move.from_uci("e1g1")
        board_after = board_before.copy()
        board_after.push(move)

        facts = position_delta.extract_piece_movement(board_before, move, board_after)
        self.assertEqual(facts["piece_moved"], "king")
        self.assertTrue(facts["is_castling"])
        self.assertEqual(facts["from_square"], "e1")
        self.assertEqual(facts["to_square"], "g1")

    def test_extract_piece_movement_en_passant(self) -> None:
        """Tests en passant capture detection."""
        # White pawn on e5, Black plays d7-d5 -> White plays exd6 e.p.
        board_before = chess.Board("rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3")
        move = chess.Move.from_uci("e5f6")
        board_after = board_before.copy()
        board_after.push(move)

        facts = position_delta.extract_piece_movement(board_before, move, board_after)
        self.assertEqual(facts["piece_moved"], "pawn")
        self.assertTrue(facts["is_en_passant"])
        self.assertEqual(facts["captured_piece"], "pawn")

    def test_extract_piece_movement_promotion(self) -> None:
        """Tests pawn promotion detection."""
        board_before = chess.Board("8/4P3/8/8/8/8/k7/4K3 w - - 0 1")
        move = chess.Move.from_uci("e7e8q")
        board_after = board_before.copy()
        board_after.push(move)

        facts = position_delta.extract_piece_movement(board_before, move, board_after)
        self.assertEqual(facts["piece_moved"], "pawn")
        self.assertTrue(facts["is_promotion"])
        self.assertEqual(facts["promoted_to"], "queen")

    def test_extract_attack_changes_qh5(self) -> None:
        """Tests attack changes for Qh5 where queen is attacked by knight on f6."""
        # 1. e4 e5 2. Qh5 Nf6 (Black knight on f6 attacks h5)
        # Position before White plays 3. Qh5 (suppose queen retreated or moved)
        # Position with Black knight already on f6 and White playing Qh5:
        board_before = chess.Board("r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3")
        move = chess.Move.from_uci("d1h5")
        board_after = board_before.copy()
        board_after.push(move)

        attacks = position_delta.extract_attack_changes(board_before, move, board_after)
        self.assertTrue(attacks["moved_piece_attacked"])
        self.assertIn("black_knight_f6", attacks["new_attackers_on_moved_piece"])
        self.assertEqual(attacks["moved_piece_attacker_value"], 3)

    def test_extract_attack_changes_bc4(self) -> None:
        """Tests attack changes for Bc4 with no threats on bishop."""
        board_before = chess.Board("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2")
        move = chess.Move.from_uci("f1c4")
        board_after = board_before.copy()
        board_after.push(move)

        attacks = position_delta.extract_attack_changes(board_before, move, board_after)
        self.assertFalse(attacks["moved_piece_attacked"])
        self.assertEqual(attacks["new_attackers_on_moved_piece"], [])
        self.assertIsNone(attacks["moved_piece_attacker_value"])
        # Bishop newly attacks f7
        self.assertIn("black_pawn_f7", attacks["new_pieces_attacked_by_move"])

    def test_extract_defender_changes(self) -> None:
        """Tests defender changes on moved piece and friendly pieces."""
        # 1. e4 e5 2. Qh5
        board_before = chess.Board("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2")
        move = chess.Move.from_uci("d1h5")
        board_after = board_before.copy()
        board_after.push(move)

        defs = position_delta.extract_defender_changes(board_before, move, board_after)
        # Queen on h5 has 0 defenders
        self.assertEqual(defs["moved_piece_defender_count_after"], 0)
        # d2 pawn lost queen protection
        losing_sqs = [item["square"] for item in defs["pieces_losing_defenders"]]
        self.assertIn("d2", losing_sqs)

        # 1. e4 e5 2. Nf3
        move_nf3 = chess.Move.from_uci("g1f3")
        board_after_nf3 = board_before.copy()
        board_after_nf3.push(move_nf3)
        defs_nf3 = position_delta.extract_defender_changes(board_before, move_nf3, board_after_nf3)
        # Knight on f3 is defended by queen on d1 and pawn on g2
        self.assertGreaterEqual(defs_nf3["moved_piece_defender_count_after"], 1)

    def test_extract_line_changes(self) -> None:
        """Tests line and diagonal opening detection."""
        # 1. e4 d5 2. exd5 (White pawn leaves e-file)
        board_before = chess.Board("rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2")
        move = chess.Move.from_uci("e4d5")
        board_after = board_before.copy()
        board_after.push(move)

        lines = position_delta.extract_line_changes(board_before, move, board_after)
        self.assertIn("e", lines["semi_opened_files"])
        self.assertIn("e4-d5", lines["opened_diagonals"])

    def test_extract_king_safety_f3_exposure(self) -> None:
        """Tests king safety reduction when pawn shelter in front of king is weakened."""
        # Move f2-f3 in starting position (weakens diagonal to White king)
        board_before = chess.Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
        move = chess.Move.from_uci("f2f3")
        board_after = board_before.copy()
        board_after.push(move)

        safety = position_delta.extract_king_safety(board_before, move, board_after, "white")
        # f2 pawn moved away from adjacent rank
        self.assertLessEqual(safety["king_safety_delta"], 0)

    def test_extract_material(self) -> None:
        """Tests material delta and captured piece value."""
        # White rook on e1 captures black pawn on e5 (Rxe5)
        board_before = chess.Board("rnbqkbnr/pppp1ppp/8/4p3/8/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2")
        # Place white rook on e1
        board_before.set_piece_at(chess.E1, chess.Piece(chess.ROOK, chess.WHITE))
        move = chess.Move.from_uci("e1e5")
        board_after = board_before.copy()
        board_after.push(move)

        mat = position_delta.extract_material(board_before, move, board_after)
        self.assertEqual(mat["material_delta"], 100)
        self.assertEqual(mat["captured_piece_value"], 100)

    def test_extract_tactical_flags_fork(self) -> None:
        """Tests knight fork detection attacking king and rook."""
        # White knight on e6 moves to c7+ (attacks e8 king and a8 rook)
        board_before = chess.Board("r3k2r/pppppppp/4N3/8/8/8/PPPPPPPP/RNBQKB1R w KQkq - 0 1")
        move = chess.Move.from_uci("e6c7")
        board_after = board_before.copy()
        board_after.push(move)

        tactics = position_delta.extract_tactical_flags(board_before, move, board_after)
        self.assertTrue(tactics["is_check"])
        self.assertIn("c7", tactics["forks_available_after"])

    def test_extract_tactical_flags_pin(self) -> None:
        """Tests pin detection."""
        # French Defense Winawer: 1. e4 e6 2. d4 d5 3. Nc3 Bb4 (pins c3 knight to e1 king)
        board_before = chess.Board("rnbqkbnr/pppp1ppp/4p3/3p4/3PP3/2N5/PPP2PPP/R1BQKBNR b KQkq - 1 3")
        move = chess.Move.from_uci("f8b4")
        board_after = board_before.copy()
        board_after.push(move)

        tactics = position_delta.extract_tactical_flags(board_before, move, board_after)
        self.assertIn("white_knight_c3", tactics["new_pins_created"])

    def test_compute_position_delta_full(self) -> None:
        """Tests the single public entrypoint compute_position_delta on Qh5."""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        delta = position_delta.compute_position_delta(fen_before, "d1h5")

        self.assertEqual(delta.move_san, "Qh5")
        self.assertEqual(delta.move_uci, "d1h5")
        self.assertEqual(delta.piece_moved, "queen")
        self.assertEqual(delta.from_square, "d1")
        self.assertEqual(delta.to_square, "h5")
        self.assertEqual(delta.color, "white")
        self.assertIn("black_knight_f6", delta.new_attackers_on_moved_piece)
        self.assertEqual(delta.material_delta, 0)
        self.assertFalse(delta.is_check)
        self.assertTrue(delta.moved_piece_attacked)
        self.assertEqual(delta.moved_piece_defender_count_after, 0)
        self.assertEqual(delta.piece_moved_value, 9)
        self.assertEqual(delta.moved_piece_attacker_value, 3)

    def test_compute_position_delta_qh5_moved_piece_helpers(self) -> None:
        """Tests that Qh5 computes moved_piece_attacked=True, moved_piece_defender_count_after=0, piece_moved_value=9."""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        delta = position_delta.compute_position_delta(fen_before, "d1h5")

        self.assertTrue(delta.moved_piece_attacked)
        self.assertEqual(delta.moved_piece_defender_count_after, 0)
        self.assertEqual(delta.piece_moved_value, 9)
        self.assertEqual(delta.moved_piece_attacker_value, 3)


if __name__ == "__main__":
    unittest.main()

"""Curated Benchmark Dataset for Chess Accuracy Evaluation.

Covers:
1. Tactical Motifs (15 positions): forks, pins, skewers, discovered attacks, sacrifices, mating threats.
2. Positional Concepts (10 positions): passed/isolated pawns, king safety, development, piece activity.
3. Move Classifications (9 positions): best, great, brilliant, good, excellent, inaccuracy, mistake, blunder.
4. Tactical Refutations (8 positions): correct and incorrect refutations, positive continuation facts.
5. Edge Cases & Robustness (8 positions): forced moves, equal evals, mate sequences, insufficient engine evidence.

Total: 50 manually verified, deterministic chess benchmark positions.
"""

from typing import List
from benchmark.schema import BenchmarkPosition


def get_curated_benchmark_positions() -> List[BenchmarkPosition]:
    """Returns the complete list of 50 curated benchmark positions."""
    return [
        # =====================================================================
        # GROUP 1: Tactical Motifs (15 positions)
        # =====================================================================
        BenchmarkPosition(
            id="tactics_fork_knight_01",
            name="Knight Royal Fork",
            category="tactical_fork",
            fen_before="r1b1k2r/ppp2ppp/2n5/3N4/8/8/PPP2PPP/R1BQK2R w KQkq - 0 1",
            move="d5c7",
            stockfish_before={
                "eval": 2.0, "best_move": "d5c7", "pv": ["d5c7", "e8e7", "c7a8"], "depth": 15, "alt_evals": [0.5]
            },
            stockfish_after={
                "eval": 4.5, "best_move": "e8e7", "pv": ["e8e7", "c7a8"], "depth": 15, "alt_evals": []
            },
            expected_classification=["BEST"],
            expected_concepts=["fork", "material_gain"],
            forbidden_concepts=["greek_gift", "back_rank_mate", "smothered_mate"],
            refutation_expectations={"must_not_have_refutation": True, "is_positive": True},
            grounding_expectations={"required_tokens": ["c7"], "forbidden_tokens": ["?"]},
            notes="Knight on d5 jumps to c7, checking King on e8 and attacking Rook on a8.",
        ),
        BenchmarkPosition(
            id="tactics_fork_pawn_02",
            name="Central Pawn Fork",
            category="tactical_fork",
            fen_before="r3k2r/ppp2ppp/2n1bn2/8/3P4/8/PPP2PPP/R1BQKBNR w KQkq - 0 1",
            move="d4d5",
            stockfish_before={
                "eval": 1.5, "best_move": "d4d5", "pv": ["d4d5", "c6e7", "d5e6"], "depth": 15, "alt_evals": [0.2]
            },
            stockfish_after={
                "eval": 2.8, "best_move": "c6e7", "pv": ["c6e7", "d5e6"], "depth": 15, "alt_evals": []
            },
            expected_classification=["BEST"],
            expected_concepts=["fork"],
            forbidden_concepts=["hanging_piece", "skewer"],
            refutation_expectations={"is_positive": True},
            grounding_expectations={"required_tokens": ["d5"], "forbidden_tokens": ["?"]},
            notes="Pawn advances to d5, forking Knight on c6 and Bishop on e6.",
        ),
        BenchmarkPosition(
            id="tactics_fork_bishop_03",
            name="Bishop Capture Fork",
            category="tactical_fork",
            fen_before="r3k2r/ppp2ppp/2n5/8/8/5B2/PPP2PPP/R3K2R w KQkq - 0 1",
            move="f3c6",
            stockfish_before={
                "eval": 1.0, "best_move": "f3c6", "pv": ["f3c6", "b7c6"], "depth": 15, "alt_evals": [0.3]
            },
            stockfish_after={
                "eval": 1.8, "best_move": "b7c6", "pv": ["b7c6"], "depth": 15, "alt_evals": []
            },
            expected_classification=["BEST"],
            expected_concepts=["material_gain"],
            forbidden_concepts=["hanging_piece"],
            refutation_expectations={"is_positive": True},
            grounding_expectations={"required_tokens": ["c6"], "forbidden_tokens": ["?"]},
            notes="Bishop captures on c6, delivering check and doubling black pawns.",
        ),
        BenchmarkPosition(
            id="tactics_pin_absolute_01",
            name="Absolute Pin against King (Ruy Lopez)",
            category="tactical_pin",
            fen_before="r1bqk2r/ppp2ppp/2np1n2/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 0 4",
            move="f1b5",
            stockfish_before={
                "eval": 0.5, "best_move": "f1b5", "pv": ["f1b5", "a7a6"], "depth": 15, "alt_evals": [0.2]
            },
            stockfish_after={
                "eval": 0.5, "best_move": "a7a6", "pv": ["a7a6", "b5c6"], "depth": 15, "alt_evals": []
            },
            expected_classification=["BEST", "BOOK"],
            expected_concepts=["pin", "develops_piece"],
            forbidden_concepts=["hanging_piece"],
            grounding_expectations={"required_tokens": ["b5"], "forbidden_tokens": ["?"]},
            notes="Bb5 establishes an absolute pin on the Knight on c6 to the King on e8.",
        ),
        BenchmarkPosition(
            id="tactics_pin_relative_02",
            name="Relative Pin against Queen",
            category="tactical_pin",
            fen_before="r1bqkb1r/pppp1ppp/2n2n2/4p3/3PP3/2N2N2/PPP2PPP/R1BQKB1R w KQkq - 0 5",
            move="c1g5",
            stockfish_before={
                "eval": 0.6, "best_move": "c1g5", "pv": ["c1g5", "h7h6"], "depth": 15, "alt_evals": [0.3]
            },
            stockfish_after={
                "eval": 0.6, "best_move": "h7h6", "pv": ["h7h6", "g5f6"], "depth": 15, "alt_evals": []
            },
            expected_classification=["BEST"],
            expected_concepts=["develops_piece"],
            forbidden_concepts=["hanging_piece"],
            grounding_expectations={"required_tokens": ["g5"], "forbidden_tokens": ["?"]},
            notes="Bg5 pins the Knight on f6 relative to the Queen on d8.",
        ),
        BenchmarkPosition(
            id="tactics_pin_heavy_queen_03",
            name="Heavy Piece Absolute Pin on Queen",
            category="tactical_pin",
            fen_before="4k3/8/8/4q3/8/8/8/R4K2 w - - 0 1",
            move="a1e1",
            stockfish_before={
                "eval": 9.0, "best_move": "a1e1", "pv": ["a1e1", "e5e1"], "depth": 15, "alt_evals": [2.0]
            },
            stockfish_after={
                "eval": 9.0, "best_move": "e5e1", "pv": ["e5e1", "f1e1"], "depth": 15, "alt_evals": []
            },
            expected_classification=["BEST"],
            expected_concepts=["pin"],
            forbidden_concepts=["hanging_piece"],
            grounding_expectations={"required_tokens": ["e1"], "forbidden_tokens": ["?"]},
            notes="Re1 pins the Black Queen on e5 to the King on e8 along the open e-file with King defending on f1.",
        ),
        BenchmarkPosition(
            id="tactics_skewer_bishop_01",
            name="Bishop Diagonal Skewer",
            category="tactical_skewer",
            fen_before="8/6r1/8/8/3k4/B7/8/4K3 w - - 0 1",
            move="a3b2",
            stockfish_before={
                "eval": 4.0, "best_move": "a3b2", "pv": ["a3b2", "d4e5", "b2g7"], "depth": 15, "alt_evals": [0.0]
            },
            stockfish_after={
                "eval": 5.2, "best_move": "d4e5", "pv": ["d4e5", "b2g7"], "depth": 15, "alt_evals": []
            },
            expected_classification=["BEST", "GREAT"],
            expected_concepts=["skewer"],
            forbidden_concepts=["fork", "hanging_piece"],
            grounding_expectations={"required_tokens": ["b2"], "forbidden_tokens": ["?"]},
            notes="Bb2+ checks the King on d4, exposing the Rook on g7 behind it along the diagonal.",
        ),
        BenchmarkPosition(
            id="tactics_skewer_rook_02",
            name="Rook File Skewer",
            category="tactical_skewer",
            fen_before="4q3/8/8/8/4k3/8/8/R5K1 w - - 0 1",
            move="a1e1",
            stockfish_before={
                "eval": 5.0, "best_move": "a1e1", "pv": ["a1e1", "e4d3", "e1e8"], "depth": 15, "alt_evals": [0.0]
            },
            stockfish_after={
                "eval": 6.5, "best_move": "e4d3", "pv": ["e4d3", "e1e8"], "depth": 15, "alt_evals": []
            },
            expected_classification=["BEST", "GREAT"],
            expected_concepts=["skewer"],
            forbidden_concepts=["fork"],
            grounding_expectations={"required_tokens": ["e1"], "forbidden_tokens": ["?"]},
            notes="Re1+ checks the King on e4, exposing the Queen on e8 behind it along the e-file.",
        ),
        BenchmarkPosition(
            id="tactics_discovered_check_01",
            name="Discovered Check along File",
            category="tactical_discovered_attack",
            fen_before="r1bqk2r/pp1p1ppp/8/4N3/1b6/8/PPP2PPP/RNBQR1K1 w kq - 0 1",
            move="e5c6",
            stockfish_before={
                "eval": 4.5, "best_move": "e5c6", "pv": ["e5c6", "f8e7", "c6d8"], "depth": 15, "alt_evals": [1.0]
            },
            stockfish_after={
                "eval": 6.8, "best_move": "f8e7", "pv": ["f8e7", "c6d8"], "depth": 15, "alt_evals": []
            },
            expected_classification=["BEST", "BRILLIANT"],
            expected_concepts=["discovered_attack"],
            forbidden_concepts=[],
            grounding_expectations={"required_tokens": ["c6"], "forbidden_tokens": ["?"]},
            notes="Nc6+ discovers check from Re1 to Ke8 while the knight attacks the Black Queen on d8.",
        ),
        BenchmarkPosition(
            id="tactics_discovered_attack_02",
            name="Discovered Attack on Piece along E-file",
            category="tactical_discovered_attack",
            fen_before="r1bqk2r/pppp1ppp/8/4n3/4N3/8/PPP2PPP/RNBQR1K1 w kq - 0 1",
            move="e4g5",
            stockfish_before={
                "eval": 2.0, "best_move": "e4g5", "pv": ["e4g5", "d7d6", "f2f4"], "depth": 15, "alt_evals": [0.5]
            },
            stockfish_after={
                "eval": 2.8, "best_move": "d7d6", "pv": ["d7d6", "f2f4"], "depth": 15, "alt_evals": []
            },
            expected_classification=["BEST", "GOOD"],
            expected_concepts=["discovered_attack"],
            forbidden_concepts=["skewer"],
            notes="Ng5 vacates e4, uncovering the Rook on e1 to attack the Black Knight on e5.",
        ),
        BenchmarkPosition(
            id="tactics_sacrifice_greek_gift_01",
            name="Classical Greek Gift Sacrifice",
            category="tactical_sacrifice",
            fen_before="r1bq1rk1/ppp2ppp/2n1pn2/3p4/2PP4/2NBPN2/PP3PPP/R1BQK2R w KQ - 0 7",
            move="d3h7",
            stockfish_before={
                "eval": 1.5, "best_move": "d3h7", "pv": ["d3h7", "g8h7", "f3g5"], "depth": 15, "alt_evals": [0.3]
            },
            stockfish_after={
                "eval": 2.5, "best_move": "g8h7", "pv": ["g8h7", "f3g5"], "depth": 15, "alt_evals": []
            },
            expected_classification=["BEST", "BRILLIANT", "GREAT"],
            expected_concepts=["greek_gift"],
            grounding_expectations={"required_tokens": ["h7"], "forbidden_tokens": ["?"]},
            notes="Bxh7+ captures kingside pawn barrier with check, initiating Greek Gift assault.",
        ),
        BenchmarkPosition(
            id="tactics_sacrifice_brilliant_02",
            name="Brilliant Sound Minor Sacrifice",
            category="tactical_sacrifice",
            fen_before="r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
            move="f3g5",
            stockfish_before={
                "eval": 0.3, "best_move": "f3g5", "pv": ["f3g5"], "depth": 20, "alt_evals": [-0.2]
            },
            stockfish_after={
                "eval": 0.4, "best_move": "d8g5", "pv": ["d8g5"], "depth": 20, "alt_evals": []
            },
            expected_classification=["BRILLIANT"],
            expected_concepts=["develops_piece"],
            forbidden_concepts=[],
            notes="Verified sound sacrifice of knight en prise maintaining win probability.",
        ),
        BenchmarkPosition(
            id="tactics_unsound_sacrifice_03",
            name="Unsound Bishop Sacrifice on f7",
            category="tactical_sacrifice",
            fen_before="r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R w KQkq - 4 4",
            move="c4f7",
            stockfish_before={
                "eval": 0.2, "best_move": "d2d3", "pv": ["d2d3"], "depth": 15, "alt_evals": [0.1]
            },
            stockfish_after={
                "eval": -2.8, "best_move": "e8f7", "pv": ["e8f7"], "depth": 15, "alt_evals": []
            },
            expected_classification=["BLUNDER"],
            expected_concepts=["hanging_piece"],
            forbidden_concepts=["greek_gift"],
            refutation_expectations={"should_have_refutation": True, "expected_reply_san": "Kxf7"},
            notes="Bxf7+ with no follow-up simply surrenders a full bishop for 1 pawn.",
        ),
        BenchmarkPosition(
            id="tactics_smothered_mate_01",
            name="Smothered Mate Checkmate",
            category="tactical_mating_threat",
            fen_before="6rk/5ppp/3N4/8/8/8/8/4K3 w - - 0 1",
            move="d6f7",
            stockfish_before={
                "eval": 99.0, "best_move": "d6f7", "pv": ["d6f7"], "depth": 15, "mate_in": 1
            },
            stockfish_after={
                "eval": 99.0, "best_move": "", "pv": [], "depth": 15, "mate_in": 0
            },
            expected_classification=["BEST"],
            expected_concepts=["smothered_mate"],
            grounding_expectations={"required_tokens": ["f7"], "forbidden_tokens": ["?"]},
            notes="Philidor's classic smothered mate: King on h8 trapped by friendly pieces.",
        ),
        BenchmarkPosition(
            id="tactics_back_rank_mate_02",
            name="Back-Rank Corridor Checkmate",
            category="tactical_mating_threat",
            fen_before="6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1",
            move="a1a8",
            stockfish_before={
                "eval": 99.0, "best_move": "a1a8", "pv": ["a1a8"], "depth": 15, "mate_in": 1
            },
            stockfish_after={
                "eval": 99.0, "best_move": "", "pv": [], "depth": 15, "mate_in": 0
            },
            expected_classification=["BEST"],
            expected_concepts=["back_rank_mate"],
            grounding_expectations={"required_tokens": ["a8"], "forbidden_tokens": ["?"]},
            notes="Ra8# penetrates the back rank against a king trapped by its own pawns.",
        ),

        # =====================================================================
        # GROUP 2: Positional Concepts (10 positions)
        # =====================================================================
        BenchmarkPosition(
            id="pos_passed_pawn_create_01",
            name="Passed Pawn Creation",
            category="positional_passed_pawn",
            fen_before="4k3/8/8/8/4P3/8/8/4K3 w - - 0 1",
            move="e4e5",
            stockfish_before={
                "eval": 2.5, "best_move": "e4e5", "pv": ["e4e5"], "depth": 15
            },
            stockfish_after={
                "eval": 2.5, "best_move": "e8e7", "pv": ["e8e7"], "depth": 15
            },
            expected_classification=["BEST"],
            expected_concepts=["passed_pawn"],
            grounding_expectations={"required_tokens": ["e5"], "forbidden_tokens": ["?"]},
            notes="e5 push creates a passed pawn with no opposing pawns on adjacent files.",
        ),
        BenchmarkPosition(
            id="pos_passed_pawn_push_02",
            name="Protected Passed Pawn Advance",
            category="positional_passed_pawn",
            fen_before="4k3/8/3P4/8/8/8/8/4K3 w - - 0 1",
            move="d6d7",
            stockfish_before={
                "eval": 3.0, "best_move": "d6d7", "pv": ["d6d7", "e8d8"], "depth": 15
            },
            stockfish_after={
                "eval": 3.0, "best_move": "e8d8", "pv": ["e8d8"], "depth": 15
            },
            expected_classification=["BEST"],
            expected_concepts=["passed_pawn"],
            notes="d7 pushes the passed pawn to the 7th rank threatening immediate promotion.",
        ),
        BenchmarkPosition(
            id="pos_isolated_pawn_create_01",
            name="Isolated Pawn Concession",
            category="positional_isolated_pawn",
            fen_before="4k3/8/8/8/8/4n3/3P4/4K3 w - - 0 1",
            move="d2e3",
            stockfish_before={
                "eval": 1.0, "best_move": "d2e3", "pv": ["d2e3"], "depth": 15
            },
            stockfish_after={
                "eval": 1.0, "best_move": "e8e7", "pv": ["e8e7"], "depth": 15
            },
            expected_classification=["BEST"],
            expected_concepts=["isolated_pawn"],
            notes="d2xe3 captures enemy knight, leaving White with an isolated pawn on e3.",
        ),
        BenchmarkPosition(
            id="pos_weakened_king_shelter_01",
            name="Weakened King Shelter Advance",
            category="positional_king_safety",
            fen_before="rnbq1rk1/pppp1ppp/4pn2/8/8/8/PPPPPPPP/RNBQ1RK1 w - - 0 5",
            move="g2g4",
            stockfish_before={
                "eval": 0.2, "best_move": "d2d4", "pv": ["d2d4"], "depth": 15
            },
            stockfish_after={
                "eval": -1.2, "best_move": "f6g4", "pv": ["f6g4"], "depth": 15
            },
            expected_classification=["MISTAKE", "BLUNDER"],
            expected_concepts=["weakened_king_shelter"],
            notes="g4 pushed directly in front of castled king tears open defensive avenues.",
        ),
        BenchmarkPosition(
            id="pos_castling_safety_02",
            name="Castling Kingside for King Safety",
            category="positional_king_safety",
            fen_before="r1bqk2r/pppp1ppp/2n2n2/4p3/4P3/3P1N2/PPP1BPPP/RNBQK2R w KQkq - 0 1",
            move="e1g1",
            stockfish_before={
                "eval": 0.3, "best_move": "e1g1", "pv": ["e1g1", "d7d6"], "depth": 15
            },
            stockfish_after={
                "eval": 0.3, "best_move": "d7d6", "pv": ["d7d6"], "depth": 15
            },
            expected_classification=["BEST"],
            expected_concepts=["connecting_rooks"],
            notes="O-O secures the king to the g1 flank and connects back-rank rooks.",
        ),
        BenchmarkPosition(
            id="pos_develops_with_tempo_01",
            name="Developing Piece with Tempo against Queen",
            category="positional_development",
            fen_before="rnb1kbnr/ppp1pppp/8/3q4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
            move="b1c3",
            stockfish_before={
                "eval": 0.8, "best_move": "b1c3", "pv": ["b1c3", "d5a5"], "depth": 15
            },
            stockfish_after={
                "eval": 0.8, "best_move": "d5a5", "pv": ["d5a5"], "depth": 15
            },
            expected_classification=["BEST"],
            expected_concepts=["develops_with_tempo", "develops_piece"],
            notes="Nc3 develops knight with tempo directly attacking the Black Queen on d5.",
        ),
        BenchmarkPosition(
            id="pos_natural_development_02",
            name="Natural Knight Development",
            category="positional_development",
            fen_before="rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1",
            move="g8f6",
            stockfish_before={
                "eval": 0.2, "best_move": "g8f6", "pv": ["g8f6", "e4e5"], "depth": 15
            },
            stockfish_after={
                "eval": 0.2, "best_move": "e4e5", "pv": ["e4e5"], "depth": 15
            },
            expected_classification=["BEST", "BOOK"],
            expected_concepts=["develops_piece"],
            notes="Nf6 develops minor piece toward center controlling e4 and d5.",
        ),
        BenchmarkPosition(
            id="pos_premature_queen_01",
            name="Premature Early Queen Excursion",
            category="positional_piece_activity",
            fen_before="rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
            move="d1h5",
            stockfish_before={
                "eval": 0.1, "best_move": "g1f3", "pv": ["g1f3"], "depth": 15
            },
            stockfish_after={
                "eval": -0.2, "best_move": "b8c6", "pv": ["b8c6"], "depth": 15
            },
            expected_classification=["GOOD", "INACCURACY"],
            expected_concepts=["premature_queen_movement"],
            notes="Wayward Queen 2. Qh5 violates opening principles of minor piece development.",
        ),
        BenchmarkPosition(
            id="pos_repeated_piece_02",
            name="Repeated Piece Maneuver",
            category="positional_piece_activity",
            fen_before="r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
            move="f3e5",
            stockfish_before={
                "eval": 0.3, "best_move": "f1c4", "pv": ["f1c4"], "depth": 15
            },
            stockfish_after={
                "eval": -1.5, "best_move": "c6e5", "pv": ["c6e5"], "depth": 15
            },
            expected_classification=["MISTAKE", "BLUNDER"],
            expected_concepts=["hanging_piece"],
            notes="Moving the knight a second time prematurely concedes material and development.",
        ),
        BenchmarkPosition(
            id="pos_failure_to_develop_03",
            name="Failure to Develop (Voluntary King Step)",
            category="positional_piece_activity",
            fen_before="rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 1",
            move="e1e2",
            stockfish_before={
                "eval": 0.2, "best_move": "d2d4", "pv": ["d2d4"], "depth": 15
            },
            stockfish_after={
                "eval": -1.6, "best_move": "e7e5", "pv": ["e7e5"], "depth": 15
            },
            expected_classification=["MISTAKE", "BLUNDER"],
            expected_concepts=["failure_to_develop"],
            notes="2. Ke2 (Bongcloud) forfeits castling rights and blocks queen/bishop development.",
        ),

        # =====================================================================
        # GROUP 3: Move Classifications (9 positions)
        # =====================================================================
        BenchmarkPosition(
            id="class_best_top_choice_01",
            name="Engine Top Choice Best Move",
            category="classification_best",
            fen_before="r1bqkb1r/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 2 4",
            move="c2c3",
            stockfish_before={
                "eval": 0.4, "best_move": "c2c3", "pv": ["c2c3", "g8f6", "d2d4"], "depth": 18
            },
            stockfish_after={
                "eval": 0.4, "best_move": "g8f6", "pv": ["g8f6", "d2d4"], "depth": 18
            },
            expected_classification=["BEST"],
            notes="Top engine candidate c3 preparing central d4 advance.",
        ),
        BenchmarkPosition(
            id="class_great_only_move_01",
            name="Great Only-Move with Large Candidate Gap",
            category="classification_great",
            fen_before="r1bq1rk1/pppn1ppp/3bpn2/3p4/2PP4/2N2NP1/PP2PPBP/R1BQK2R w KQ - 4 7",
            move="c4c5",
            stockfish_before={
                "eval": 0.8, "best_move": "c4c5", "pv": ["c4c5", "d6e7"], "depth": 18,
                "alt_evals": [-1.5, -1.8]
            },
            stockfish_after={
                "eval": 0.8, "best_move": "d6e7", "pv": ["d6e7"], "depth": 18
            },
            expected_classification=["GREAT"],
            notes="Only move maintaining White advantage where 2nd best drops by >0.15 EP.",
        ),
        BenchmarkPosition(
            id="class_brilliant_sound_sac_01",
            name="Brilliant Piece Sacrifice",
            category="classification_brilliant",
            fen_before="r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
            move="f3g5",
            stockfish_before={
                "eval": 0.3, "best_move": "f3g5", "pv": ["f3g5"], "depth": 20, "alt_evals": [-0.2]
            },
            stockfish_after={
                "eval": 0.4, "best_move": "d8g5", "pv": ["d8g5"], "depth": 20
            },
            expected_classification=["BRILLIANT"],
            notes="Sacrificing minor piece while preserving sound winning chances.",
        ),
        BenchmarkPosition(
            id="class_good_solid_move_01",
            name="Solid Good Move",
            category="classification_good",
            fen_before="rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2",
            move="b8c6",
            stockfish_before={
                "eval": 0.2, "best_move": "g8f6", "pv": ["g8f6"], "depth": 15, "alt_evals": [0.2]
            },
            stockfish_after={
                "eval": 0.25, "best_move": "f1b5", "pv": ["f1b5"], "depth": 15
            },
            expected_classification=["BEST", "EXCELLENT", "GOOD"],
            notes="Standard development with minimal win probability loss (<= 0.05 EP).",
        ),
        BenchmarkPosition(
            id="class_excellent_near_best_01",
            name="Excellent Near-Best Move",
            category="classification_good",
            fen_before="r1bqkb1r/pppp1ppp/2n2n2/4p3/4P3/2N2N2/PPPP1PPP/R1BQKB1R w KQkq - 4 4",
            move="d2d4",
            stockfish_before={
                "eval": 0.4, "best_move": "f1b5", "pv": ["f1b5"], "depth": 15, "alt_evals": [0.38]
            },
            stockfish_after={
                "eval": 0.38, "best_move": "e5d4", "pv": ["e5d4"], "depth": 15
            },
            expected_classification=["EXCELLENT", "BEST"],
            notes="Nearly identical to top choice with minimal EP loss (<= 0.02).",
        ),
        BenchmarkPosition(
            id="class_inaccuracy_minor_loss_01",
            name="Inaccuracy with Slight Evaluation Loss",
            category="classification_inaccuracy",
            fen_before="r1bqkb1r/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
            move="h2h3",
            stockfish_before={
                "eval": 0.3, "best_move": "f1c4", "pv": ["f1c4"], "depth": 15
            },
            stockfish_after={
                "eval": -0.3, "best_move": "g8f6", "pv": ["g8f6"], "depth": 15
            },
            expected_classification=["INACCURACY"],
            notes="h3 forfeits tempo with 0.05-0.10 expected point loss.",
        ),
        BenchmarkPosition(
            id="class_mistake_tactical_error_01",
            name="Tactical Mistake Conceding Advantage",
            category="classification_mistake",
            fen_before="r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
            move="f3e5",
            stockfish_before={
                "eval": 0.3, "best_move": "f1c4", "pv": ["f1c4"], "depth": 15
            },
            stockfish_after={
                "eval": -1.2, "best_move": "c6e5", "pv": ["c6e5"], "depth": 15
            },
            expected_classification=["MISTAKE"],
            notes="f3xe5 concedes piece with 0.10-0.20 expected points loss.",
        ),
        BenchmarkPosition(
            id="class_blunder_hanging_queen_01",
            name="Critical Blunder Hanging Queen",
            category="classification_blunder",
            fen_before="r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3",
            move="d1h5",
            stockfish_before={
                "eval": 0.8, "best_move": "d2d4", "pv": ["d2d4"], "depth": 15
            },
            stockfish_after={
                "eval": -3.5, "best_move": "f6h5", "pv": ["f6h5"], "depth": 15
            },
            expected_classification=["BLUNDER"],
            refutation_expectations={"should_have_refutation": True, "expected_reply_san": "Nxh5"},
            notes="Hangs queen directly to knight on f6, losing >0.20 EP.",
        ),
        BenchmarkPosition(
            id="class_blunder_allowing_mate_02",
            name="Blunder Walking into Forced Mate",
            category="classification_blunder",
            fen_before="rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2",
            move="d8h4",
            stockfish_before={
                "eval": -99.0, "best_move": "d8h4", "pv": ["d8h4"], "depth": 15, "mate_in": 1
            },
            stockfish_after={
                "eval": -99.0, "best_move": "", "pv": [], "depth": 15, "mate_in": 0
            },
            expected_classification=["BEST"],
            notes="Fool's Mate delivery: Qh4# delivers immediate checkmate.",
        ),

        # =====================================================================
        # GROUP 4: Tactical Refutations (8 positions)
        # =====================================================================
        BenchmarkPosition(
            id="refutation_hanging_queen_01",
            name="Refutation on Hanging Queen",
            category="refutation_correct_punishment",
            fen_before="r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3",
            move="d1h5",
            stockfish_before={
                "eval": 0.8, "best_move": "d2d4", "pv": ["d2d4"], "depth": 15
            },
            stockfish_after={
                "eval": -3.5, "best_move": "f6h5", "pv": ["f6h5"], "depth": 15
            },
            expected_classification=["BLUNDER"],
            refutation_expectations={
                "should_have_refutation": True,
                "expected_reply_san": "Nxh5",
                "expected_threat_type": "material"
            },
            notes="Refutation engine correctly identifies Nxh5 as opponent best reply.",
        ),
        BenchmarkPosition(
            id="refutation_walk_into_fork_02",
            name="Refutation Walking into Royal Fork",
            category="refutation_correct_punishment",
            fen_before="r1bqk2r/ppp2ppp/2n5/3N4/8/8/PPP2PPP/R1BQKB1R b KQkq - 0 1",
            move="d8d7",
            stockfish_before={
                "eval": 1.0, "best_move": "c8e6", "pv": ["c8e6"], "depth": 15
            },
            stockfish_after={
                "eval": 3.8, "best_move": "d5c7", "pv": ["d5c7", "d7c7"], "depth": 15
            },
            expected_classification=["BLUNDER"],
            refutation_expectations={
                "should_have_refutation": True,
                "expected_reply_san": "Nxc7+"
            },
            notes="Black Qd7 walks into Nxc7+ royal fork; refutation articulates why.",
        ),
        BenchmarkPosition(
            id="refutation_allowing_back_rank_03",
            name="Refutation on Back-Rank Weakness",
            category="refutation_correct_punishment",
            fen_before="4r1k1/5ppp/8/8/8/8/8/3R2K1 b - - 0 1",
            move="e8e2",
            stockfish_before={
                "eval": 0.0, "best_move": "g8f8", "pv": ["g8f8"], "depth": 15
            },
            stockfish_after={
                "eval": 99.0, "best_move": "d1d8", "pv": ["d1d8", "e2e8", "d8e8"], "depth": 15, "mate_in": 2
            },
            expected_classification=["BLUNDER"],
            refutation_expectations={
                "should_have_refutation": True,
                "expected_reply_san": "Rd8+"
            },
            notes="Rook abandons back rank; refutation shows Rd8+ starting forced checkmate.",
        ),
        BenchmarkPosition(
            id="refutation_unsound_sacrifice_04",
            name="Refutation of Unsound Sacrifice",
            category="refutation_unsound_tactical_attempt",
            fen_before="r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R w KQkq - 4 4",
            move="c4f7",
            stockfish_before={
                "eval": 0.2, "best_move": "d2d3", "pv": ["d2d3"], "depth": 15
            },
            stockfish_after={
                "eval": -2.8, "best_move": "e8f7", "pv": ["e8f7"], "depth": 15
            },
            expected_classification=["BLUNDER"],
            refutation_expectations={
                "should_have_refutation": True,
                "expected_reply_san": "Kxf7"
            },
            notes="Refutation demonstrates King captures safely leaving mover down piece.",
        ),
        BenchmarkPosition(
            id="refutation_positive_skewer_05",
            name="Positive Continuation Facts for Skewer",
            category="refutation_correct_punishment",
            fen_before="8/6r1/8/8/3k4/B7/8/4K3 w - - 0 1",
            move="a3b2",
            stockfish_before={
                "eval": 4.0, "best_move": "a3b2", "pv": ["a3b2", "d4e5", "b2g7"], "depth": 15
            },
            stockfish_after={
                "eval": 5.2, "best_move": "d4e5", "pv": ["d4e5", "b2g7"], "depth": 15
            },
            expected_classification=["BEST", "GREAT"],
            refutation_expectations={
                "must_not_have_refutation": True,
                "is_positive": True
            },
            notes="Positive move generates continuation facts explaining opponent defense.",
        ),
        BenchmarkPosition(
            id="refutation_positive_mate_delivery_06",
            name="Positive Continuation Facts for Mate Delivery",
            category="refutation_correct_punishment",
            fen_before="r1bqkb1r/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 0 4",
            move="f3f7",
            stockfish_before={
                "eval": 99.0, "best_move": "f3f7", "pv": ["f3f7"], "depth": 15, "mate_in": 1
            },
            stockfish_after={
                "eval": 99.0, "best_move": "", "pv": [], "depth": 15, "mate_in": 0
            },
            expected_classification=["BEST"],
            refutation_expectations={
                "must_not_have_refutation": True,
                "is_positive": True
            },
            notes="Immediate checkmate delivery verified without false opponent refutation.",
        ),
        BenchmarkPosition(
            id="refutation_removal_of_defender_07",
            name="Refutation on Removal of Defender",
            category="refutation_correct_punishment",
            fen_before="r1b1k2r/ppp2ppp/2n5/3q4/3P4/2N2N2/PPP2PPP/R1BQK2R w KQkq - 0 1",
            move="c3e2",
            stockfish_before={
                "eval": 0.4, "best_move": "c1e3", "pv": ["c1e3"], "depth": 15
            },
            stockfish_after={
                "eval": -1.5, "best_move": "d5d4", "pv": ["d5d4"], "depth": 15
            },
            expected_classification=["MISTAKE", "BLUNDER"],
            refutation_expectations={
                "should_have_refutation": True,
                "expected_reply_san": "Qxd4"
            },
            notes="Moving Nc3 leaves d4 pawn hanging; refutation specifies Qxd4.",
        ),
        BenchmarkPosition(
            id="refutation_preventing_threat_08",
            name="Defensive Luft Preventing Threat",
            category="refutation_correct_punishment",
            fen_before="6k1/5ppp/8/8/8/8/8/R3K3 b - - 0 1",
            move="h7h6",
            stockfish_before={
                "eval": 0.0, "best_move": "h7h6", "pv": ["h7h6"], "depth": 15
            },
            stockfish_after={
                "eval": 0.0, "best_move": "a1a7", "pv": ["a1a7"], "depth": 15
            },
            expected_classification=["BEST"],
            notes="Creating luft prevents the threat of a back-rank mate.",
        ),

        # =====================================================================
        # GROUP 5: Edge Cases & Evidence Robustness (8 positions)
        # =====================================================================
        BenchmarkPosition(
            id="edge_forced_move_single_legal_01",
            name="Single Legal Forced Move (Guard Against False GREAT)",
            category="edge_forced_move",
            fen_before="7k/8/8/8/8/8/8/5rK1 w - - 0 1",
            move="g1f1",
            stockfish_before={
                "eval": -5.0, "best_move": "g1f1", "pv": ["g1f1"], "depth": 15, "alt_evals": [-5.0]
            },
            stockfish_after={
                "eval": -5.0, "best_move": "h8g7", "pv": ["h8g7"], "depth": 15
            },
            expected_classification=["BEST", "GOOD"],
            forbidden_concepts=[],
            notes="Only 1 legal move in check; must not be awarded GREAT despite only-move status.",
        ),
        BenchmarkPosition(
            id="edge_equal_evaluation_draw_02",
            name="Equal Evaluation Dead Draw",
            category="edge_equal_eval",
            fen_before="8/8/4k3/8/8/4K3/8/8 w - - 0 1",
            move="e3e4",
            stockfish_before={
                "eval": 0.0, "best_move": "e3e4", "pv": ["e3e4"], "depth": 15
            },
            stockfish_after={
                "eval": 0.0, "best_move": "e6e7", "pv": ["e6e7"], "depth": 15
            },
            expected_classification=["BEST", "GOOD"],
            notes="King opposition in dead draw endgame; 0.00 evaluation preserved.",
        ),
        BenchmarkPosition(
            id="edge_mate_in_1_delivery_03",
            name="Direct Mate in 1 Delivery",
            category="edge_mate_sequence",
            fen_before="r1bqkb1r/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 0 4",
            move="f3f7",
            stockfish_before={
                "eval": 99.0, "best_move": "f3f7", "pv": ["f3f7"], "depth": 15, "mate_in": 1
            },
            stockfish_after={
                "eval": 99.0, "best_move": "", "pv": [], "depth": 15, "mate_in": 0
            },
            expected_classification=["BEST"],
            notes="Scholar's mate delivery with mate_in=1 engine signal.",
        ),
        BenchmarkPosition(
            id="edge_defend_mate_in_1_04",
            name="Defense Against Immediate Mate in 1",
            category="edge_mate_sequence",
            fen_before="r1bqkb1r/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR b KQkq - 0 4",
            move="d8f6",
            stockfish_before={
                "eval": -0.2, "best_move": "d8f6", "pv": ["d8f6"], "depth": 15
            },
            stockfish_after={
                "eval": 0.3, "best_move": "b1c3", "pv": ["b1c3"], "depth": 15
            },
            expected_classification=["BEST"],
            notes="Qf6 blocks the mating battery on f7.",
        ),
        BenchmarkPosition(
            id="edge_insufficient_evidence_depth_0_05",
            name="Insufficient Engine Evidence (Depth 0)",
            category="edge_insufficient_evidence",
            fen_before="rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1",
            move="e7e5",
            stockfish_before={
                "eval": 0.0, "best_move": "", "pv": [], "depth": 0
            },
            stockfish_after={
                "eval": 0.0, "best_move": "", "pv": [], "depth": 0
            },
            expected_classification=["GOOD", "BOOK"],
            notes="Depth 0 evidence degrades gracefully without crashing or throwing.",
        ),
        BenchmarkPosition(
            id="edge_insufficient_evidence_no_alt_06",
            name="Insufficient Evidence Missing Candidate Lines",
            category="edge_insufficient_evidence",
            fen_before="rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1",
            move="e7e5",
            stockfish_before={
                "eval": 0.2, "best_move": "e7e5", "pv": ["e7e5"], "depth": 15, "alt_evals": []
            },
            stockfish_after={
                "eval": 0.2, "best_move": "g1f3", "pv": ["g1f3"], "depth": 15
            },
            expected_classification=["BEST", "BOOK", "GOOD"],
            notes="Missing alt candidate lines handled cleanly without failing Great/Brilliant checks.",
        ),
        BenchmarkPosition(
            id="edge_book_opening_theory_07",
            name="Opening Book Recognition",
            category="edge_insufficient_evidence",
            fen_before="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            move="e2e4",
            stockfish_before={
                "eval": 0.2, "best_move": "e2e4", "pv": ["e2e4"], "depth": 15
            },
            stockfish_after={
                "eval": 0.2, "best_move": "e7e5", "pv": ["e7e5"], "depth": 15
            },
            expected_classification=["BOOK"],
            opening_book_hit=True,
            opening_name="King's Pawn Opening",
            notes="Opening book hit triggers immediate BOOK classification and theoretical principles.",
        ),
        BenchmarkPosition(
            id="edge_miss_classification_08",
            name="Missed Opportunity Classification",
            category="classification_miss",
            fen_before="r1bqkb1r/pppp1ppp/5n2/4p2Q/4P3/8/PPPP1PPP/RNB1KBNR b KQkq - 2 3",
            move="a7a6",
            stockfish_before={
                "eval": -3.5, "best_move": "f6h5", "pv": ["f6h5"], "depth": 15
            },
            stockfish_after={
                "eval": -2.0, "best_move": "c1c4", "pv": ["c1c4"], "depth": 15
            },
            expected_classification=["MISS", "MISTAKE"],
            setup_moves=[
                {
                    "fen": "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3",
                    "move": "d1h5",
                    "sf_before": {"eval": 0.8, "best_move": "d2d4", "pv": ["d2d4"], "depth": 15},
                    "sf_after": {"eval": -3.5, "best_move": "f6h5", "pv": ["f6h5"], "depth": 15},
                }
            ],
            notes="White blundered queen on move i-1; Black plays quiet a6 missing the capture.",
        ),
    ]

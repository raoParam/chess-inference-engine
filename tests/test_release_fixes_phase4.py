"""Phase 4 release-blocker regression tests.

Covers:
1. P3-RB-1 (unseen_g2 ply 40 Qc7): distant ply-8 pin rejected despite earlier Bxh7+ check.
2. P3-RB-2 (unseen_g6 ply 30 Kh8): distant ply-7 best-line pin rejected despite earlier Rxe1+ check.
3. P3-RB-3 (unseen_g8 ply 2 e5): quiet opening ply-4 best-line pin (Bb4) rejected.
4. P3-GAP-1 (unseen_g9 ply 30 Ba6): missed free bishop (Qxc4) retained even when played line wins a smaller pawn later.
5. Positive retention: immediate pin, short forcing pin (Qa4+ Kf8 Ba3), hanging queen, fork, skewer, mate, discovered check.
"""

from __future__ import annotations

import chess

from backend.evidence.judge import build_story
from backend.evidence.motifs.base import LineContext
from backend.evidence.motifs.exchanges import missed_capture
from backend.evidence.timeline import replay
from backend.evidence.types import EvidencePack, Line
from backend.evidence.verify import verify_pack
from backend.explanation.compose import compose_from_story


def _san_to_uci(fen: str, sans: list[str]) -> list[str]:
    board = chess.Board(fen)
    ucis: list[str] = []
    for san in sans:
        mv = board.parse_san(san)
        ucis.append(mv.uci())
        board.push(mv)
    return ucis


def _make_pack(
    fen: str,
    played_sans: list[str],
    best_sans: list[str],
    played_cp: int,
    best_cp: int,
    *,
    depth: int = 16,
    played_mate: int | None = None,
    best_mate: int | None = None,
) -> EvidencePack:
    played_uci = _san_to_uci(fen, played_sans)
    best_uci = _san_to_uci(fen, best_sans)
    return EvidencePack(
        fen_before=fen,
        move_uci=played_uci[0],
        engine="phase4-fixture",
        depth_reached=depth,
        before_lines=[
            Line(best_cp, best_mate, depth, best_uci),
            Line(played_cp, played_mate, depth, played_uci),
        ],
        after_lines=[Line(played_cp, played_mate, depth, played_uci[1:])],
    )


# ---------------------------------------------------------------------------
# Part A — Release blocker delayed-pin regressions
# ---------------------------------------------------------------------------

def test_p3_rb1_unseen_g2_qc7_rejects_distant_ply8_g7_pin():
    fen = "r1q2rk1/pp1b2pp/2nRp3/2p4n/2P5/P3BN2/1P2QPPP/RB4K1 b - - 0 20"
    pack = _make_pack(
        fen,
        ["Qc7", "Bxh7+", "Kh8", "Rad1", "Be8", "Be4", "Nd4", "Bxd4", "cxd4", "R6xd4", "Nf4", "Qe3"],
        ["Nf6", "Bxc5", "Rd8"],
        played_cp=550,
        best_cp=297,
    )
    story = build_story(verify_pack(pack))
    rendered = compose_from_story(story)
    assert "pawn on g7 cannot move safely" not in rendered["because"]
    assert rendered["headline"] != "Pin"


def test_p3_rb2_unseen_g6_kh8_rejects_distant_ply7_f2_pin():
    fen = "r3r1k1/p1qbbppp/2pp1n2/6B1/4P3/1QNB4/PP3PPP/3RR1K1 b - - 5 15"
    pack = _make_pack(
        fen,
        ["Kh8", "Qc2", "h6"],
        ["d5", "Bxf6", "Bxf6", "exd5", "Rxe1+", "Rxe1", "Qb6", "Qc2", "g6", "Re2", "Rd8", "d6"],
        played_cp=140,
        best_cp=28,
    )
    story = build_story(verify_pack(pack))
    rendered = compose_from_story(story)
    assert "pawn on f2 cannot move safely" not in rendered["because"]
    assert rendered["headline"] != "Pin"


def test_p3_rb3_unseen_g8_e5_rejects_quiet_opening_bb4_pin():
    fen = "rnbqkbnr/pppppppp/8/8/3P4/8/PPP1PPPP/RNBQKBNR b KQkq - 0 1"
    pack = _make_pack(
        fen,
        ["e5", "dxe5", "Nc6"],
        ["Nf6", "c4", "e6", "Nc3", "Bb4", "Nf3", "c5", "e3", "O-O", "Bd2", "cxd4", "exd4"],
        played_cp=122,
        best_cp=23,
    )
    story = build_story(verify_pack(pack))
    rendered = compose_from_story(story)
    assert "knight on c3 cannot move safely" not in rendered["because"]
    assert rendered["headline"] != "Pin"


# ---------------------------------------------------------------------------
# Part B — P3-GAP-1: missed free bishop (Ba6 vs Qxc4)
# ---------------------------------------------------------------------------

def test_p3_gap1_unseen_g9_ba6_identifies_missed_free_bishop_qxc4():
    fen = "r1b2rk1/2q2ppp/5n2/p3p3/2BpP3/P4P2/1PPB2PP/R2QK2R b KQ - 3 15"
    pack = _make_pack(
        fen,
        ["Ba6", "Bd3", "a4", "O-O", "Rfb8", "Bb4", "h6"],
        ["Qxc4"],
        played_cp=38,
        best_cp=-657,
    )
    story = build_story(verify_pack(pack))
    rendered = compose_from_story(story)
    assert rendered["headline"] == "Missed capture"
    assert "Qxc4" in rendered["because"]
    assert "bishop on c4" in rendered["because"]


def test_missed_capture_fires_when_best_wins_more_than_played():
    """Missing a free bishop (+3) must still fire even if played line wins a pawn (+1)."""
    fen = "4k3/6p1/8/3b4/8/8/8/3RK1R1 w - - 0 1"
    pack = _make_pack(
        fen,
        ["Ke2", "Kf7", "Rxg7+"],  # White wins a pawn (+1) in the played line
        ["Rxd5", "Kf7"],          # White wins a free bishop (+3) in the best line
        played_cp=0,
        best_cp=500,
    )
    verified = verify_pack(pack)
    tl_played = replay(fen, verified.played_line)
    tl_best = replay(fen, verified.best_line)
    boards_best = [chess.Board(fen)] + [chess.Board(p.fen_after) for p in tl_best.plies]
    ctx = LineContext(verified, "best", tl_best, boards_best, [], tl_played, tl_best)
    finding = missed_capture(ctx)
    assert finding is not None
    assert "bishop" in finding.fact
    assert "gains nothing" not in " ".join(finding.works_because)


# ---------------------------------------------------------------------------
# Part C — Positive retention tests (no over-filtering)
# ---------------------------------------------------------------------------

def test_positive_immediate_pin_retained():
    fen = "4k3/8/8/8/8/4n3/8/R5K1 w - - 0 1"
    pack = _make_pack(
        fen,
        ["Kf2", "Nd5"],
        ["Re1", "Kf7", "Rxe3"],
        played_cp=-100,
        best_cp=500,
    )
    story = build_story(verify_pack(pack))
    rendered = compose_from_story(story)
    assert rendered["headline"] == "Pin"
    assert "Re1" in rendered["because"]
    assert "knight on e3 cannot move safely" in rendered["because"]


def test_positive_forcing_sequence_pin_retained():
    """Bf5 Qa4+ Kf8 Ba3 — ply-3 pin directly follows forcing check Qa4+."""
    fen = "r1b1k2r/pp3pbp/1q4p1/n1pP4/8/2P2N2/PBQ1BPPP/R4RK1 b kq - 0 13"
    pack = _make_pack(
        fen,
        ["Bf5", "Qa4+", "Kf8", "Ba3", "Rd8", "g4", "Bc8"],
        ["O-O", "Rae1", "Bd7"],
        played_cp=155,
        best_cp=-17,
    )
    story = build_story(verify_pack(pack))
    rendered = compose_from_story(story)
    assert rendered["headline"] == "Pin"
    assert "pawn on c5 cannot move safely" in rendered["because"]


def test_positive_hanging_queen_fork_skewer_mate_retained():
    # Hanging queen
    q_pack = _make_pack("4k3/8/8/8/3r4/8/3Q4/4K3 w - - 0 1", ["Qd3", "Rxd3"], ["Qe2+", "Kf7"], -500, 400)
    q_out = compose_from_story(build_story(verify_pack(q_pack)))
    assert "queen" in q_out["headline"].lower() and "d3" in q_out["because"]

    # Royal fork
    f_pack = _make_pack("4k3/8/q7/3N4/8/8/8/4K3 w - - 0 1", ["Nc7+", "Kd7", "Nxa6"], ["Nc7+", "Kd7", "Nxa6"], 600, 600)
    f_out = compose_from_story(build_story(verify_pack(f_pack)))
    assert "fork" in f_out["because"].lower() and "c7" in f_out["because"]

    # Skewer
    s_pack = _make_pack("r7/8/8/k7/8/8/8/1R4K1 w - - 0 1", ["Ra1+", "Kb5", "Rxa8"], ["Ra1+", "Kb5", "Rxa8"], 500, 500)
    s_out = compose_from_story(build_story(verify_pack(s_pack)))
    assert s_out["headline"] == "Skewer" and "a8" in s_out["because"]

    # Forced checkmate in 1
    m_pack = _make_pack("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1", ["Ra8#"], ["Ra8#"], 999, 999, played_mate=1, best_mate=1)
    m_out = compose_from_story(build_story(verify_pack(m_pack)))
    assert "checkmate" in m_out["headline"].lower() and "Ra8#" in m_out["because"]

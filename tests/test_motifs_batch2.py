"""Batch-two proof cases and deliberately incomplete or harmless alternatives."""

import pytest

from tests.test_motifs_batch1 import detected, golden, pack


POSITIVES = {
    "skewer": ("8/8/8/3k1q2/8/8/8/R6K w - - 0 1", ["a1a5", "d5c6", "a5f5"]),
    "discovered_attack": ("7k/8/q7/8/8/N7/8/R6K w - - 0 1", ["a3b5", "h8g8", "a1a6"]),
    "discovered_check": ("4k3/8/8/8/8/8/4N3/4R2K w - - 0 1", ["e2g3"]),
    "double_check": ("4k3/8/4N3/8/8/8/8/4R2K w - - 0 1", ["e6c7"]),
    "removal_of_defender": ("7k/8/3b4/5n2/6B1/8/8/K2R4 w - - 0 1", ["g4f5", "h8g8", "d1d6"]),
    "overloading": ("8/k2b4/1N6/3r1b1R/8/8/8/7K w - - 0 1", ["b6d7", "d5d7", "h5f5"]),
    "deflection_decoy": ("8/k7/1N6/3r1q1Q/8/8/8/7K w - - 0 1", ["b6d7", "d5d7", "h5f5"]),
    "trapped_piece": ("n6k/1R6/3B4/2P5/8/8/8/7K w - - 0 1", ["b7a7", "a8b6", "c5b6"]),
    "x_ray": ("8/8/8/3k1q2/8/8/8/R6K w - - 0 1", ["a1a5", "d5c6", "a5f5"]),
    "zwischenzug": ("7k/8/8/4p3/3P4/8/8/R2Q2K1 b - - 0 1", ["e5d4", "a1a8", "h8h7", "d1d4"]),
    "desperado": ("n6k/R7/1P1B4/2P5/8/8/8/7K b - - 0 1", ["a8b6", "c5b6"]),
    "perpetual_check": ("7k/8/8/5Q2/8/8/8/K7 w - - 0 1",
                        ["f5f8", "h8h7", "f8f7", "h7h8", "f7f8", "h8h7", "f8f7", "h7h8", "f7f8"]),
    "sacrifice": ("7k/1q6/8/8/8/2N5/8/1R4K1 w - - 0 1", ["c3b5", "b7b5", "b1b5"]),
    "promotion_threat": ("7k/8/P7/8/8/8/8/7K w - - 0 1", ["a6a7", "h8g8", "a7a8q"]),
    "back_rank_weakness": ("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1", ["a1a8"]),
}


@pytest.mark.parametrize("motif_id", POSITIVES, ids=list(POSITIVES))
def test_batch2_positive(motif_id):
    fen, moves = POSITIVES[motif_id]
    findings = detected(pack(fen, moves), motif_id)
    assert findings
    assert findings[0].works_because and findings[0].countermeasures
    if motif_id == "sacrifice":
        assert findings[0].roles["sound"] is True
        assert findings[0].roles["type"] == "piece"


@pytest.mark.parametrize("motif_id", POSITIVES, ids=list(POSITIVES))
def test_batch2_negative(motif_id):
    fen, moves = POSITIVES[motif_id]
    if motif_id == "discovered_check":
        verified = pack(*POSITIVES["discovered_attack"])
    elif motif_id == "double_check":
        verified = pack(*POSITIVES["discovered_check"])
    elif motif_id == "back_rank_weakness":
        verified = pack("6k1/5pp1/8/8/8/8/5PPP/R5K1 w - - 0 1", ["a1a8"])
    elif motif_id == "desperado":
        # The knight can escape safely to b6, but chooses the losing c7 capture.
        verified = pack("n6k/2P5/3P4/8/8/8/8/R6K b - - 0 1", ["a8c7", "d6c7"])
    elif motif_id == "trapped_piece":
        # Same attack but a legal safe escape to c7 is available.
        verified = pack("n7/1R6/7k/2P5/8/8/8/7K w - - 0 1", ["b7b8", "a8b6", "c5b6"])
    else:
        verified = pack(fen, moves[:-1])
    assert not detected(verified, motif_id)


def test_unsound_sacrifice_not_invented_for_hanging_queen():
    assert not detected(golden("queen_hangs"), "sacrifice")

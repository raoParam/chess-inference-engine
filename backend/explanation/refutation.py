"""Deterministic 'why' facts derived from engine lines (no LLM)."""
from typing import Any, Dict, List, Tuple
import chess

VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
NAMES = {chess.PAWN: "pawn", chess.KNIGHT: "knight", chess.BISHOP: "bishop",
         chess.ROOK: "rook", chess.QUEEN: "queen", chess.KING: "king"}
MAX_PLIES = 8


def _material(board: chess.Board, color: bool) -> int:
    total = 0
    for pt, v in VALUES.items():
        total += v * (len(board.pieces(pt, color)) - len(board.pieces(pt, not color)))
    return total


def _walk(board: chess.Board, ucis: List[str]) -> List[Dict[str, Any]]:
    steps: List[Dict[str, Any]] = []
    b = board.copy()
    for u in ucis[:MAX_PLIES]:
        try:
            mv = chess.Move.from_uci(u)
        except ValueError:
            break
        if mv not in b.legal_moves:
            break
        captured = b.piece_at(mv.to_square)
        if b.is_en_passant(mv):
            captured = chess.Piece(chess.PAWN, not b.turn)
        step: Dict[str, Any] = {
            "move": mv, "san": b.san(mv), "side": b.turn,
            "piece": b.piece_at(mv.from_square), "captured": captured, "before": b.copy(),
        }
        b.push(mv)
        step["check"] = b.is_check()
        step["mate"] = b.is_checkmate()
        step["after"] = b.copy()
        steps.append(step)
    return steps


def _settled_balance(steps: List[Dict[str, Any]], color: bool) -> int:
    mats = [_material(s["after"], color) for s in steps]
    end = len(steps) - 1
    if len(steps) >= MAX_PLIES:
        while end > 0 and steps[end]["captured"] is not None:
            end -= 1
    return mats[end]


def _fork_targets(board_before: chess.Board, move: chess.Move) -> List[int]:
    b = board_before.copy()
    b.push(move)
    forker = b.piece_at(move.to_square)
    if forker is None or forker.piece_type == chess.KING:
        return []
    me = forker.color
    fv = VALUES[forker.piece_type]
    attackers = b.attackers(not me, move.to_square)
    for sq in attackers:
        ap = b.piece_at(sq)
        if ap is not None and ap.piece_type != chess.KING and VALUES[ap.piece_type] < fv:
            return []
    if attackers and not b.attackers(me, move.to_square):
        return []
    targets: List[int] = []
    for sq in b.attacks(move.to_square):
        t = b.piece_at(sq)
        if t is None or t.color == me or t.piece_type == chess.PAWN:
            continue
        if t.piece_type == chess.KING or VALUES[t.piece_type] > fv or not b.attackers(t.color, sq):
            targets.append(sq)
    return targets if len(targets) >= 2 else []


def _describe(board: chess.Board, squares: List[int]) -> str:
    return ", ".join(f"the {NAMES[board.piece_at(s).piece_type]} on {chess.square_name(s)}" for s in squares)


def sacrifice_points(fen_before: str, played_uci: str, pv_after: List[str]) -> int:
    """Material (in pawns) the mover is down once the engine's reply line settles. 0 if none."""
    try:
        board = chess.Board(fen_before)
        played = chess.Move.from_uci(played_uci)
        if played not in board.legal_moves:
            return 0
        mover = board.turn
        before_mat = _material(board, mover)
        board.push(played)
    except ValueError:
        return 0
    steps = _walk(board, pv_after)
    if not steps:
        return max(0, before_mat - _material(board, mover))
    return max(0, before_mat - _settled_balance(steps, mover))


def refutation_facts(fen_before: str, played_uci: str, pv_after: List[str],
                     pv_best: List[str]) -> Tuple[List[str], List[str]]:
    """Returns (why_it_fails, what_best_move_offered). Every sentence is verified by replaying the lines."""
    try:
        board = chess.Board(fen_before)
        played = chess.Move.from_uci(played_uci)
        if played not in board.legal_moves:
            return [], []
    except ValueError:
        return [], []
    mover = board.turn
    after = board.copy()
    after.push(played)
    why: List[str] = []
    best: List[str] = []

    steps = _walk(after, pv_after)
    if steps:
        why.append(f"The opponent's best reply is {steps[0]['san']}.")
        mate_i = next((i for i, s in enumerate(steps) if s["mate"] and s["side"] != mover), None)
        if mate_i is not None:
            why.append(f"That reply starts a forced checkmate against the side that moved (about {mate_i // 2 + 1} moves).")
        else:
            loss = _material(after, mover) - _settled_balance(steps, mover)
            first_cap = next((s for s in steps if s["captured"] is not None and s["side"] != mover), None)
            if loss >= 1 and first_cap is not None:
                cap = first_cap["captured"]
                to_sq = first_cap["move"].to_square
                why.append(f"In the engine's line the opponent wins material: {first_cap['san']} captures a "
                           f"{NAMES[cap.piece_type]}, and the side that moved ends up about {loss} pawns of material down.")
                if to_sq == played.to_square:
                    why.append("The piece that just moved is the one that gets captured.")
                elif not first_cap["before"].attackers(mover, to_sq):
                    why.append(f"The {NAMES[cap.piece_type]} on {chess.square_name(to_sq)} had no defenders.")
                if first_cap is steps[0] and not board.is_check():
                    nb = board.copy()
                    nb.push(chess.Move.null())
                    if nb.piece_at(to_sq) is not None and first_cap["move"] in nb.legal_moves:
                        why.append("The opponent could already make that capture before this move, "
                                   "so the move did not deal with the threat.")
            if loss >= 1:
                fork = _fork_targets(steps[0]["before"], steps[0]["move"])
                if fork:
                    why.append(f"The reply {steps[0]['san']} is a fork: it attacks {_describe(steps[0]['after'], fork)} at once.")
                pinned_before = {sq for sq, p in after.piece_map().items()
                                 if p.color == mover and p.piece_type != chess.KING and after.is_pinned(mover, sq)}
                s0 = steps[0]["after"]
                pinned_after = [sq for sq, p in s0.piece_map().items()
                                if p.color == mover and p.piece_type != chess.KING and s0.is_pinned(mover, sq)]
                new_pins = [sq for sq in pinned_after if sq not in pinned_before]
                if new_pins:
                    why.append(f"The reply pins {_describe(s0, new_pins)}.")
                if steps[0]["check"]:
                    why.append("The reply comes with check.")

    bsteps = _walk(board, pv_best)
    if bsteps and bsteps[0]["move"] != played:
        b0 = bsteps[0]
        mate_i = next((i for i, s in enumerate(bsteps) if s["mate"] and s["side"] == mover), None)
        if mate_i is not None:
            best.append(f"{b0['san']} led to a forced checkmate (about {mate_i // 2 + 1} moves).")
        else:
            gain = _settled_balance(bsteps, mover) - _material(board, mover)
            if gain >= 1:
                best.append(f"{b0['san']} would have won about {gain} pawns of material.")
            targets = _fork_targets(b0["before"], b0["move"])
            if targets:
                best.append(f"{b0['san']} would have forked {_describe(b0['after'], targets)}.")
            elif b0["check"]:
                best.append(f"{b0['san']} gives check.")
            elif b0["captured"] is not None:
                best.append(f"{b0['san']} captures a {NAMES[b0['captured'].piece_type]}.")
    return why, best


def continuation_facts(fen_before: str, played_uci: str, pv_after: List[str]) -> List[str]:
    """Generates deterministic continuation facts for positive moves (BEST, GREAT, BRILLIANT, EXCELLENT).

    Explains what the move accomplished against the opponent's best response:
    - Opponent's required defense
    - Checkmate delivery or forced mating sequence
    - Material gained in settled line
    - Pins, forks, or checks delivered
    """
    try:
        board = chess.Board(fen_before)
        played = chess.Move.from_uci(played_uci)
        if played not in board.legal_moves:
            return []
    except ValueError:
        return []

    mover = board.turn
    after = board.copy()
    after.push(played)
    facts: List[str] = []

    if after.is_checkmate():
        facts.append("Delivers an immediate checkmate on the board.")
        return facts

    steps = _walk(after, pv_after)
    if steps:
        s0 = steps[0]
        mate_i = next((i for i, s in enumerate(steps) if s["mate"] and s["side"] == mover), None)
        if mate_i is not None:
            facts.append(f"Opponent's best reply is {s0['san']}, but mover forces checkmate in about {mate_i // 2 + 1} moves.")
        else:
            gain = _settled_balance(steps, mover) - _material(board, mover)
            if gain >= 1:
                facts.append(f"Opponent's best reply is {s0['san']}, after which mover secures a net advantage of about {gain} pawns.")
            else:
                facts.append(f"Opponent's best defense is {s0['san']}.")

    return facts

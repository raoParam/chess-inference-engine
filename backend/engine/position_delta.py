"""Position Delta facts extractor.

Layer: Layer 1 — Facts
Responsibility: Extracts purely objective, mechanical board observations (piece movement,
captures, attack changes, defender changes, line openings, king safety, material, mobility,
tactical flags, pawn structure) between two chess states.
"""

from typing import Any, Dict, List, Optional, Set
import chess
from backend.models import PositionDelta

PIECE_NAMES: Dict[chess.PieceType, str] = {
    chess.PAWN: "pawn",
    chess.KNIGHT: "knight",
    chess.BISHOP: "bishop",
    chess.ROOK: "rook",
    chess.QUEEN: "queen",
    chess.KING: "king",
}

PIECE_VALUES: Dict[str, int] = {
    "pawn": 1,
    "knight": 3,
    "bishop": 3,
    "rook": 5,
    "queen": 9,
    "king": 99,
}

MATERIAL_CENTIPAWNS: Dict[str, int] = {
    "pawn": 100,
    "knight": 300,
    "bishop": 300,
    "rook": 500,
    "queen": 900,
    "king": 0,
}


def extract_piece_movement(
    board_before: chess.Board,
    move: chess.Move,
    board_after: chess.Board,
) -> Dict[str, Any]:
    """Extracts piece movement, capture, castling, promotion, and en passant details."""
    piece_obj = board_before.piece_at(move.from_square)
    piece_moved = PIECE_NAMES.get(piece_obj.piece_type, "unknown") if piece_obj else "unknown"

    from_square = chess.square_name(move.from_square)
    to_square = chess.square_name(move.to_square)
    color = "white" if board_before.turn == chess.WHITE else "black"

    is_en_passant = board_before.is_en_passant(move)
    is_castling = board_before.is_castling(move)
    is_promotion = move.promotion is not None
    promoted_to = PIECE_NAMES.get(move.promotion) if move.promotion else None

    captured_piece: Optional[str] = None
    if is_en_passant:
        captured_piece = "pawn"
    else:
        target_piece = board_before.piece_at(move.to_square)
        if target_piece:
            captured_piece = PIECE_NAMES.get(target_piece.piece_type)

    return {
        "piece_moved": piece_moved,
        "from_square": from_square,
        "to_square": to_square,
        "color": color,
        "captured_piece": captured_piece,
        "is_castling": is_castling,
        "is_en_passant": is_en_passant,
        "is_promotion": is_promotion,
        "promoted_to": promoted_to,
    }


def extract_attack_changes(
    board_before: chess.Board,
    move: chess.Move,
    board_after: chess.Board,
) -> Dict[str, Any]:
    """Extracts attack map changes on and from the moved piece."""
    my_color = board_before.turn
    opp_color = not my_color
    opp_name = "white" if opp_color == chess.WHITE else "black"

    attackers_before_sq = board_before.attackers(opp_color, move.from_square)
    attackers_before = [
        f"{opp_name}_{PIECE_NAMES[board_before.piece_at(sq).piece_type]}_{chess.square_name(sq)}"
        for sq in attackers_before_sq
        if board_before.piece_at(sq)
    ]

    attackers_after_sq = board_after.attackers(opp_color, move.to_square)
    attackers_after = [
        f"{opp_name}_{PIECE_NAMES[board_after.piece_at(sq).piece_type]}_{chess.square_name(sq)}"
        for sq in attackers_after_sq
        if board_after.piece_at(sq)
    ]

    min_attacker_val: Optional[int] = None
    if attackers_after_sq:
        values = [
            PIECE_VALUES[PIECE_NAMES[board_after.piece_at(sq).piece_type]]
            for sq in attackers_after_sq
            if board_after.piece_at(sq)
        ]
        if values:
            min_attacker_val = min(values)

    attacks_from_orig = board_before.attacks(move.from_square)
    enemy_attacked_before = [
        f"{opp_name}_{PIECE_NAMES[board_before.piece_at(sq).piece_type]}_{chess.square_name(sq)}"
        for sq in attacks_from_orig
        if board_before.piece_at(sq) and board_before.piece_at(sq).color == opp_color
    ]

    attacks_from_dest = board_after.attacks(move.to_square)
    enemy_attacked_after = [
        f"{opp_name}_{PIECE_NAMES[board_after.piece_at(sq).piece_type]}_{chess.square_name(sq)}"
        for sq in attacks_from_dest
        if board_after.piece_at(sq) and board_after.piece_at(sq).color == opp_color
    ]

    new_attacked = [p for p in enemy_attacked_after if p not in enemy_attacked_before]
    removed_attacked = [p for p in enemy_attacked_before if p not in enemy_attacked_after]

    return {
        "new_attackers_on_moved_piece": attackers_after,
        "removed_attackers_on_moved_piece": attackers_before,
        "new_pieces_attacked_by_move": new_attacked,
        "removed_pieces_attacked_by_move": removed_attacked,
        "moved_piece_attacked": len(attackers_after) > 0,
        "moved_piece_attacker_value": min_attacker_val,
    }


def extract_defender_changes(
    board_before: chess.Board,
    move: chess.Move,
    board_after: chess.Board,
) -> Dict[str, Any]:
    """Extracts defender count changes for the moved piece and all friendly pieces."""
    my_color = board_before.turn

    moved_piece_defs_before = len(board_before.attackers(my_color, move.from_square))
    moved_piece_defs_after = len(board_after.attackers(my_color, move.to_square))

    pieces_losing: List[Dict[str, Any]] = []
    pieces_gaining: List[Dict[str, Any]] = []

    for sq in chess.SQUARES:
        if sq == move.from_square or sq == move.to_square:
            continue

        p_before = board_before.piece_at(sq)
        p_after = board_after.piece_at(sq)

        if p_before and p_after and p_before.color == my_color and p_after.color == my_color:
            defs_before = len(board_before.attackers(my_color, sq))
            defs_after = len(board_after.attackers(my_color, sq))

            if defs_after < defs_before:
                pieces_losing.append({
                    "piece": PIECE_NAMES[p_after.piece_type],
                    "square": chess.square_name(sq),
                    "before": defs_before,
                    "after": defs_after,
                })
            elif defs_after > defs_before:
                pieces_gaining.append({
                    "piece": PIECE_NAMES[p_after.piece_type],
                    "square": chess.square_name(sq),
                    "before": defs_before,
                    "after": defs_after,
                })

    return {
        "moved_piece_defender_count_before": moved_piece_defs_before,
        "moved_piece_defender_count_after": moved_piece_defs_after,
        "pieces_losing_defenders": pieces_losing,
        "pieces_gaining_defenders": pieces_gaining,
    }


def extract_line_changes(
    board_before: chess.Board,
    move: chess.Move,
    board_after: chess.Board,
) -> Dict[str, Any]:
    """Extracts opened and closed files and diagonals resulting from the move."""
    files = ["a", "b", "c", "d", "e", "f", "g", "h"]
    my_color = board_before.turn

    def get_file_pawns(board: chess.Board, f_idx: int) -> Dict[str, int]:
        w_cnt = 0
        b_cnt = 0
        for rank in range(8):
            sq = chess.square(f_idx, rank)
            p = board.piece_at(sq)
            if p and p.piece_type == chess.PAWN:
                if p.color == chess.WHITE:
                    w_cnt += 1
                else:
                    b_cnt += 1
        return {"w": w_cnt, "b": b_cnt, "total": w_cnt + b_cnt}

    opened_files: List[str] = []
    closed_files: List[str] = []
    semi_opened_files: List[str] = []

    for f_idx, f_name in enumerate(files):
        p_before = get_file_pawns(board_before, f_idx)
        p_after = get_file_pawns(board_after, f_idx)

        if p_before["total"] > 0 and p_after["total"] == 0:
            opened_files.append(f_name)
        elif p_before["total"] == 0 and p_after["total"] > 0:
            closed_files.append(f_name)

        my_k = "w" if my_color == chess.WHITE else "b"
        if p_before[my_k] > 0 and p_after[my_k] == 0:
            semi_opened_files.append(f_name)

    opened_diagonals: List[str] = []
    closed_diagonals: List[str] = []

    from_name = chess.square_name(move.from_square)
    to_name = chess.square_name(move.to_square)
    if abs(chess.square_file(move.from_square) - chess.square_file(move.to_square)) == abs(
        chess.square_rank(move.from_square) - chess.square_rank(move.to_square)
    ):
        opened_diagonals.append(f"{from_name}-{to_name}")

    return {
        "opened_files": opened_files,
        "closed_files": closed_files,
        "semi_opened_files": semi_opened_files,
        "opened_diagonals": opened_diagonals,
        "closed_diagonals": closed_diagonals,
    }


def extract_king_safety(
    board_before: chess.Board,
    move: chess.Move,
    board_after: chess.Board,
    color: str,
) -> Dict[str, Any]:
    """Computes king shelter, exposed files near king, enemy attacker proximity, and king safety delta."""
    my_color = chess.WHITE if color.lower() == "white" else chess.BLACK
    opp_color = not my_color

    def evaluate_board_king_safety(board: chess.Board) -> Dict[str, int]:
        king_sq = board.king(my_color)
        if king_sq is None:
            return {"shelter": 0, "open_files": 0, "attackers": 0}

        k_file = chess.square_file(king_sq)
        k_rank = chess.square_rank(king_sq)

        shelter_count = 0
        file_range = [f for f in [k_file - 1, k_file, k_file + 1] if 0 <= f <= 7]

        for f in file_range:
            rank_steps = [1, 2] if my_color == chess.WHITE else [-1, -2]
            for step in rank_steps:
                target_r = k_rank + step
                if 0 <= target_r <= 7:
                    sq = chess.square(f, target_r)
                    p = board.piece_at(sq)
                    if p and p.piece_type == chess.PAWN and p.color == my_color:
                        shelter_count += 1

        open_files_near_king = 0
        for f in file_range:
            has_friendly_pawn = False
            for r in range(8):
                sq = chess.square(f, r)
                p = board.piece_at(sq)
                if p and p.piece_type == chess.PAWN and p.color == my_color:
                    has_friendly_pawn = True
                    break
            if not has_friendly_pawn:
                open_files_near_king += 1

        king_zone_squares = [
            chess.square(f, r)
            for f in file_range
            for r in [k_rank - 1, k_rank, k_rank + 1]
            if 0 <= r <= 7
        ]
        enemy_attackers_set: Set[int] = set()
        for zone_sq in king_zone_squares:
            for attacker_sq in board.attackers(opp_color, zone_sq):
                enemy_attackers_set.add(attacker_sq)

        return {
            "shelter": shelter_count,
            "open_files": open_files_near_king,
            "attackers": len(enemy_attackers_set),
        }

    before_metrics = evaluate_board_king_safety(board_before)
    after_metrics = evaluate_board_king_safety(board_after)

    pawn_shelter_delta = after_metrics["shelter"] - before_metrics["shelter"]
    open_files_delta = after_metrics["open_files"] - before_metrics["open_files"]
    attackers_delta = after_metrics["attackers"] - before_metrics["attackers"]

    king_safety_delta = (pawn_shelter_delta * 1) - (open_files_delta * 2) - (attackers_delta * 1)

    return {
        "pawn_shelter_before": before_metrics["shelter"],
        "pawn_shelter_after": after_metrics["shelter"],
        "open_files_near_king_before": before_metrics["open_files"],
        "open_files_near_king_after": after_metrics["open_files"],
        "attackers_near_king_before": before_metrics["attackers"],
        "attackers_near_king_after": after_metrics["attackers"],
        "king_safety_delta": king_safety_delta,
    }


def extract_material(
    board_before: chess.Board,
    move: chess.Move,
    board_after: chess.Board,
) -> Dict[str, int]:
    """Computes material delta and captured piece value in centipawns."""
    my_color = board_before.turn

    def compute_total_material(board: chess.Board) -> int:
        total = 0
        for sq in chess.SQUARES:
            p = board.piece_at(sq)
            if p:
                val = MATERIAL_CENTIPAWNS[PIECE_NAMES[p.piece_type]]
                if p.color == my_color:
                    total += val
                else:
                    total -= val
        return total

    mat_before = compute_total_material(board_before)
    mat_after = compute_total_material(board_after)
    mat_delta = mat_after - mat_before

    captured_val = 0
    if board_before.is_en_passant(move):
        captured_val = MATERIAL_CENTIPAWNS["pawn"]
    else:
        target_piece = board_before.piece_at(move.to_square)
        if target_piece:
            captured_val = MATERIAL_CENTIPAWNS[PIECE_NAMES[target_piece.piece_type]]

    return {
        "material_delta": mat_delta,
        "captured_piece_value": captured_val,
    }


def extract_mobility(
    board_before: chess.Board,
    move: chess.Move,
    board_after: chess.Board,
) -> Dict[str, int]:
    """Computes legal move counts and mobility delta for the moving side."""
    mobility_before = board_before.legal_moves.count()

    # Mobility of the same side on next turn
    same_side_board = board_after.copy()
    same_side_board.turn = board_before.turn
    mobility_after = same_side_board.legal_moves.count()

    return {
        "mobility_before": mobility_before,
        "mobility_after": mobility_after,
        "mobility_delta": mobility_after - mobility_before,
    }


def extract_tactical_flags(
    board_before: chess.Board,
    move: chess.Move,
    board_after: chess.Board,
) -> Dict[str, Any]:
    """Extracts pins, forks, discoveries, checks, and double checks."""
    my_color = board_before.turn
    opp_color = not my_color
    opp_name = "white" if opp_color == chess.WHITE else "black"

    def get_pins(board: chess.Board) -> List[str]:
        pins: List[str] = []
        for sq in chess.SQUARES:
            p = board.piece_at(sq)
            if p and board.is_pinned(p.color, sq):
                p_col = "white" if p.color == chess.WHITE else "black"
                pins.append(f"{p_col}_{PIECE_NAMES[p.piece_type]}_{chess.square_name(sq)}")
        return pins

    pins_before = get_pins(board_before)
    pins_after = get_pins(board_after)
    new_pins = [p for p in pins_after if p not in pins_before]

    # Forks: check if moved piece attacks 2 or more enemy pieces of value >= 3 or king
    forks_available: List[str] = []
    attacks_from_to_sq = board_after.attacks(move.to_square)
    valuable_targets = [
        sq for sq in attacks_from_to_sq
        if (p := board_after.piece_at(sq)) and p.color == opp_color and (p.piece_type != chess.PAWN or board_after.is_pinned(opp_color, sq))
    ]
    if len(valuable_targets) >= 2:
        forks_available.append(chess.square_name(move.to_square))

    # Checks
    is_check = board_after.is_check()
    checkers = list(board_after.checkers())
    is_double_check = len(checkers) >= 2

    # Discovered attack: slider of my_color that did not attack a square before, but attacks it now
    discovered_attack = False
    for sq in chess.SQUARES:
        slider = board_after.piece_at(sq)
        if slider and slider.color == my_color and sq != move.to_square and slider.piece_type in [chess.BISHOP, chess.ROOK, chess.QUEEN]:
            attacks_before = board_before.attacks(sq)
            attacks_after = board_after.attacks(sq)
            new_attacks = attacks_after - attacks_before
            for attacked_sq in new_attacks:
                target = board_after.piece_at(attacked_sq)
                if target and target.color == opp_color:
                    discovered_attack = True
                    break

    # Skewers: slider moved attacks through enemy piece to a piece behind it
    skewers_created: List[str] = []
    moved_slider = board_after.piece_at(move.to_square)
    if moved_slider and moved_slider.piece_type in (chess.BISHOP, chess.ROOK, chess.QUEEN):
        f = chess.square_file(move.to_square)
        r = chess.square_rank(move.to_square)
        dirs = []
        if moved_slider.piece_type in (chess.BISHOP, chess.QUEEN):
            dirs.extend([(1, 1), (1, -1), (-1, 1), (-1, -1)])
        if moved_slider.piece_type in (chess.ROOK, chess.QUEEN):
            dirs.extend([(1, 0), (-1, 0), (0, 1), (0, -1)])

        for df, dr in dirs:
            p1_sq = None
            p1_piece = None
            p2_sq = None
            p2_piece = None
            cur_f = f + df
            cur_r = r + dr
            while 0 <= cur_f <= 7 and 0 <= cur_r <= 7:
                sq = chess.square(cur_f, cur_r)
                p = board_after.piece_at(sq)
                if p:
                    if p.color == my_color:
                        break
                    if p1_sq is None:
                        p1_sq = sq
                        p1_piece = p
                    else:
                        p2_sq = sq
                        p2_piece = p
                        break
                cur_f += df
                cur_r += dr

            if p1_sq is not None and p2_sq is not None and p1_piece and p2_piece:
                if p2_piece.piece_type != chess.KING:
                    v1 = PIECE_VALUES.get(p1_piece.piece_type, 0)
                    v2 = PIECE_VALUES.get(p2_piece.piece_type, 0)
                    is_skewer = False
                    if p1_piece.piece_type == chess.KING:
                        is_skewer = True
                    elif v1 > v2:
                        attacker_defs = bool(board_after.attackers(my_color, move.to_square))
                        p1_can_capture = move.to_square in board_after.attacks(p1_sq)
                        v_slider = PIECE_VALUES.get(moved_slider.piece_type, 0)
                        if not p1_can_capture or attacker_defs or v_slider < v1:
                            is_skewer = True
                    if is_skewer:
                        skewers_created.append(f"{chess.square_name(p1_sq)}_skewer_{chess.square_name(p2_sq)}")

    return {
        "pins_on_board_before": pins_before,
        "pins_on_board_after": pins_after,
        "new_pins_created": new_pins,
        "forks_available_after": forks_available,
        "is_check": is_check,
        "is_double_check": is_double_check,
        "discovered_attack_created": discovered_attack,
        "skewers_created": skewers_created,
    }


def extract_pawn_structure(
    board_before: chess.Board,
    board_after: chess.Board,
    color: str,
) -> Dict[str, List[str]]:
    """Extracts isolated, doubled, and passed pawns for the specified player."""
    my_color = chess.WHITE if color.lower() == "white" else chess.BLACK
    opp_color = not my_color

    def get_pawn_features(board: chess.Board) -> Dict[str, List[str]]:
        isolated: List[str] = []
        doubled: List[str] = []
        passed: List[str] = []

        file_pawn_counts: Dict[int, List[int]] = {f: [] for f in range(8)}
        for sq in chess.SQUARES:
            p = board.piece_at(sq)
            if p and p.piece_type == chess.PAWN and p.color == my_color:
                file_pawn_counts[chess.square_file(sq)].append(sq)

        for f_idx, squares in file_pawn_counts.items():
            if len(squares) >= 2:
                for sq in squares:
                    doubled.append(chess.square_name(sq))

            if squares:
                adj_files = [f for f in [f_idx - 1, f_idx + 1] if 0 <= f <= 7]
                has_adj_pawn = any(len(file_pawn_counts[adj_f]) > 0 for adj_f in adj_files)
                if not has_adj_pawn:
                    for sq in squares:
                        isolated.append(chess.square_name(sq))

        # Passed pawns
        for sq in chess.SQUARES:
            p = board.piece_at(sq)
            if p and p.piece_type == chess.PAWN and p.color == my_color:
                f_idx = chess.square_file(sq)
                r_idx = chess.square_rank(sq)
                forward_ranks = range(r_idx + 1, 8) if my_color == chess.WHITE else range(0, r_idx)
                front_files = [f for f in [f_idx - 1, f_idx, f_idx + 1] if 0 <= f <= 7]

                is_passed = True
                for f in front_files:
                    for r in forward_ranks:
                        opp_p = board.piece_at(chess.square(f, r))
                        if opp_p and opp_p.piece_type == chess.PAWN and opp_p.color == opp_color:
                            is_passed = False
                            break
                    if not is_passed:
                        break

                if is_passed:
                    passed.append(chess.square_name(sq))

        return {"isolated": isolated, "doubled": doubled, "passed": passed}

    features_before = get_pawn_features(board_before)
    features_after = get_pawn_features(board_after)

    new_isolated = [sq for sq in features_after["isolated"] if sq not in features_before["isolated"]]
    new_doubled = [sq for sq in features_after["doubled"] if sq not in features_before["doubled"]]
    new_passed = [sq for sq in features_after["passed"] if sq not in features_before["passed"]]

    return {
        "new_isolated_pawns": new_isolated,
        "new_doubled_pawns": new_doubled,
        "new_passed_pawns": new_passed,
    }


def compute_position_delta(fen_before: str, move_uci: str) -> PositionDelta:
    """Computes comprehensive objective changes between position before and after a move.

    Inputs:
        fen_before: FEN string prior to the move.
        move_uci: UCI move string (e.g. 'd1h5', 'e2e4').

    Outputs:
        PositionDelta containing complete factual observations across all dimensions.

    Does NOT:
        Make subjective value judgments or classify move quality.
    """
    board_before = chess.Board(fen_before)
    move = chess.Move.from_uci(move_uci)
    if move not in board_before.legal_moves:
        raise ValueError(f"Move '{move_uci}' is illegal for FEN: {fen_before}")

    board_after = board_before.copy()
    board_after.push(move)

    color_str = "white" if board_before.turn == chess.WHITE else "black"
    move_san = board_before.san(move)

    # 1. Piece Movement
    movement = extract_piece_movement(board_before, move, board_after)

    # 2. Attacks
    attacks = extract_attack_changes(board_before, move, board_after)

    # 3. Defenders
    defenders = extract_defender_changes(board_before, move, board_after)

    # 4. Lines
    lines = extract_line_changes(board_before, move, board_after)

    # 5. King Safety
    king_safety = extract_king_safety(board_before, move, board_after, color_str)

    # 6. Material
    material = extract_material(board_before, move, board_after)

    # 7. Mobility
    mobility = extract_mobility(board_before, move, board_after)

    # 8. Tactical flags
    tactics = extract_tactical_flags(board_before, move, board_after)

    # 9. Pawn Structure
    pawns = extract_pawn_structure(board_before, board_after, color_str)

    # 10. Meta flags
    castling_changed = board_before.castling_rights != board_after.castling_rights
    checks_available = any(board_after.gives_check(m) for m in board_after.legal_moves)

    return PositionDelta(
        move_uci=move_uci,
        move_san=move_san,
        color=color_str,
        piece_moved=movement["piece_moved"],
        from_square=movement["from_square"],
        to_square=movement["to_square"],
        captured_piece=movement["captured_piece"],
        new_attackers_on_moved_piece=attacks["new_attackers_on_moved_piece"],
        removed_attackers_on_moved_piece=attacks["removed_attackers_on_moved_piece"],
        new_pieces_attacked_by_move=attacks["new_pieces_attacked_by_move"],
        removed_pieces_attacked_by_move=attacks["removed_pieces_attacked_by_move"],
        pieces_losing_defenders=defenders["pieces_losing_defenders"],
        pieces_gaining_defenders=defenders["pieces_gaining_defenders"],
        opened_files=lines["opened_files"],
        closed_files=lines["closed_files"],
        opened_diagonals=lines["opened_diagonals"],
        closed_diagonals=lines["closed_diagonals"],
        mobility_delta=mobility["mobility_delta"],
        king_safety_delta=king_safety["king_safety_delta"],
        material_delta=material["material_delta"],
        pins_created=tactics["new_pins_created"],
        forks_created=tactics["forks_available_after"],
        discoveries_created=["discovered_attack"] if tactics["discovered_attack_created"] else [],
        skewers_created=tactics["skewers_created"],
        checks_available=checks_available,
        moved_piece_attacked=attacks["moved_piece_attacked"],
        moved_piece_attacker_value=attacks["moved_piece_attacker_value"],
        moved_piece_defender_count_after=defenders["moved_piece_defender_count_after"],
        piece_moved_value=PIECE_VALUES.get(movement["piece_moved"], 0),
        new_isolated_pawns=pawns["new_isolated_pawns"],
        new_doubled_pawns=pawns["new_doubled_pawns"],
        new_passed_pawns=pawns["new_passed_pawns"],
        castling_rights_changed=castling_changed,
        is_check=tactics["is_check"],
        is_checkmate=board_after.is_checkmate(),
        is_castling=movement["is_castling"],
        is_en_passant=movement["is_en_passant"],
        is_promotion=movement["is_promotion"],
    )

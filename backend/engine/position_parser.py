"""Chess position and PGN/FEN parsing utilities.

Layer: Layer 1 Helper / Parser
Responsibility: Parses PGN game strings, validates FENs, and manages move transitions
using the python-chess library.
"""

import io
from typing import Any, Dict, List
import chess
import chess.pgn


def parse_fen(fen: str) -> chess.Board:
    """Validates and parses a FEN string into a python-chess Board object.

    Inputs:
        fen: FEN board position string.

    Outputs:
        chess.Board object initialized with the given position.

    Does NOT:
        Run Stockfish calculation or extract position delta facts.

    Raises:
        ValueError: If FEN string is syntactically or semantically invalid.
    """
    try:
        board = chess.Board(fen)
        if not board.is_valid():
            raise ValueError(f"FEN represents an invalid board state: {board.status()}")
        return board
    except Exception as exc:
        raise ValueError(f"Invalid FEN string provided: {exc}") from exc


def apply_move(fen: str, move: str) -> str:
    """Applies a chess move (in UCI or SAN format) to a position and returns the resulting FEN.

    Inputs:
        fen: Valid current position FEN.
        move: Move representation in UCI format (e.g. 'e2e4', 'd1h5') or SAN format (e.g. 'e4', 'Qh5').

    Outputs:
        Resulting FEN string after move execution.

    Does NOT:
        Compute delta facts or evaluate strategic quality.

    Raises:
        ValueError: If FEN is invalid or move is illegal in the given position.
    """
    board = parse_fen(fen)

    move_obj: chess.Move
    try:
        # First attempt parsing as UCI
        move_obj = chess.Move.from_uci(move)
        if move_obj not in board.legal_moves:
            # Fall back to SAN parsing
            move_obj = board.parse_san(move)
    except Exception:
        try:
            # Attempt SAN parsing if UCI parsing failed
            move_obj = board.parse_san(move)
        except Exception as exc:
            raise ValueError(f"Move '{move}' is illegal or invalid for FEN '{fen}': {exc}") from exc

    if move_obj not in board.legal_moves:
        raise ValueError(f"Move '{move}' is illegal for FEN '{fen}'.")

    board.push(move_obj)
    return board.fen()


def parse_pgn(pgn_str: str) -> List[Dict[str, Any]]:
    """Parses a full PGN game text into a chronological sequence of move transitions.

    Inputs:
        pgn_str: Full PGN game text including headers and move notation.

    Outputs:
        List of move dictionaries, each containing:
            - "move_number": int (1-based full move number)
            - "color": str ("white" or "black")
            - "san": str (Standard Algebraic Notation, e.g. "Qh5")
            - "uci": str (UCI notation, e.g. "d1h5")
            - "fen_before": str (FEN prior to move)
            - "fen_after": str (FEN immediately following move)

    Does NOT:
        Perform engine analysis or tactical concept evaluation.

    Raises:
        ValueError: If PGN text cannot be parsed as a valid chess game.
    """
    if not pgn_str or not pgn_str.strip():
        raise ValueError("PGN string cannot be empty.")

    pgn_io = io.StringIO(pgn_str.strip())
    game = chess.pgn.read_game(pgn_io)

    if game is None or game.errors:
        err_msg = f": {game.errors}" if game and game.errors else "."
        raise ValueError(f"Failed to parse valid chess game from PGN string{err_msg}")

    moves_list: List[Dict[str, Any]] = []
    board = game.board()

    for node in game.mainline():
        move = node.move
        fen_before = board.fen()
        color = "white" if board.turn == chess.WHITE else "black"
        move_number = board.fullmove_number
        san = board.san(move)
        uci = move.uci()

        board.push(move)
        fen_after = board.fen()

        moves_list.append({
            "move_number": move_number,
            "color": color,
            "san": san,
            "uci": uci,
            "fen_before": fen_before,
            "fen_after": fen_after,
        })

    return moves_list


def pv_to_san(fen: str, pv_uci: List[str], max_moves: int = 10) -> str:
    """Converts a sequence of UCI moves to formatted SAN string using chess.Board.variation_san."""
    try:
        board = chess.Board(fen)
        legal_moves: List[chess.Move] = []
        for uci_str in pv_uci[:max_moves]:
            try:
                move = chess.Move.from_uci(uci_str)
            except Exception:
                break
            if move in board.legal_moves:
                legal_moves.append(move)
                board.push(move)
            else:
                break

        if not legal_moves:
            return ""

        start_board = chess.Board(fen)
        return start_board.variation_san(legal_moves)
    except Exception:
        return ""

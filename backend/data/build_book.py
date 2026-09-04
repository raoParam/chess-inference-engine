"""Builds the canonical opening book JSON for fast 0ms theoretical opening lookup."""

import json
import os
import chess

OPENINGS = [
    # General / Starting
    ([], "Starting Position", "A00", ["e4", "d4", "Nf3", "c4"]),
    (["e4"], "King's Pawn Opening", "B00", ["e5", "c5", "e6", "c6", "d6", "d5", "Nf6"]),
    (["d4"], "Queen's Pawn Opening", "A40", ["d5", "Nf6", "f5", "e6", "d6"]),
    (["c4"], "English Opening", "A10", ["e5", "c5", "Nf6", "e6", "g6"]),
    (["Nf3"], "Réti Opening", "A04", ["d5", "Nf6", "c5", "g6"]),
    (["f4"], "Bird's Opening", "A02", ["d5", "e5", "Nf6"]),
    (["b3"], "Nimzo-Larsen Attack", "A01", ["e5", "d5", "Nf6"]),
    (["g3"], "King's Fianchetto Opening", "A00", ["e5", "d5"]),

    # Open Game (1. e4 e5)
    (["e4", "e5"], "King's Pawn Game: Open Game", "C20", ["Nf3", "Nc3", "Bc4", "f4", "d4"]),
    (["e4", "e5", "Nf3"], "King's Knight Opening", "C40", ["Nc6", "Nf6", "d6"]),
    (["e4", "e5", "Nf3", "Nc6"], "King's Knight Opening: Normal Continuation", "C44", ["Bc4", "Bb5", "d4", "Nc3", "c3"]),
    (["e4", "e5", "Nf3", "Nc6", "Bc4"], "Italian Game", "C50", ["Bc5", "Nf6", "Be7", "d6"]),
    (["e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5"], "Italian Game: Giuoco Piano", "C50", ["c3", "d3", "O-O", "Nc3", "b4"]),
    (["e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "c3"], "Italian Game: Giuoco Piano, Main Line", "C53", ["Nf6", "Qe7", "d6"]),
    (["e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "b4"], "Evans Gambit", "C51", ["Bxb4"]),
    (["e4", "e5", "Nf3", "Nc6", "Bc4", "Nf6"], "Two Knights Defense", "C55", ["d3", "Ng5", "d4"]),
    (["e4", "e5", "Nf3", "Nc6", "Bc4", "Nf6", "Ng5"], "Two Knights Defense: Fried Liver / Knight Attack", "C57", ["d5"]),
    (["e4", "e5", "Nf3", "Nc6", "Bb5"], "Ruy Lopez", "C60", ["a6", "Nf6", "d6", "f5", "Bc5"]),
    (["e4", "e5", "Nf3", "Nc6", "Bb5", "a6"], "Ruy Lopez: Morphy Defense", "C68", ["Ba4", "Bxc6"]),
    (["e4", "e5", "Nf3", "Nc6", "Bb5", "a6", "Ba4"], "Ruy Lopez: Morphy Defense, Columbus Variation", "C70", ["Nf6", "d6", "b5"]),
    (["e4", "e5", "Nf3", "Nc6", "Bb5", "a6", "Ba4", "Nf6"], "Ruy Lopez: Open / Closed Variations", "C80", ["O-O", "d3", "Qe2"]),
    (["e4", "e5", "Nf3", "Nc6", "Bb5", "a6", "Ba4", "Nf6", "O-O"], "Ruy Lopez: Closed Main Line", "C84", ["Be7", "Nxe4", "b5"]),
    (["e4", "e5", "Nf3", "Nc6", "Bb5", "Nf6"], "Ruy Lopez: Berlin Defense", "C65", ["O-O", "d3", "Qe2", "Nc3"]),
    (["e4", "e5", "Nf3", "Nc6", "d4"], "Scotch Game", "C45", ["exd4"]),
    (["e4", "e5", "Nf3", "Nc6", "d4", "exd4"], "Scotch Game: Accepted", "C45", ["Nxd4", "Bc4", "c3"]),
    (["e4", "e5", "Nf3", "Nc6", "d4", "exd4", "Nxd4"], "Scotch Game: Main Line", "C45", ["Nf6", "Bc5", "Qh4"]),
    (["e4", "e5", "Nf3", "Nc6", "Nc3"], "Three Knights Opening", "C46", ["Nf6", "Bc5", "g6", "Bb4"]),
    (["e4", "e5", "Nf3", "Nc6", "Nc3", "Nf6"], "Four Knights Game", "C47", ["Bb5", "d4", "Bc4", "g3"]),
    (["e4", "e5", "Nf3", "Nc6", "Nc3", "Nf6", "Bb5"], "Four Knights Game: Spanish Variation", "C48", ["Bb4", "Nd4", "a6"]),
    (["e4", "e5", "Nf3", "Nf6"], "Petrov's Defense (Russian Game)", "C42", ["Nxe5", "d4", "Nc3"]),
    (["e4", "e5", "Nf3", "d6"], "Philidor Defense", "C41", ["d4", "Bc4", "Nc3"]),
    (["e4", "e5", "Nc3"], "Vienna Game", "C25", ["Nf6", "Nc6", "Bc5"]),
    (["e4", "e5", "f4"], "King's Gambit", "C30", ["exf4", "d5", "Bc5", "Nf6"]),
    (["e4", "e5", "Bc4"], "Bishop's Opening", "C23", ["Nf6", "Bc5", "Nc6"]),

    # Sicilian Defense (1. e4 c5)
    (["e4", "c5"], "Sicilian Defense", "B20", ["Nf3", "Nc3", "c3", "d4", "f4"]),
    (["e4", "c5", "Nf3"], "Sicilian Defense: Open Preparation", "B27", ["d6", "Nc6", "e6", "g6", "a6"]),
    (["e4", "c5", "Nf3", "d6"], "Sicilian Defense: Modern Line", "B50", ["d4", "Bb5+", "c3"]),
    (["e4", "c5", "Nf3", "d6", "d4"], "Sicilian Defense: Open Sicilian", "B53", ["cxd4"]),
    (["e4", "c5", "Nf3", "d6", "d4", "cxd4"], "Sicilian Defense: Open Sicilian Exchange", "B53", ["Nxd4"]),
    (["e4", "c5", "Nf3", "d6", "d4", "cxd4", "Nxd4"], "Sicilian Defense: Open Main Line", "B54", ["Nf6", "g6", "e6", "a6"]),
    (["e4", "c5", "Nf3", "d6", "d4", "cxd4", "Nxd4", "Nf6"], "Sicilian Defense: Classical / Najdorf Setup", "B56", ["Nc3"]),
    (["e4", "c5", "Nf3", "d6", "d4", "cxd4", "Nxd4", "Nf6", "Nc3"], "Sicilian Defense: Open Four Knights", "B56", ["a6", "g6", "Nc6", "e6"]),
    (["e4", "c5", "Nf3", "d6", "d4", "cxd4", "Nxd4", "Nf6", "Nc3", "a6"], "Sicilian Defense: Najdorf Variation", "B90", ["Be3", "Bg5", "Be2", "f4", "h3"]),
    (["e4", "c5", "Nf3", "d6", "d4", "cxd4", "Nxd4", "Nf6", "Nc3", "g6"], "Sicilian Defense: Dragon Variation", "B70", ["Be3", "Be2", "f4", "Bc4"]),
    (["e4", "c5", "Nf3", "Nc6"], "Sicilian Defense: Old Sicilian", "B30", ["d4", "Bb5", "Nc3", "c3"]),
    (["e4", "c5", "Nf3", "e6"], "Sicilian Defense: French Variation", "B40", ["d4", "c3", "Nc3", "d3"]),
    (["e4", "c5", "c3"], "Sicilian Defense: Alapin Variation", "B22", ["d5", "Nf6", "e6"]),
    (["e4", "c5", "Nc3"], "Sicilian Defense: Closed Sicilian", "B23", ["Nc6", "d6", "e6", "g6"]),

    # French Defense (1. e4 e6)
    (["e4", "e6"], "French Defense", "C00", ["d4", "d3", "Nf3", "c4"]),
    (["e4", "e6", "d4"], "French Defense: Normal Line", "C00", ["d5", "c5"]),
    (["e4", "e6", "d4", "d5"], "French Defense: Main Line", "C01", ["Nc3", "Nd2", "e5", "exd5"]),
    (["e4", "e6", "d4", "d5", "Nc3"], "French Defense: Paulsen Variation", "C10", ["Nf6", "Bb4", "dxe4"]),
    (["e4", "e6", "d4", "d5", "e5"], "French Defense: Advance Variation", "C02", ["c5"]),
    (["e4", "e6", "d4", "d5", "Nd2"], "French Defense: Tarrasch Variation", "C03", ["Nf6", "c5", "Be7"]),
    (["e4", "e6", "d4", "d5", "exd5"], "French Defense: Exchange Variation", "C01", ["exd5"]),

    # Caro-Kann Defense (1. e4 c6)
    (["e4", "c6"], "Caro-Kann Defense", "B10", ["d4", "Nf3", "Nc3", "c4"]),
    (["e4", "c6", "d4"], "Caro-Kann Defense: Main Line", "B12", ["d5", "g6"]),
    (["e4", "c6", "d4", "d5"], "Caro-Kann Defense: Classical Setup", "B12", ["Nc3", "Nd2", "e5", "exd5"]),
    (["e4", "c6", "d4", "d5", "Nc3"], "Caro-Kann Defense: Main Variation", "B15", ["dxe4"]),
    (["e4", "c6", "d4", "d5", "e5"], "Caro-Kann Defense: Advance Variation", "B12", ["Bf5", "c5"]),
    (["e4", "c6", "d4", "d5", "exd5"], "Caro-Kann Defense: Exchange Variation", "B13", ["cxd5"]),

    # Scandinavian & Alekhine
    (["e4", "d5"], "Scandinavian Defense", "B01", ["exd5", "Nf3"]),
    (["e4", "d5", "exd5"], "Scandinavian Defense: Accepted", "B01", ["Qxd5", "Nf6"]),
    (["e4", "d5", "exd5", "Qxd5"], "Scandinavian Defense: Main Line", "B01", ["Nc3"]),
    (["e4", "Nf6"], "Alekhine's Defense", "B02", ["e5", "Nc3", "d3"]),

    # Pirc / Modern Defense
    (["e4", "d6"], "Pirc Defense", "B07", ["d4", "Nf3", "Nc3"]),
    (["e4", "d6", "d4"], "Pirc Defense: Main Line", "B07", ["Nf6", "g6"]),
    (["e4", "d6", "d4", "Nf6"], "Pirc Defense: Classical Line", "B07", ["Nc3", "Bd3", "f3"]),
    (["e4", "d6", "d4", "Nf6", "Nc3"], "Pirc Defense: Three Pawns / Classical", "B07", ["g6", "e5", "c6"]),
    (["e4", "g6"], "Modern Defense", "B06", ["d4", "Nf3", "c4"]),

    # Queen's Pawn / Queen's Gambit (1. d4 d5)
    (["d4", "d5"], "Queen's Pawn Game: Closed Game", "D00", ["c4", "Nf3", "Bf4", "Nc3", "e3"]),
    (["d4", "d5", "Bf4"], "London System", "D00", ["Nf6", "e6", "c5", "Bf5"]),
    (["d4", "d5", "Nf3"], "Queen's Pawn: Zukertort Variation", "D02", ["Nf6", "e6", "c5"]),
    (["d4", "d5", "c4"], "Queen's Gambit", "D06", ["e6", "c6", "dxc4", "Nc6", "e5"]),
    (["d4", "d5", "c4", "e6"], "Queen's Gambit Declined", "D30", ["Nc3", "Nf3", "cxd5"]),
    (["d4", "d5", "c4", "e6", "Nc3"], "Queen's Gambit Declined: Main Line", "D31", ["Nf6", "c6", "Be7", "c5"]),
    (["d4", "d5", "c4", "e6", "Nc3", "Nf6"], "Queen's Gambit Declined: Three Knights", "D35", ["Bg5", "Nf3", "cxd5"]),
    (["d4", "d5", "c4", "c6"], "Slav Defense", "D10", ["Nf3", "Nc3", "cxd5"]),
    (["d4", "d5", "c4", "c6", "Nf3"], "Slav Defense: Three Knights", "D11", ["Nf6", "e6", "dxc4"]),
    (["d4", "d5", "c4", "dxc4"], "Queen's Gambit Accepted", "D20", ["Nf3", "e3", "e4", "Nc3"]),

    # Indian Defenses (1. d4 Nf6)
    (["d4", "Nf6"], "Indian Defense", "A45", ["c4", "Nf3", "g3", "Bg5", "Bf4"]),
    (["d4", "Nf6", "Nf3"], "King's Indian / Torre Setup", "A46", ["g6", "e6", "d5"]),
    (["d4", "Nf6", "c4"], "Indian Defense: Main Line", "A50", ["g6", "e6", "c5", "d6"]),
    (["d4", "Nf6", "c4", "g6"], "King's Indian / Grünfeld Defense", "E60", ["Nc3", "Nf3", "g3", "f3"]),
    (["d4", "Nf6", "c4", "g6", "Nc3"], "King's Indian Setup", "E61", ["Bg7", "d5"]),
    (["d4", "Nf6", "c4", "g6", "Nc3", "Bg7"], "King's Indian Defense", "E61", ["e4", "Nf3", "g3", "f3"]),
    (["d4", "Nf6", "c4", "g6", "Nc3", "Bg7", "e4"], "King's Indian Defense: Main Line", "E70", ["d6", "O-O"]),
    (["d4", "Nf6", "c4", "g6", "Nc3", "Bg7", "e4", "d6"], "King's Indian Defense: Classical Variation", "E90", ["Nf3", "f3", "Be2", "f4"]),
    (["d4", "Nf6", "c4", "g6", "Nc3", "d5"], "Grünfeld Defense", "D80", ["cxd5", "Nf3", "Bf4", "Qb3"]),
    (["d4", "Nf6", "c4", "e6"], "East Indian Defense", "E00", ["Nc3", "Nf3", "g3"]),
    (["d4", "Nf6", "c4", "e6", "Nc3"], "Nimzo-Indian / Queen's Indian Setup", "E20", ["Bb4", "d5", "b6", "c5"]),
    (["d4", "Nf6", "c4", "e6", "Nc3", "Bb4"], "Nimzo-Indian Defense", "E20", ["e3", "Qc2", "Nf3", "a3", "f3"]),
    (["d4", "Nf6", "c4", "e6", "Nf3"], "Queen's Indian / Bogo-Indian Setup", "E10", ["b6", "d5", "Bb4+"]),
    (["d4", "Nf6", "c4", "e6", "Nf3", "b6"], "Queen's Indian Defense", "E12", ["g3", "Nc3", "a3", "e3"]),
    (["d4", "Nf6", "c4", "c5"], "Benoni Defense", "A56", ["d5", "Nf3", "e3"]),
    (["d4", "f5"], "Dutch Defense", "A80", ["g3", "c4", "Nf3", "Nc3"]),
]

def build_book():
    book = {}
    for move_list, name, eco, rec_moves in OPENINGS:
        b = chess.Board()
        for m in move_list:
            b.push_san(m)
        key = b.epd()
        book[key] = {
            "name": name,
            "eco": eco,
            "moves": rec_moves,
        }

    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)))
    out_path = os.path.join(out_dir, "opening_book.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(book, f, indent=2)
    print(f"Generated {len(book)} canonical opening book positions.")

if __name__ == "__main__":
    build_book()

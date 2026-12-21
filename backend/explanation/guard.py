"""Reject unsupported factual references and malformed coaching responses."""

import json
import re
import chess

from backend.evidence.types import MotifEvidence, MoveEffect, Story

LIMITS = {"headline": 100, "because": 420, "line": 160, "lesson": 180}
WORD_LIMITS = {"headline": 8, "because": 45, "lesson": 20}
VOICE_FAILURES = {"banned vocabulary", "copied fact sentences"}
FORMAT_FAILURES = {"invalid JSON", "expected exactly headline, because, line and lesson", "invalid text field or length"}
BANNED = re.compile(
    r"\b(?:centipawns?|eval(?:uation)?s?|depth|engines?|pv|stockfish|swap(?:s|ped|ping)?|legally|capturer|see)\b"
    r"|the computer says|static\s+exchange|in the line|points? of material|the captured piece has no legal recapture",
    re.I,
)
SQUARE = re.compile(r"[a-h][1-8]", re.I)
PIECE = re.compile(r"\b(king|queen|rook|bishop|knight|pawn)s?\b", re.I)
WORDS = {word: index for index, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
)}
MATERIAL = re.compile(r"\b(\d+|" + "|".join(WORDS) + r")\s+points?\b", re.I)
UNKNOWN_AMOUNT = re.compile(r"\b(?:\w+[- ])?(?:hundred|thousand|million|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[- ]\w+)?\s+points?\b", re.I)


def _number(token: str) -> int:
    return int(token) if token.isdigit() else WORDS[token.lower()]


def parse_json_object(output: str | dict | None) -> dict | None:
    if isinstance(output, dict):
        return output
    if not isinstance(output, str):
        return None
    text = output.strip()
    if text.startswith("```"):
        text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text, flags=re.I)
    start = text.find("{")
    if start < 0:
        return None
    try:
        value, _ = json.JSONDecoder().raw_decode(text[start:])
    except (ValueError, TypeError):
        return None
    return value if isinstance(value, dict) else None


def _normalise(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def _copied_facts(data: dict, story: Story) -> bool:
    facts = set()
    for finding in [story.main, *story.support]:
        if finding is not None:
            sentences = [finding.fact]
            if isinstance(finding, MotifEvidence):
                sentences.extend(finding.works_because)
            for sentence in sentences:
                facts.update(_normalise(part) for part in re.split(r"(?<=[.!?])\s+", sentence) if part.strip())
    fields = [" " + _normalise(data[key]) + " " for key in ("headline", "because", "lesson")]
    return sum(any(f" {fact} " in field for field in fields) for fact in facts if fact) >= 2


def required_capture_headline(story: Story) -> str | None:
    finding = story.main
    if isinstance(finding, MotifEvidence) and finding.motif_id == "hanging_piece" and finding.roles.get("capture_defence_fact"):
        owner = story.mover.title() if finding.side == "mover" else ("Black" if story.mover == "white" else "White")
        return f"{owner} loses the {finding.pieces[0]}"
    return None


def only_immediate_mate_defence(finding: MotifEvidence) -> str | None:
    for counter in finding.countermeasures:
        if counter.name == "prevent mate in one" and re.search(r"\b1 effective,", counter.detail) and "0 unknown" in counter.detail:
            safe = re.search(r"([A-Za-z0-9+=#-]+) \(effective\)", counter.detail)
            if safe:
                return safe.group(1)
    return None


def guard_verdict(output: str | dict | None, story: Story, *, check_copy: bool = True) -> tuple[bool, str]:
    """Validate exact keys, proof sequence and factual vocabulary with a safe reason."""
    if output is None:
        return False, "provider returned no response"
    data = parse_json_object(output)
    if data is None:
        return False, "invalid JSON"
    if not isinstance(data, dict) or set(data) != set(LIMITS):
        return False, "expected exactly headline, because, line and lesson"
    if any(not isinstance(data[key], str) or (key != "line" and not data[key].strip()) for key in LIMITS):
        return False, "invalid text field or length"
    if data["line"].split() != story.proof_line_san:
        return False, "SAN line differs from verified proof"
    text = " ".join(data.values())
    squares = set(story.proof_squares)
    pieces = set(story.proof_pieces)
    numbers = set()
    for finding in [story.main, *story.support]:
        if isinstance(finding, MotifEvidence):
            squares.update(finding.squares)
            pieces.update(finding.pieces)
            numbers.add(abs(finding.impact.material_swing))
            for fact in [finding.fact, *finding.works_because]:
                numbers.update(_number(value) for value in MATERIAL.findall(fact))
            for counter in finding.countermeasures:
                squares.update(sq.lower() for sq in SQUARE.findall(counter.detail))
        elif isinstance(finding, MoveEffect):
            squares.update(finding.squares)
            pieces.update(finding.pieces)
        elif finding is not None:
            pieces.update(piece.lower() for piece in PIECE.findall(finding.fact))
    if not {sq.lower() for sq in SQUARE.findall(text)} <= squares:
        return False, "unsupported square"
    if not {piece.lower() for piece in PIECE.findall(text)} <= pieces:
        return False, "unsupported piece"
    if not {_number(value) for value in MATERIAL.findall(text)} <= numbers:
        return False, "unsupported material amount"
    if UNKNOWN_AMOUNT.search(text):
        return False, "unsupported written material amount"
    prose = SQUARE.sub("", MATERIAL.sub("", text))
    if re.search(r"\d", prose):
        return False, "unsupported number"
    if story.type == "STATIC" and not re.search(r"\b(may|might|could|possibly|usually)\b", data["because"], re.I):
        return False, "static explanation lacks hedging"
    if story.type == "UNEXPLAINED" and "a deeper line" not in data["because"].lower():
        return False, "unexplained story lacks deeper-line wording"
    if isinstance(story.main, MotifEvidence):
        prior_guard = story.main.roles.get("capture_defence_fact")
        if prior_guard and _normalise(prior_guard) not in _normalise(data["because"]):
            return False, "missing verified original capture defender"
        headline = required_capture_headline(story)
        if headline and data["headline"].strip().rstrip(".").casefold() != headline.casefold():
            return False, "incorrect or unverified material-loss headline"
        only_defence = only_immediate_mate_defence(story.main)
        if only_defence and only_defence not in data["because"]:
            return False, "missing verified only defence"
        king_square = story.main.roles.get("king")
        if story.main.impact.mate_in is not None and king_square:
            winner = story.mover if story.main.side == "mover" else ("black" if story.mover == "white" else "white")
            declared_winner = re.match(r"\s*(white|black)\s+(?:delivers|mates|checkmates)\b", data["headline"], re.I)
            if declared_winner and declared_winner.group(1).lower() != winner:
                return False, "incorrect mating side"
            claims = re.findall(r"\bking (?:is |was )?mated on ([a-h][1-8])\b", text, re.I)
            if any(square.lower() != king_square for square in claims):
                return False, "incorrect mated king square"
            board = chess.Board(story.fen_before)
            positions = [board.copy(stack=False)]
            for san in story.proof_line_san:
                board.push_san(san)
                positions.append(board.copy(stack=False))
            for piece, square in re.findall(r"\b(king|queen|rook|bishop|knight|pawn) on ([a-h][1-8])\b", text, re.I):
                kind = chess.PIECE_NAMES.index(piece.lower())
                target = chess.parse_square(square.lower())
                if not any(position.piece_type_at(target) == kind for position in positions):
                    return False, "incorrect piece-square relation"
            for piece, targets in re.findall(
                r"\b(king|queen|rook|bishop|knight|pawn)(?: on [a-h][1-8])? covers ((?:[a-h][1-8](?:,?\s+(?:and\s+)?|,\s*)?)+)",
                data["because"], re.I,
            ):
                kind = chess.PIECE_NAMES.index(piece.lower())
                occupied = board.occupied & ~chess.BB_SQUARES[board.king(board.turn)]
                for square in SQUARE.findall(targets):
                    attackers = board.attackers(not board.turn, chess.parse_square(square.lower()), occupied)
                    if not any(board.piece_type_at(attacker) == kind for attacker in attackers):
                        return False, "incorrect mate-square coverage"
            if any("is covered by" in fact for fact in story.main.works_because) and re.search(
                r"\b(?:all|every) (?:escape |flight )?squares? (?:are |is )?(?:blocked|covered|occupied) by [^.;]+own (?:pieces|pawns)\b", text, re.I
            ):
                return False, "incorrect claim that friendly pieces block every escape"
    if isinstance(story.main, MoveEffect):
        alternatives = [effect for effect in [story.main, *story.support]
                        if isinstance(effect, MoveEffect) and effect.line == "best"]
        if alternatives and story.classification not in {"BEST", "GREAT", "BRILLIANT", "EXCELLENT", "GOOD", "BOOK"}:
            board = chess.Board(story.fen_before)
            played = board.san(chess.Move.from_uci(story.move_uci))
            alternative_san = alternatives[0].fact.split(" ", 1)[0]
            if played not in data["because"] or alternative_san not in data["because"]:
                return False, "missing played-versus-best move comparison"
    if any(len(data[key]) > maximum for key, maximum in LIMITS.items()) or any(
        len(data[key].split()) > int(maximum * 1.2) for key, maximum in WORD_LIMITS.items()
    ):
        return False, "invalid text field or length"
    if BANNED.search(text):
        return False, "banned vocabulary"
    if check_copy and _copied_facts(data, story):
        return False, "copied fact sentences"
    return True, "verified schema, SAN, factual vocabulary and voice"


def guard(output: str | dict, story: Story, *, check_copy: bool = True) -> bool:
    return guard_verdict(output, story, check_copy=check_copy)[0]

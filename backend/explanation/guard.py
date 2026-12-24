"""Reject unsupported factual references and malformed coaching responses."""

import json
import re
import chess

from backend.evidence.types import MotifEvidence, MoveEffect, Story
from backend.evidence.requirements import mate_escapes, required_facts_for

LIMITS = {"headline": 100, "because": 420, "line": 160, "lesson": 180}
WORD_LIMITS = {"headline": 8, "because": 45, "lesson": 20}
VOICE_FAILURES = {"banned vocabulary", "copied fact sentences", "redundant move squares", "verified fact is hedged", "repeated headline"}
FORMAT_FAILURES = {"invalid JSON", "expected exactly headline, because, line and lesson", "invalid text field or length"}
UCI = re.compile(r"(?<!\w)[a-h][1-8][a-h][1-8][qrbn]?(?!\w)", re.I)
SAN = re.compile(r"(?<!\w)(?:O-O(?:-O)?[+#]?|0-0(?:-0)?[+#]?|[KQRBN](?:[a-h][1-8]?|[1-8])?x?[a-h][1-8][+#]?|[a-h]x[a-h][1-8](?:=[QRBN])?[+#]?|[a-h][1-8](?:=[QRBN][+#]?|[+#]))(?!\w)")
PAWN_MOVE_CONTEXT = re.compile(r"\b(?:play(?:ed|ing)?|prefer(?:red)?|choose|chose|instead of|move)\s+([a-h][1-8])\b", re.I)
PAWN_MOVE_SUBJECT = re.compile(r"(?<!\w)([a-h][1-8])\s+(?:is preferred|would\s+(?:be|develop|castle|attack|block|win|lose)|was the only move|is the better move)\b", re.I)
UNEXPLAINED_DENY = re.compile(r"\b(?:weaken\w*|strengthen\w*|loses? time|wast\w*|attack\w*|defend\w*|develop\w*|open\w*|block\w*|expos\w*|threat\w*|sacrific\w*|fork\w*|pin\w*|mate\w*|hang\w*|traps?|material|pawn|bishop|knight|rook|queen|king|center|centre|tempo|space|because|since)\b", re.I)
UNEXPLAINED_WORDS = set("""a an the this that these move moves played play preferred prefer better
choice option alternative alternatives line deeper deep few several reason reasons may might could is
are was were be remains remain needs need closer look uncertain unclear clear yet explain explains
explanation reveal reveals clarify clarifies difference change position more to than instead of
for over white black compare strongest replies before choosing consider carefully other candidate
check further examine not no known shown available why worth looking at into it its one after reply
would should can cannot find found likely perhaps""".split())
BANNED = re.compile(
    r"\b(?:centipawns?|eval(?:uation)?s?|depth|engines?|pv|uci|stockfish|swap(?:s|ped|ping)?|legally|capturer|see)\b"
    r"|the computer says|static\s+exchange|in the line|points? of material|the captured piece has no legal recapture",
    re.I,
)
SQUARE = re.compile(r"[a-h][1-8]", re.I)
PIECE = re.compile(r"\b(king|queen|rook|bishop|knight|pawn)s?\b", re.I)
WORDS = {word: index for index, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
)}
MATERIAL = re.compile(r"\b(\d+|" + "|".join(WORDS) + r")(?:\s+|-)points?\b", re.I)
MATE_COUNT = re.compile(r"\bmate in (\d+|" + "|".join(WORDS) + r")\b", re.I)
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


def normalise_moves(data: dict | None, story: Story) -> dict | None:
    """Convert only known, replayed UCI moves to SAN before validating prose."""
    if not isinstance(data, dict):
        return data
    return {key: UCI.sub(lambda match: story.allowed_moves.get(match[0].lower(), match[0]), value)
            if isinstance(value, str) else value for key, value in data.items()}


def failure_class(reason: str) -> str:
    if reason in FORMAT_FAILURES:
        return "FORMAT"
    if reason in VOICE_FAILURES:
        return "VOICE"
    if reason.startswith("missing ") or reason.endswith("lacks hedging") or reason == "unexplained story lacks deeper-line wording":
        return "OMISSION"
    if reason == "provider returned no response" or reason.startswith("Provider failure:"):
        return "PROVIDER"
    if reason == "verified schema, SAN, factual vocabulary and voice":
        return "PASS"
    return "HALLUCINATION"


def _contains_detail(text: str, detail: str) -> bool:
    # Preserve case and check/mate suffixes on move tokens.
    if SAN.fullmatch(detail) or re.fullmatch(r"[a-h][1-8]", detail):
        return bool(re.search(r"(?<!\w)" + re.escape(detail) + r"(?!\w)", text))
    text = _normalise(text.replace("’", "'"))
    detail = _normalise(detail.replace("’", "'"))
    return bool(re.search(r"(?<!\w)" + re.escape(detail) + r"\w*(?!\w)", text))


def _missing_required(data: dict, story: Story) -> list[str]:
    missing = []
    for fact in story.required_facts or required_facts_for(story):
        prose = " ".join(data[key] for key in ("headline", "because", "lesson")) if fact.scope == "prose" else data["because"]
        spans = re.split(r"[.!?;]", prose) if fact.scope == "clause" else [prose]
        if not any(all(any(_contains_detail(span, alias) for alias in group) for group in fact.groups)
                   for span in spans):
            missing.append(fact.text)
    return missing


def _normalise(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def _incorrect_relations(text: str, story: Story) -> str | None:
    if not story.fen_before:
        return None
    root = chess.Board(story.fen_before)
    positions = [root]
    sides: dict[str, set[str]] = {}
    for tokens in ([story.played_san], [story.preferred_san], story.proof_line_san):
        board = root.copy(stack=False)
        for san in filter(None, tokens):
            sides.setdefault(san, set()).add("white" if board.turn else "black")
            board.push_san(san)
            positions.append(board.copy(stack=False))
    for color, piece, square in re.findall(
        r"\b(?:(white|black)(?:'s|’s)?\s+)?(king|queen|rook|bishop|knight|pawn) on ([a-h][1-8])\b", text, re.I
    ):
        kind, target = chess.PIECE_NAMES.index(piece.lower()), chess.parse_square(square.lower())
        if not any(position.piece_type_at(target) == kind and
                   (not color or position.color_at(target) == (color.lower() == "white")) for position in positions):
            return "incorrect piece-square relation"
    for color, san in re.findall(r"\b(white|black)\s+(?:plays?|played|chooses?|chose|replies(?: with)?|responds(?: with)?)\s+(\S+)", text, re.I):
        san = san.rstrip(".,;")
        if san in sides and color.lower() not in sides[san]:
            return "incorrect moving side"
    return None


def _incorrect_escape_claim(text: str, finding: MotifEvidence) -> bool:
    """Validate square-to-piece claims in either common grammatical order."""
    escapes = {square: (relation, kinds) for square, relation, kinds in mate_escapes(finding)}
    square_list = r"[a-h][1-8](?:(?:,\s*(?:and\s+)?|\s+and\s+|\s+) *[a-h][1-8])*"
    piece = r"(king|queen|rook|bishop|knight|pawn)(s?)"
    passive = re.compile(rf"({square_list})\s+(?:is |are )?(blocked|covered|guarded|controlled|attacked) by (?:the |its |a |king['’]s own |own )*{piece}\b", re.I)
    active = re.compile(rf"\b{piece}\s+(?:attacks\s+)?(blocks?|covers?|guards?|controls?|attacks?)\s+({square_list})\b", re.I)
    claims = [(targets, verb, kind, plural) for targets, verb, kind, plural in passive.findall(text)]
    claims += [(targets, verb, kind, plural) for kind, plural, verb, targets in active.findall(text)]
    for targets, verb, kind, plural in claims:
        relation = "blocked" if verb.lower().startswith("block") else "covered"
        squares = SQUARE.findall(targets)
        if relation == "blocked" and not plural and len(squares) > 1:
            return True
        for square in squares:
            expected = escapes.get(square.lower())
            if expected and (relation != expected[0] or kind.lower() not in expected[1]):
                return True
    return False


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
    if isinstance(finding, MotifEvidence) and finding.motif_id == "hanging_piece":
        owner = story.mover.title() if finding.side == "mover" else ("Black" if story.mover == "white" else "White")
        return f"{owner} hangs the {finding.pieces[0]}"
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
    allowed_san = set(story.allowed_moves.values()) | set(story.proof_line_san) | {story.played_san, story.preferred_san}
    if isinstance(story.main, MotifEvidence):
        allowed_san.add(only_immediate_mate_defence(story.main))
    if UCI.search(text) or any(token not in allowed_san for token in SAN.findall(text)):
        return False, "unsupported SAN or UCI move token"
    prose_text = " ".join(data[key] for key in ("headline", "because", "lesson"))
    if story.material_swing <= 0 and re.search(rf"(?<!\w){re.escape(story.played_san)}\s+(?:wins?|won)\s+(?:the |a |an )?(?:pawn|knight|bishop|rook|queen|piece|material)\b", prose_text, re.I):
        return False, "capture does not gain net material at the quiet end"
    if any(token not in allowed_san for token in PAWN_MOVE_CONTEXT.findall(prose_text) + PAWN_MOVE_SUBJECT.findall(prose_text)):
        return False, "unsupported pawn move token"
    for note in story.key_line:
        san = re.escape(note.san)
        if not note.tags.get("forced") and re.search(
            rf"(?<!\w){san}(?!\w)\s*(?:\(\s*)?(?:is |was )?(?:the only (?:legal )?(?:move|reply)|forced)\b"
            rf"|\bforc(?:es|ed|ing)\s+(?:the king to play |a reply of )?{san}(?!\w)", prose_text, re.I
        ):
            return False, "unsupported forced move"
        if not note.tags.get("forced") and note.san.startswith("K"):
            destination = re.escape(note.uci[2:4])
            if re.search(rf"\bking\s+(?:(?:is|was|gets)\s+)?forced\s+(?:to|onto)\s+{destination}\b", prose_text, re.I):
                return False, "unsupported forced move"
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
    relation_error = _incorrect_relations(prose_text, story)
    if relation_error:
        return False, relation_error
    if not {_number(value) for value in MATERIAL.findall(text)} <= numbers:
        return False, "unsupported material amount"
    if UNKNOWN_AMOUNT.search(text):
        return False, "unsupported written material amount"
    mate_counts = MATE_COUNT.findall(text)
    if mate_counts and isinstance(story.main, MotifEvidence) and story.main.impact.mate_in is not None:
        if any(_number(count) != abs(story.main.impact.mate_in) for count in mate_counts):
            return False, "unsupported mate distance"
    elif mate_counts:
        return False, "unsupported mate distance"
    prose = SQUARE.sub("", MATERIAL.sub("", MATE_COUNT.sub("", text)))
    if re.search(r"\d", prose):
        return False, "unsupported number"
    if story.type == "STATIC" and getattr(story.main, "fact_kind", None) == "principle" and not re.search(r"\b(may|might|could|possibly|usually|tends?)\b", data["because"], re.I):
        return False, "static explanation lacks hedging"
    if getattr(story.main, "fact_kind", None) == "verified" and re.search(
        r"\b(?:may|might|could|usually|tends? to)\s+(?:develop|castle|attack|occupy|open|protect|block|give up|create|restrict|fork|pin|skewer|checkmate)", data["because"], re.I
    ):
        return False, "verified fact is hedged"
    if isinstance(story.main, MoveEffect):
        for effect in [story.main, *story.support]:
            if not isinstance(effect, MoveEffect):
                continue
            if effect.effect_id == "develops_piece" and re.search(
                r"\bdevelop\w*\s+(?:the |a )?(?:knight|bishop)\s+(?:from [a-h][1-8]\s+)?to [a-h][1-8]\b", data["because"], re.I
            ):
                return False, "redundant move squares"
            if effect.effect_id == "castles" and re.search(
                r"\b(?:king|rook)\s+(?:moves?|goes?|relocates?)\s+(?:from [a-h][1-8]\s+)?to [a-h][1-8]\b", data["because"], re.I
            ):
                return False, "redundant move squares"
    if story.type == "UNEXPLAINED":
        from backend.explanation.compose import compose_from_story
        if data == compose_from_story(story):
            return True, "verified deterministic annotated continuation"
        prose = " ".join(data[key] for key in ("headline", "because", "lesson"))
        if UNEXPLAINED_DENY.search(prose):
            return False, "unexplained story invents a reason"
        for move in sorted(filter(None, allowed_san), key=len, reverse=True):
            prose = re.sub(r"(?<!\w)" + re.escape(move) + r"(?!\w)", "", prose)
        if set(re.findall(r"[a-z]+", prose.lower())) - UNEXPLAINED_WORDS:
            return False, "unexplained story invents a reason"
        if not re.search(r"\b(?:deeper line|few moves deep|several moves deep|moves deeper)\b", data["because"], re.I):
            return False, "unexplained story lacks deeper-line wording"
    if isinstance(story.main, MotifEvidence):
        # Relationship-aware pin role check: prevent attributing the pin to the piece behind
        # (e.g., claiming White's rook on a1 pins White's pawn on c3 when Black's bishop on e5 pins it).
        if story.main.motif_id == "pin":
            pinner_sq = (story.main.roles.get("pinner") or "").lower()
            behind_sq = (story.main.roles.get("behind") or "").lower()
            pinned_sq = (story.main.roles.get("pinned") or "").lower()
            if pinner_sq and behind_sq:
                for subject_sq, verb, target_sq in re.findall(
                    r"\b(?:king|queen|rook|bishop|knight|pawn)\s+(?:on\s+)?([a-h][1-8])\s+(pins?|is\s+pinning)\s+(?:the\s+|white'?s?\s+|black'?s?\s+)?(?:king|queen|rook|bishop|knight|pawn)(?:\s+on\s+([a-h][1-8]))?",
                    prose_text,
                    re.I,
                ):
                    if subject_sq.lower() == behind_sq or (subject_sq.lower() != pinner_sq):
                        return False, "incorrect pin role attribution"
                    if target_sq and pinned_sq and target_sq.lower() != pinned_sq:
                        return False, "incorrect pin target attribution"
                for target_sq, pinner_claim in re.findall(
                    r"\b(?:king|queen|rook|bishop|knight|pawn)\s+(?:on\s+)?([a-h][1-8])\s+is\s+pinned\s+by\s+(?:the\s+|white'?s?\s+|black'?s?\s+)?(?:king|queen|rook|bishop|knight|pawn)\s+(?:on\s+)?([a-h][1-8])",
                    prose_text,
                    re.I,
                ):
                    if pinner_claim.lower() != pinner_sq or (pinned_sq and target_sq.lower() != pinned_sq):
                        return False, "incorrect pin role attribution"
        # Temporal attribution check: a delayed discovered check/attack at ply >= 2
        # must not be falsely described as immediately happening on ply 0 ("The move uncovers...").
        if story.main.motif_id in {"discovered_check", "discovered_attack"} and story.main.ply_index >= 2:
            if re.search(r"\bthe move uncovers\b", prose_text, re.I):
                return False, "delayed tactic attributed directly to ply 0"
        headline = required_capture_headline(story)
        if headline:
            owner = headline.split()[0].lower()
            loser = re.search(r"\b(white|black)\s+(?:hangs|loses|gives up)\b", text, re.I)
            winner = re.search(r"\b(white|black)\s+(?:can\s+)?wins?\b", text, re.I)
            if (loser and loser[1].lower() != owner) or (winner and winner[1].lower() == owner):
                return False, "incorrect or unverified material-loss headline"
        only_defence = only_immediate_mate_defence(story.main)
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
            for san in story.proof_line_san:
                board.push_san(san)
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
            if _incorrect_escape_claim(data["because"], story.main):
                return False, "incorrect mate-square coverage"
        if only_defence and only_defence not in data["because"]:
            return False, "missing verified only defence"
    missing = _missing_required(data, story)
    if missing:
        return False, "missing required facts: " + "; ".join(missing)
    if any(len(data[key]) > maximum for key, maximum in LIMITS.items()) or any(
        len(data[key].split()) > int(maximum * 1.2) for key, maximum in WORD_LIMITS.items()
    ):
        return False, "invalid text field or length"
    if BANNED.search(text):
        return False, "banned vocabulary"
    if _normalise(data["headline"]) in _normalise(data["because"]):
        return False, "repeated headline"
    if check_copy and _copied_facts(data, story):
        return False, "copied fact sentences"
    return True, "verified schema, SAN, factual vocabulary and voice"


def guard(output: str | dict, story: Story, *, check_copy: bool = True) -> bool:
    return guard_verdict(output, story, check_copy=check_copy)[0]

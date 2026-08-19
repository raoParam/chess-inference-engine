# Chess Inference Engine — Task Breakdown

## How to Use This File

- Tasks are grouped into phases. Complete one phase before starting the next.
- Each task has an ID, a clear goal, exact inputs/outputs, and a test to verify it.
- Copy one task at a time to your AI coding agent with the `prompt.md` context.
- Mark tasks `[x]` when done.

**Agent instruction format:**
> "Here is the project prompt: [paste prompt.md]. Now complete this task: [paste task block]."

---

## Phase 0 — Project Skeleton

Goal: Set up the repo, folder structure, and verify all tools are available.
Outcome: `GET /health` works. Stockfish responds. python-chess imports cleanly.

---

### [x] TASK-001 — Initialize backend project
```
Goal:
  Create the Python backend project structure.

Create these files and folders:
  backend/
    api/
      main.py          (FastAPI app, mounts routers, CORS enabled)
      routes/
        health.py      (GET /health endpoint)
        analyze.py     (stub only — returns 501 Not Implemented)
    engine/
      __init__.py
      stockfish_client.py   (stub)
      position_parser.py    (stub)
      position_delta.py     (stub)
    inference/
      __init__.py
      concept_matcher.py    (stub)
      classifier.py         (stub)
    explanation/
      __init__.py
      template_generator.py (stub)
    knowledge/
      (empty folder with .gitkeep)
    config.py
    models.py
    requirements.txt

config.py must define:
  STOCKFISH_PATH = "/usr/bin/stockfish"   # or env variable
  STOCKFISH_DEPTH = 20
  STOCKFISH_MULTIPV = 3
  EVAL_THRESHOLDS = { "blunder": 2.0, "mistake": 0.9, "inaccuracy": 0.3 }
  SACRIFICE_COMPENSATION_THRESHOLD = 0.5

requirements.txt must include:
  fastapi, uvicorn, python-chess, stockfish, pydantic

Test:
  Run: uvicorn backend.api.main:app --reload
  Call: GET /health
  Expected: { "status": "ok", "stockfish_available": true }
```

---

### [x] TASK-002 — Initialize frontend project
```
Goal:
  Create the Next.js + TypeScript frontend project.

Setup:
  npx create-next-app@latest frontend --typescript --tailwind --app

Install additional packages:
  npm install react-chessboard chess.js

Create these placeholder files:
  frontend/
    components/
      ChessBoard.tsx       (renders a static starting position board)
      MoveList.tsx         (renders a hardcoded move list, no logic)
      ExplanationPanel.tsx (renders placeholder text)
      EvalBar.tsx          (renders a gray bar, no logic)
      LessonCard.tsx       (renders placeholder text)
    app/
      page.tsx             (Home: two buttons — Upload PGN, Enter FEN — no logic yet)
      analyze/
        [id]/
          page.tsx         (renders ChessBoard + MoveList + ExplanationPanel side by side)

Test:
  Run: npm run dev
  Open: http://localhost:3000
  Expected: Home page loads. /analyze/test loads with board visible.
  No TypeScript errors.
```

---

### [x] TASK-003 — Data models
```
Goal:
  Define all shared Python data models in models.py.

Define these dataclasses (with full type hints):
  - PositionDelta          (see prompt.md for full field list)
  - StockfishResult        { eval, best_move, pv, depth, mate_in }
  - ConceptMatch           { concept_id, confidence, evidence, disqualifiers_present }
  - MoveAnalysis           (see prompt.md for full field list)
  - GameAnalysisSummary    { total_blunders, total_mistakes, total_inaccuracies,
                             key_moments: List[MoveAnalysis], recurring_weaknesses: List[str] }

All models must also have Pydantic equivalents for API serialization
(create both dataclass and Pydantic BaseModel versions).

Test:
  Import all models successfully.
  Instantiate each model manually with dummy data.
  Serialize to JSON with no errors.
```

---

## Phase 1 — Facts Layer

Goal: Extract all mechanical facts from a chess position.
Outcome: Given any (fen_before, move, fen_after), return a complete PositionDelta.

---

### [x] TASK-004 — Stockfish client
```
Goal:
  Implement stockfish_client.py — the wrapper around Stockfish subprocess.

Functions to implement:
  analyze(fen: str, depth: int = 20, multipv: int = 3) -> StockfishResult
    - Runs Stockfish on the given FEN
    - Returns: { eval (in pawns), best_move (SAN), pv (list of UCI moves), depth, mate_in }
    - If position is a checkmate, return mate_in = 0
    - If Stockfish finds mate, return eval = +999 or -999 and mate_in = N

  compare(fen_before: str, fen_after: str) -> dict
    - Calls analyze() twice
    - Returns: { before: StockfishResult, after: StockfishResult, eval_delta: float }

Edge cases to handle:
  - Stockfish not installed → raise clear error, do not crash silently
  - FEN is invalid → raise ValueError with message
  - Timeout → raise TimeoutError after 10 seconds

Test:
  Starting position FEN: "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
  Expected eval: approximately 0.0 to +0.3
  Scholar's mate position: confirm mate_in detected
```

---

### [x] TASK-005 — Position parser
```
Goal:
  Implement position_parser.py — converts PGN or FEN input into position objects.

Functions:
  parse_pgn(pgn: str) -> List[Dict]
    - Input: full PGN string
    - Output: list of { move_number, color, san, uci, fen_before, fen_after }
    - Uses python-chess to step through each move

  parse_fen(fen: str) -> chess.Board
    - Validates FEN. Raises ValueError if invalid.
    - Returns python-chess Board object

  apply_move(fen: str, move_uci: str) -> str
    - Returns the FEN after applying the move
    - Raises ValueError if move is illegal

Test:
  Parse "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. Qh5 Nc6"
  Expected: list of 7 move dicts
  Each dict has valid fen_before and fen_after
  Verify fen_before of move 2 == fen_after of move 1
```

---

### [x] TASK-006 — Position Delta: piece movement and captures
```
Goal:
  Begin implementing position_delta.py.
  This task covers only piece movement and capture detection.

Implement:
  extract_piece_movement(board_before: chess.Board, move: chess.Move, board_after: chess.Board) -> dict
    Returns:
      {
        piece_moved: str,        # e.g. "queen"
        from_square: str,        # e.g. "d1"
        to_square: str,          # e.g. "h5"
        color: str,              # "white" | "black"
        captured_piece: str | None,
        is_castling: bool,
        is_en_passant: bool,
        is_promotion: bool,
        promoted_to: str | None
      }

Test:
  Move: Qh5 from starting position after 1.e4 e5
  Expected: piece_moved="queen", from="d1", to="h5", captured=None
  Move: exd5 (pawn captures pawn)
  Expected: piece_moved="pawn", captured_piece="pawn"
  Move: O-O (kingside castling)
  Expected: is_castling=True
```

---

### [x] TASK-007 — Position Delta: attack map changes
```
Goal:
  Extend position_delta.py with attack map analysis.

Implement:
  extract_attack_changes(board_before, move, board_after) -> dict
    Returns:
      {
        new_attackers_on_moved_piece: List[str],
          # pieces that NOW attack the square where the piece landed
          # e.g. ["black_knight_f6", "black_bishop_c8"]
        removed_attackers_on_moved_piece: List[str],
          # pieces that attacked the original square but not the new square
        new_pieces_attacked_by_move: List[str],
          # enemy pieces now attacked by the moved piece
        removed_pieces_attacked_by_move: List[str],
          # enemy pieces the moved piece no longer attacks
        moved_piece_attacked: bool,
          # is the moved piece attacked after the move?
        moved_piece_attacker_value: int | None
          # value of cheapest attacker (pawn=1, knight=3, etc.)
      }

Piece values for reference:
  pawn=1, knight=3, bishop=3, rook=5, queen=9, king=99

Test:
  Qh5 (as above): black knight f6 attacks h5
  Expected: new_attackers_on_moved_piece=["black_knight_f6"], moved_piece_attacked=True

  Bc4 (bishop to c4): no piece attacks c4
  Expected: moved_piece_attacked=False, new_attackers_on_moved_piece=[]
```

---

### [x] TASK-008 — Position Delta: defender changes
```
Goal:
  Extend position_delta.py with defender analysis.

Implement:
  extract_defender_changes(board_before, move, board_after) -> dict
    Returns:
      {
        moved_piece_defender_count_before: int,
        moved_piece_defender_count_after: int,
        pieces_losing_defenders: List[{
          piece: str,
          square: str,
          defenders_before: int,
          defenders_after: int
        }],
        pieces_gaining_defenders: List[{...same...}]
      }

Note:
  "Defender" = a same-color piece that can recapture if the piece is taken.
  Use python-chess attackers() to count defenders of each square.

Test:
  Qh5: queen moves away from d1, possibly removing a defender from another piece
  Expected: correctly identifies any piece that depended on the queen at d1

  Nf3: knight to f3
  Expected: f3 square now defended by queen on d1 if applicable
```

---

### [x] TASK-009 — Position Delta: line changes and king safety
```
Goal:
  Extend position_delta.py with line changes and king safety delta.

Implement:

  extract_line_changes(board_before, move, board_after) -> dict
    Returns:
      {
        opened_files: List[str],     # files that became fully open (no pawns)
        closed_files: List[str],
        semi_opened_files: List[str],
        opened_diagonals: List[str],
        closed_diagonals: List[str]
      }

  extract_king_safety(board_before, move, board_after, color: str) -> dict
    Returns:
      {
        pawn_shelter_before: int,    # count of friendly pawns near king
        pawn_shelter_after: int,
        open_files_near_king_before: int,
        open_files_near_king_after: int,
        attackers_near_king_before: int,
        attackers_near_king_after: int,
        king_safety_delta: int       # composite score, negative = worse
      }

Test:
  A pawn move that opens the e-file near the king
  Expected: opened_files=["e"], open_files_near_king increases
```

---

### [x] TASK-010 — Position Delta: material, mobility, tactical flags
```
Goal:
  Complete position_delta.py with material, mobility, and tactical flags.

Implement:

  extract_material(board_before, move, board_after) -> dict
    Returns:
      {
        material_delta: int,       # in centipawns; negative = material lost
        captured_piece_value: int  # 0 if no capture
      }
  
  extract_mobility(board_before, move, board_after) -> dict
    Returns:
      {
        mobility_before: int,      # legal moves for side that just moved
        mobility_after: int,       # legal moves for same side next turn (their reply options)
        mobility_delta: int
      }

  extract_tactical_flags(board_before, move, board_after) -> dict
    Returns:
      {
        pins_on_board_before: List[str],
        pins_on_board_after: List[str],
        new_pins_created: List[str],
        forks_available_after: List[str],   # squares where fork exists
        is_check: bool,
        is_double_check: bool,
        discovered_attack_created: bool
      }

Assemble:
  compute_position_delta(fen_before: str, move_uci: str) -> PositionDelta
    Calls all extract_* functions and assembles the full PositionDelta object.
    This is the single public function of this module.

Test:
  1. Qh5 → attacked=True, material_delta=0, no pins
  2. Rxe5 (rook captures pawn) → material_delta=+100 (gained pawn), captured_piece_value=100
  3. A known fork position → forks_available_after is not empty
```

---

## Phase 2 — Inference Layer

Goal: Map position facts to chess concepts.
Outcome: Given a PositionDelta, return a list of ConceptMatch objects.

---

### [x] TASK-011 — Knowledge Base: tactics concepts
```
Goal:
  Create backend/knowledge/tactics.json with the first 5 concepts.

Concepts to define (full schema per concept — see prompt.md):
  1. hanging_piece
  2. removal_of_defender
  3. fork
  4. pin
  5. material_gain

Each concept needs:
  - id, category, name
  - conditions: { required, supporting, disqualifiers }
  - confidence_rules
  - importance
  - templates: { beginner, intermediate, advanced }
  - lesson

Test:
  Load the JSON file.
  Validate all 5 entries have all required fields.
  No JSON syntax errors.
```

---

### [x] TASK-012 — Knowledge Base: development concepts
```
Goal:
  Create backend/knowledge/development.json.

Concepts to define:
  1. develops_piece              (a piece moves from its starting square)
  2. develops_with_tempo        (development + attacks enemy piece)
  3. premature_queen_movement   (queen moves before minor pieces are out)
  4. repeated_piece_movement    (same piece moves twice in opening)
  5. failure_to_develop         (a non-developing move in the opening)
  6. connecting_rooks           (move allows rooks to see each other)

Test: same as TASK-011
```

---

### [x] TASK-013 — Knowledge Base: templates
```
Goal:
  Create backend/knowledge/templates.json.
  This file contains all explanation templates, indexed by concept ID and player level.

Structure:
  {
    "hanging_piece": {
      "beginner":      "Your {piece} on {square} can be captured and has no protection.",
      "intermediate":  "Your {piece} is a hanging piece — attacked by {attacker} on {attacker_square} with {defender_count} defenders.",
      "advanced":      "{piece} hangs on {square}; {attacker} wins the exchange with no adequate recapture available."
    },
    ...one entry per concept...
  }

Also define a fallback template:
  {
    "fallback": {
      "beginner":      "This move changed the position significantly. The best move was {best_move}.",
      "intermediate":  "This move led to an evaluation change of {eval_delta} pawns. The recommended move was {best_move}.",
      "advanced":      "Evaluation shifted by {eval_delta}. Engine recommends {best_move}: {best_move_explanation}."
    }
  }

Test:
  Load file.
  Every concept in tactics.json and development.json must have a matching entry here.
  No missing keys.
```

---

### [x] TASK-014 — Concept matcher
```
Goal:
  Implement inference/concept_matcher.py (LAYER 2).

Implement:
  match_concepts(delta: PositionDelta, stockfish: StockfishResult) -> List[ConceptMatch]
    1. Load all knowledge base JSON files
    2. For each concept, evaluate its conditions against delta and stockfish data
    3. Check disqualifiers
    4. Compute confidence: "high" | "medium" | "low"
    5. Return all matched concepts sorted by importance + confidence

  evaluate_condition(condition_str: str, delta: PositionDelta, stockfish: StockfishResult) -> bool
    Parses simple condition strings like:
      "piece_attacked == true"
      "defender_count_after == 0"
      "attacker_value < target_value"
    Maps them to actual delta fields.

Design rule:
  The matcher must work off the JSON files.
  No hardcoded concept logic in Python — the JSON defines the rules.

Test:
  Qh5 scenario (queen attacked, 0 defenders):
    Expected: hanging_piece matched with high confidence

  Bc4 scenario (develops bishop, no attack):
    Expected: develops_piece matched, no hanging_piece

  Sacrifice scenario (material lost but Stockfish says positive):
    Expected: hanging_piece has low confidence or disqualified
```

---

## Phase 3 — Classification Layer

Goal: Classify move quality using multiple signals.
Outcome: Given PositionDelta + ConceptMatches + StockfishResult → classification label + reasoning chain.

---

### [x] TASK-015 — Move classifier
```
Goal:
  Implement inference/classifier.py (LAYER 3).

Implement:
  classify_move(
    delta: PositionDelta,
    concepts: List[ConceptMatch],
    stockfish_before: StockfishResult,
    stockfish_after: StockfishResult
  ) -> Tuple[str, List[str]]
    Returns: (classification_label, reasoning_chain)

Classification logic (implement in this order):
  1. Compute eval_delta = stockfish_after.eval - stockfish_before.eval
  2. Check for sacrifice: if material_delta < 0 but eval_after > -SACRIFICE_COMPENSATION_THRESHOLD → NOT a blunder
  3. Check for mate: if move leads to forced mate → BRILLIANT or BEST
  4. Check concepts: if high-confidence critical concept matched → weight toward BLUNDER/MISTAKE
  5. Apply threshold table:
       eval_delta <= -2.0 → BLUNDER
       eval_delta <= -0.9 → MISTAKE
       eval_delta <= -0.3 → INACCURACY
       eval_delta within -0.3 to 0 → GOOD
       move == stockfish best_move → BEST

Phase 1 restriction:
  Only return BLUNDER or BEST for now.
  Add other labels in later phases when explicitly tasked.

Build reasoning_chain as a list of strings explaining each step:
  ["eval dropped from +0.8 to -3.5 (delta: -4.3)",
   "hanging_piece detected (high confidence)",
   "no compensation found (eval_after: -3.5)",
   "classification: BLUNDER"]

Test:
  Qh5 scenario: eval_delta=-4.3 → BLUNDER
  Nf3 scenario: best_move match → BEST
  Bxh7+ sacrifice with mate: should NOT be BLUNDER
```

---

### [x] TASK-016 — Causal chain builder
```
Goal:
  Implement inference/causal_chain.py.

Implement:
  build_reasoning_chain(
    delta: PositionDelta,
    concepts: List[ConceptMatch],
    classification: str,
    stockfish_before: StockfishResult,
    stockfish_after: StockfishResult
  ) -> List[str]
    
    Produces an ordered list of human-readable steps, for example:
    [
      "Queen moved from d1 to h5",
      "Knight on f6 now attacks h5",
      "Queen has 0 defenders on h5",
      "Black can play Nxh5, winning the queen",
      "Material loss: queen (9) for knight (3) = net -6 points",
      "No compensation detected (eval: -3.5)",
      "Classification: BLUNDER"
    ]

Design rules:
  - Every step is one sentence, plain English
  - Steps are derived from delta fields and concept evidence, not invented
  - If a step has no evidence, it is omitted

Test:
  Run on Qh5 scenario.
  Expected: chain has 5-8 steps, all factually correct.
  No step mentions "centipawns" — use "pawns" and piece names instead.
```

---

## Phase 4 — Explanation Layer

Goal: Convert analysis into human-readable explanation text.
Outcome: Given MoveAnalysis → explanation string + lesson string, at correct player level.

---

### [x] TASK-017 — Template generator
```
Goal:
  Implement explanation/template_generator.py (LAYER 4A).

Implement:
  generate_explanation(
    concepts: List[ConceptMatch],
    delta: PositionDelta,
    stockfish: StockfishResult,
    player_level: str,
    classification: str
  ) -> Tuple[str, str]
    Returns: (explanation_text, lesson_text)

Logic:
  1. Take the highest-confidence concept match
  2. Load its template from templates.json
  3. Fill template variables using delta fields:
       {piece} → delta.piece_moved
       {square} → delta.to_square
       {attacker} → delta.new_attackers_on_moved_piece[0] (if any)
       {defender_count} → delta.moved_piece_defender_count_after
       {best_move} → stockfish.best_move
       {eval_delta} → formatted eval change
  4. Select template by player_level
  5. If no concept matched → use fallback template

Also implement:
  format_eval_delta(delta: float) -> str
    +4.3 → "improved by 4.3 pawns"
    -4.3 → "dropped by 4.3 pawns"
    0.0  → "unchanged"

Test:
  Qh5 scenario, player_level="beginner":
  Expected: "Your queen on h5 can be captured and has no protection."

  Qh5 scenario, player_level="intermediate":
  Expected: "Your queen is a hanging piece — attacked by the knight on f6 with 0 defenders."
```

---

### [x] TASK-018 — LLM generator (optional path)
```
Goal:
  Implement explanation/llm_generator.py (LAYER 4B).
  This is the optional LLM path. Template path must work without this.

Implement:
  generate_with_llm(
    delta: PositionDelta,
    concepts: List[ConceptMatch],
    stockfish: StockfishResult,
    classification: str,
    player_level: str,
    api_key: str
  ) -> Tuple[str, str] | None
    Returns: (explanation_text, lesson_text) or None if LLM unavailable

The LLM receives a structured prompt — NOT raw FEN.
Build the prompt as:
  """
  You are a chess coach explaining a move to a {player_level} player.
  
  Move: {move_san}
  Classification: {classification}
  
  Engine data:
  - Evaluation before: {eval_before}
  - Evaluation after: {eval_after}
  - Best move: {best_move}
  - Best continuation: {pv}
  
  Observed facts:
  {facts_list}
  
  Matched chess concepts:
  {concepts_list}
  
  Write a 2-3 sentence explanation. Focus on cause and effect.
  End with one reusable lesson starting with "Lesson:".
  Do not invent chess facts not listed above.
  Do not mention centipawns.
  """

Rules:
  - Use any OpenAI-compatible API endpoint from config.py
  - If the API call fails, return None silently
  - Mark output with source="llm" in response
  - Never pass raw FEN to the LLM

Test:
  Mock the API call.
  Verify the structured prompt contains all required fields.
  Verify fallback to None on API failure.
```

---

## Phase 5 — API Layer

Goal: Wire all layers into FastAPI endpoints.
Outcome: POST /analyze/move and POST /analyze/game return complete MoveAnalysis.

---

### [x] TASK-019 — Analyze move endpoint
```
Goal:
  Implement api/routes/analyze.py — POST /analyze/move.

Wire the full pipeline:
  1. Validate request (fen_before, move, player_level)
  2. Apply move: compute fen_after from fen_before + move
  3. Call stockfish_client.compare(fen_before, fen_after)
  4. Call position_delta.compute_position_delta(fen_before, move)
  5. Call concept_matcher.match_concepts(delta, stockfish_after)
  6. Call classifier.classify_move(delta, concepts, stockfish_before, stockfish_after)
  7. Call causal_chain.build_reasoning_chain(...)
  8. Call template_generator.generate_explanation(...)
     or llm_generator if use_llm=true and available
  9. Assemble MoveAnalysis
  10. Return as JSON

Add error handling:
  - Invalid FEN → 400 with clear message
  - Illegal move → 400 with clear message
  - Stockfish unavailable → 503 with message
  - LLM unavailable → silently fall back, still return 200

Test:
  POST /analyze/move with:
    fen_before: starting position after 1.e4 e5
    move: "Qh5"
    player_level: "intermediate"
  
  Expected response contains:
    classification: "BLUNDER"
    concepts_matched: includes hanging_piece
    explanation: non-empty string
    lesson: non-empty string
    reasoning_chain: list with 5+ items
```

---

### [x] TASK-020 — Analyze game endpoint
```
Goal:
  Implement POST /analyze/game.

Logic:
  1. Parse PGN → list of moves
  2. For each move, call the analyze_move pipeline
  3. Assemble list of MoveAnalysis objects
  4. Generate summary:
       total_blunders = count of BLUNDER labels
       total_mistakes = count of MISTAKE labels
       key_moments = top 3 by abs(eval_delta)
       recurring_weaknesses = most common concept IDs across the game
  5. Return { game_id, moves, summary }

Performance note:
  Run Stockfish calls with reasonable depth (depth=15 for full game, depth=20 for single move).
  Consider async or sequential — sequential is fine for now.

Test:
  POST /analyze/game with a 20-move PGN containing one known blunder (Qh5 game).
  Expected:
    summary.total_blunders >= 1
    The Qh5 move in moves[] has classification=BLUNDER
    key_moments includes the Qh5 move
```

---

## Phase 6 — Frontend Integration

Goal: Connect the React frontend to the backend API.
Outcome: User uploads PGN → sees analysis on screen.

---

### [x] TASK-021 — PGN upload and API call
```
Goal:
  Implement the home page PGN upload flow.

In frontend/app/page.tsx:
  - Textarea: user pastes PGN
  - Button: "Analyze Game"
  - On click: POST to /analyze/game
  - On success: navigate to /analyze/[game_id]
  - On error: show error message

In frontend/lib/api.ts:
  Create typed API client:
    analyzeGame(pgn: string, playerLevel: string): Promise<GameAnalysis>
    analyzeMove(fenBefore: string, move: string, playerLevel: string): Promise<MoveAnalysis>
  
  Base URL from environment variable: NEXT_PUBLIC_API_URL

Test:
  Paste a PGN → click Analyze → network tab shows POST to /analyze/game → redirects to /analyze/[id]
```

---

### [x] TASK-022 — Move list with color badges
```
Goal:
  Implement MoveList.tsx — displays moves with classification badges.

Props:
  moves: MoveAnalysis[]
  selectedMoveIndex: number
  onSelectMove: (index: number) => void

Display:
  Move number | White move [badge] | Black move [badge]

Badge colors:
  BRILLIANT  → purple  (#7c3aed)
  GREAT      → teal    (#0d9488)
  BEST       → green   (#16a34a)
  GOOD       → light green (#4ade80)
  INACCURACY → yellow  (#ca8a04)
  MISTAKE    → orange  (#ea580c)
  BLUNDER    → red     (#dc2626)

Selected move is highlighted with a border.
Clicking a move calls onSelectMove.

Test:
  Render with mock data containing one BLUNDER.
  Verify red badge appears for that move.
  Verify clicking changes selectedMoveIndex.
```

---

### [x] TASK-023 — Explanation panel
```
Goal:
  Implement ExplanationPanel.tsx — the main teaching UI.

Props:
  analysis: MoveAnalysis | null
  
Display sections (in order):
  1. Header: move notation + classification badge
  2. Eval change: "+0.8 → -3.5" with colored indicator
  3. "What changed?" — from analysis.what_changed (rendered as bullet list)
  4. "Why it matters" — analysis.explanation (prose)
  5. "Better move: {best_move}" — analysis.best_move_explanation
  6. Lesson card — analysis.lesson (highlighted box, lightbulb icon)
  7. Collapsible: "Reasoning chain" — analysis.reasoning_chain as numbered steps

If analysis is null: show "Select a move to see its explanation."

Test:
  Render with Qh5 blunder mock data.
  All 6 sections visible.
  Reasoning chain is collapsed by default, expands on click.
```

---

### [x] TASK-024 — Interactive board sync
```
Goal:
  Sync the chess board with the selected move in MoveList.

In ChessBoard.tsx:
  Props: position (FEN string), lastMove (for highlighting)
  Use react-chessboard to display position
  Highlight last move squares (from/to) in blue

In analyze/[id]/page.tsx:
  State: selectedMoveIndex
  When selectedMoveIndex changes → update board FEN to moves[selectedMoveIndex].fen_after
  Pass lastMove to ChessBoard for highlighting

Keyboard navigation:
  Left arrow key → go to previous move
  Right arrow key → go to next move

Test:
  Load a game. Click move 4. Board shows position after move 4.
  Press right arrow. Board advances to move 5.
```

---

### [x] TASK-025 — Eval bar
```
Goal:
  Implement EvalBar.tsx — visual evaluation bar.

Props:
  evalBefore: number
  evalAfter: number
  classification: string

Display:
  - Vertical bar: white portion = advantage for white
  - Clamp eval to -5 to +5 for display purposes
  - Animate from evalBefore to evalAfter on mount
  - Label: show +X.X or -X.X or "M3" for mate
  - If classification is BLUNDER: bar briefly flashes red on transition

Test:
  Render with evalBefore=0.8, evalAfter=-3.5
  Bar should go from ~60% white to ~20% white
```

---

## Phase 7 — More Chess Concepts

Goal: Expand the inference layer with more concepts and improve classification.
Outcome: The engine detects a richer set of chess patterns.

---

### [x] TASK-026 — Add pin detection to position delta
```
Goal:
  Extend position_delta.py extract_tactical_flags to detect and classify pins.

A pin is when a piece cannot move without exposing a more valuable piece to attack.

For each piece on the board after the move:
  Check if moving it would expose the king or a higher-value piece to attack.
  
  Return:
    absolute_pins: List[str]   # piece is pinned to king
    relative_pins: List[str]   # piece is pinned to higher-value piece

Add to tactics.json:
  "pin" concept with conditions:
    required: ["relative_pin_created == true OR absolute_pin_created == true"]

Test:
  Position where Bb5 pins a knight to the king.
  Expected: absolute_pins includes the knight.
```

---

### [x] TASK-027 — Add fork detection to position delta
```
Goal:
  Extend position_delta.py to detect forks created by a move.

A fork is when one piece attacks two or more valuable enemy pieces simultaneously.

Implement:
  detect_forks(board_after: chess.Board, move: chess.Move) -> List[Dict]
    For the moved piece: check how many enemy pieces it attacks.
    If it attacks 2+ pieces of value >= knight: fork detected.
    Return list of { forking_piece, targets, squares }

Add to tactics.json:
  "fork" concept with conditions:
    required: ["fork_created == true"]

Test:
  Knight fork position (Nd5 attacking queen and rook).
  Expected: fork detected, targets include queen and rook.
```

---

### [x] TASK-028 — Add full classification labels
```
Goal:
  Extend classifier.py to support all labels, not just BLUNDER and BEST.

Add MISTAKE, INACCURACY, GOOD using threshold table from prompt.md.

Also add GREAT detection:
  GREAT conditions:
    - eval improves significantly (> +0.5)
    - No material gained (not a simple winning capture)
    - A strong positional concept is matched (outpost, tempo, etc.)

Brilliant detection:
  Piece sacrifice leading to decisive advantage.

Test:
  eval_delta = -1.2 → MISTAKE
  eval_delta = -0.5 → INACCURACY
  eval_delta = -0.1 → GOOD
  move = best_move → BEST
```

---

## Phase 8 — Polish and Deployment

---

### [x] TASK-029 — Player level adaptation
```
Goal:
  Implement explanation/level_adapter.py.
  Detect or accept a player's level and adjust explanations accordingly.

Implement:
  estimate_level_from_elo(elo: int) -> str
    0–1000    → "beginner"
    1000–1600 → "intermediate"
    1600+     → "advanced"

  adapt_lesson(lesson: str, player_level: str) -> str
    beginner:      strip chess jargon, keep concrete
    intermediate:  keep concept names, add brief definition on first use
    advanced:      use standard chess terminology without definition

Test:
  Same Qh5 blunder explained at each level.
  Verify beginner version has no terms like "tempo" or "principle variation".
```

---

### [x] TASK-030 — Game summary and recurring patterns
```
Goal:
  Implement the game summary — detects patterns across the full game.

Implement in api/routes/analyze.py:
  generate_game_summary(moves: List[MoveAnalysis]) -> GameAnalysisSummary

Logic:
  total_blunders   = len([m for m in moves if m.classification == "BLUNDER"])
  total_mistakes   = len([m for m in moves if m.classification == "MISTAKE"])
  key_moments      = top 3 moves by abs(eval_delta)
  recurring_weaknesses = concept IDs that appear 2+ times across the game
  weaknesses_summary   = one sentence per recurring weakness

Test:
  Game with 3 queen moves leading to blunders.
  Expected: recurring_weaknesses includes "premature_queen_movement"
  Expected: weaknesses_summary contains actionable advice.
```

---

### [x] TASK-031 — Error states and loading UI
```
Goal:
  Add proper loading and error states to the frontend.

Loading states:
  - While /analyze/game is running: spinner + "Analyzing your game..." text
  - While /analyze/move is running: skeleton placeholder in ExplanationPanel

Error states:
  - Invalid PGN: "Could not parse PGN. Please check your input."
  - Stockfish unavailable: "Analysis service is temporarily unavailable."
  - Network error: "Could not connect to server. Please try again."

All error messages: clear, non-technical, actionable.

Test:
  Mock API error → error message appears
  Mock slow response → spinner appears then disappears
```

---

### [x] TASK-032 — Deployment configuration
```
Goal:
  Prepare both frontend and backend for production deployment.

Backend (Render):
  - Add Procfile: "web: uvicorn backend.api.main:app --host 0.0.0.0 --port $PORT"
  - Add render.yaml with buildCommand installing stockfish via apt
  - Add environment variable documentation in README
  - CORS: allow frontend domain

Frontend (Vercel):
  - Add NEXT_PUBLIC_API_URL environment variable
  - Add vercel.json if needed
  - Test build: npm run build passes with zero errors

README.md:
  - Local setup instructions
  - How to set STOCKFISH_PATH
  - How to configure optional LLM API key
  - How to run tests

Test:
  npm run build → zero errors
  uvicorn starts cleanly
  GET /health from a different origin returns 200 (CORS working)
```

---

## Phase 9 — Optional LLM Enhancement

---

### [x] TASK-033 — LLM integration and rate limiting
```
Goal:
  Integrate optional LLM path with safety guards.

Implement in config.py:
  LLM_API_URL = env("LLM_API_URL", default=None)
  LLM_API_KEY = env("LLM_API_KEY", default=None)
  LLM_MAX_CALLS_PER_GAME = 3     # only use LLM for most important moments
  LLM_ONLY_FOR_BLUNDERS = True   # only call LLM when classification == BLUNDER

Logic in analyze.py:
  Only use LLM for moves where:
    - classification == BLUNDER AND
    - no high-confidence template match exists AND
    - LLM call count for this game < LLM_MAX_CALLS_PER_GAME

  If LLM call fails or times out: fall back silently.
  Mark response: explanation_source = "llm" or "template"

Test:
  Mock LLM returning a response.
  Verify explanation_source == "llm" in response.
  Mock LLM failure → explanation_source == "template", no crash.
```

---

## Completion Checklist

### Phase 0 — Foundation
- [x] TASK-001: Backend skeleton
- [x] TASK-002: Frontend skeleton
- [x] TASK-003: Data models

### Phase 1 — Facts Layer
- [x] TASK-004: Stockfish client
- [x] TASK-005: Position parser
- [x] TASK-006: Piece movement and captures
- [x] TASK-007: Attack map changes
- [x] TASK-008: Defender changes
- [x] TASK-009: Line changes and king safety
- [x] TASK-010: Material, mobility, tactical flags

### Phase 2 — Inference Layer
- [x] TASK-011: Knowledge base: tactics
- [x] TASK-012: Knowledge base: development
- [x] TASK-013: Knowledge base: templates
- [x] TASK-014: Concept matcher

### Phase 3 — Classification
- [x] TASK-015: Move classifier
- [x] TASK-016: Causal chain builder

### Phase 4 — Explanation
- [x] TASK-017: Template generator
- [x] TASK-018: LLM generator (optional)

### Phase 5 — API
- [x] TASK-019: Analyze move endpoint
- [x] TASK-020: Analyze game endpoint

### Phase 6 — Frontend
- [x] TASK-021: PGN upload and API call
- [x] TASK-022: Move list with badges
- [x] TASK-023: Explanation panel
- [x] TASK-024: Board sync
- [x] TASK-025: Eval bar

### Phase 7 — More Concepts
- [x] TASK-026: Pin detection
- [x] TASK-027: Fork detection
- [x] TASK-028: Full classification labels

### Phase 8 — Polish
- [x] TASK-029: Player level adaptation
- [x] TASK-030: Game summary
- [x] TASK-031: Error states and loading UI
- [x] TASK-032: Deployment

### Phase 9 — Optional LLM
- [x] TASK-033: LLM integration


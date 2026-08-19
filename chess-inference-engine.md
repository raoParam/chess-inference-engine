# Chess Inference Engine — Architecture Specification v2.0

---

## 1. Project Vision

### What We Are Building

A web-based **Chess Inference Engine / AI Chess Coach** that does not merely report evaluation numbers, but explains **why** a move was good, bad, brilliant, or a blunder — in plain human language.

**Target audience:**
- Beginners (~400–1000 Elo)
- Intermediate players (~1000–1600 Elo)
- Improving players (~1600–2000 Elo)

**Product philosophy:**

Traditional engines answer:
> "What is the best move?" → `Nf3, eval: +0.8`

This engine answers:
> "Why was Qh5 a blunder, what exactly changed, and what can I learn from it?"

---

## 2. What We Are NOT Building

- Another Stockfish (calculation is delegated entirely to Stockfish)
- A grandmaster-strength engine
- A local LLM (LLM is optional and external)
- An opening database
- A replacement for human coaching

**The competitive advantage is explanation and inference — not raw engine strength.**

---

## 3. Core Architecture

The system is split into four cleanly separated layers. Each layer has one job.

```
┌─────────────────────────────────────────────────────────────┐
│                        USER INPUT                           │
│              (PGN / FEN / Move sequence)                    │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                   LAYER 1: FACTS                            │
│                   Position Analyzer                         │
│                                                             │
│  Input:  Position before + Move + Position after           │
│  Output: Mechanical, objective observations                 │
│                                                             │
│  Examples:                                                  │
│    queen_attacked = true                                    │
│    opened_file = "e"                                        │
│    king_safety_delta = -2                                   │
│    material_delta = 0                                       │
│    attacker = "black_knight"                                │
│    defender_count_before = 1, defender_count_after = 0     │
│                                                             │
│  Tool: python-chess (board geometry, attack maps, pins)     │
│  Tool: Stockfish (eval before, eval after, best move, PV)  │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                   LAYER 2: INFERENCE                        │
│                   Concept Matcher                           │
│                                                             │
│  Input:  Facts + Stockfish data                            │
│  Output: Matched chess concepts + confidence scores        │
│                                                             │
│  Examples:                                                  │
│    hanging_piece      (confidence: high)                    │
│    premature_attack   (confidence: medium)                  │
│    tempo_loss         (confidence: low)                     │
│                                                             │
│  Method: Rule-based pattern matching against               │
│          the JSON Knowledge Base                           │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                   LAYER 3: CLASSIFICATION                   │
│                   Move Classifier                           │
│                                                             │
│  Input:  Facts + Matched concepts + Stockfish eval delta   │
│  Output: Move quality label + reasoning chain              │
│                                                             │
│  Labels:  Brilliant / Great / Best / Good /                │
│           Inaccuracy / Mistake / Blunder                   │
│                                                             │
│  CRITICAL: Classification uses multiple signals,           │
│  NOT centipawn loss alone. A sacrifice is not a blunder.   │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                   LAYER 4: EXPLANATION                      │
│                   Language Generator                        │
│                                                             │
│  Path A — Deterministic (always available):                │
│    Concept → Template → Fill variables → Explanation       │
│                                                             │
│  Path B — LLM-assisted (optional enhancement):             │
│    Facts + Concepts + Stockfish → LLM → Explanation        │
│                                                             │
│  LLM is NEVER the chess calculator.                        │
│  LLM only converts structured evidence into prose.         │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                  STRUCTURED OUTPUT                          │
│                                                             │
│  {                                                          │
│    move, classification, eval_delta,                        │
│    what_changed, why_it_matters,                           │
│    best_move, continuation,                                │
│    concepts_matched, explanation, lesson                   │
│  }                                                          │
└─────────────────────────────────────────────────────────────┘
```

---

## 4. Data Flow — Detailed

### Step 1: User submits input
- PGN (full game) or FEN (single position) or a move sequence.
- User selects a specific move to analyze, OR requests full game review.

### Step 2: Position extraction
- Parser extracts: `position_before`, `move`, `position_after` in FEN.

### Step 3: Stockfish analysis
Stockfish is called **twice** — once for position before, once for position after.

```
stockfish_before = {
  eval: +0.8,
  best_move: "Nf3",
  principal_variation: ["Nf3", "Nc6", "Bc4"],
  depth: 20
}

stockfish_after = {
  eval: -3.5,
  best_move: "Nxh5",
  principal_variation: ["Nxh5", "..."],
  depth: 20
}
```

### Step 4: Position Delta calculation (Facts layer)
See Section 7.

### Step 5: Concept matching (Inference layer)
Facts are compared against the Knowledge Base. Matches are returned with confidence.

### Step 6: Classification (Classification layer)
Multi-signal classification. See Section 9.

### Step 7: Explanation generation (Language layer)
Deterministic by default. LLM if available and needed. See Section 10.

---

## 5. Component Map

```
chess-inference-engine/
│
├── frontend/                     # React + Next.js
│   ├── components/
│   │   ├── ChessBoard.tsx        # Interactive board (chess.js + chessboard.js)
│   │   ├── MoveList.tsx          # Clickable move list with color badges
│   │   ├── ExplanationPanel.tsx  # Main explanation display
│   │   ├── EvalBar.tsx           # Visual evaluation bar
│   │   └── LessonCard.tsx        # Extracted chess lesson
│   └── pages/
│       ├── index.tsx             # Home: PGN upload / FEN input
│       └── analyze/[id].tsx      # Game analysis view
│
├── backend/                      # Python + FastAPI
│   ├── api/
│   │   ├── routes/
│   │   │   ├── analyze.py        # POST /analyze/move, POST /analyze/game
│   │   │   └── health.py
│   │   └── main.py
│   │
│   ├── engine/
│   │   ├── stockfish_client.py   # Stockfish subprocess wrapper
│   │   ├── position_parser.py    # PGN/FEN → position objects
│   │   └── position_delta.py     # Core facts extractor (LAYER 1)
│   │
│   ├── inference/
│   │   ├── concept_matcher.py    # Knowledge base rule evaluator (LAYER 2)
│   │   ├── classifier.py         # Move quality classifier (LAYER 3)
│   │   └── causal_chain.py       # Builds reasoning chain (future)
│   │
│   ├── explanation/
│   │   ├── template_generator.py # Deterministic templates (LAYER 4A)
│   │   ├── llm_generator.py      # Optional LLM path (LAYER 4B)
│   │   └── level_adapter.py      # Beginner / Intermediate / Advanced
│   │
│   └── knowledge/
│       ├── tactics.json
│       ├── piece_activity.json
│       ├── development.json
│       ├── king_safety.json
│       ├── pawn_structure.json
│       ├── material.json
│       ├── positional_concepts.json
│       └── templates.json
│
└── tests/
    ├── test_position_delta.py
    ├── test_concept_matcher.py
    ├── test_classifier.py
    └── positions/                # FEN test cases per concept
        ├── hanging_piece/
        ├── fork/
        ├── pin/
        └── sacrifice/
```

---

## 6. API Contract

### POST /analyze/move

**Request:**
```json
{
  "fen_before": "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
  "move": "Qh5",
  "fen_after": "rnbqkbnr/pppp1ppp/8/4p2Q/4P3/8/PPPP1PPP/RNBQKB1R b KQkq - 1 2",
  "player_level": "intermediate",
  "use_llm": false
}
```

**Response:**
```json
{
  "move": "Qh5",
  "classification": "BLUNDER",
  "eval_before": 0.8,
  "eval_after": -3.5,
  "eval_delta": -4.3,

  "what_changed": {
    "piece_movement": [{ "piece": "queen", "from": "d1", "to": "h5" }],
    "new_attacks_on_moved_piece": [{ "attacker": "black_knight", "square": "f6" }],
    "defender_count": { "before": 0, "after": 0 },
    "opened_lines": [],
    "king_safety_delta": 0,
    "material_delta": 0
  },

  "concepts_matched": [
    { "id": "hanging_piece", "confidence": "high" },
    { "id": "premature_queen_development", "confidence": "medium" }
  ],

  "best_move": "Nf3",
  "best_move_explanation": "Develops a piece, controls center, prepares castling.",
  "continuation": ["Nxh5"],

  "explanation": "Your queen moved to h5 but is immediately attacked by the knight on f6. There are no pieces defending it, so Black can simply capture it with Nxh5, winning a queen for a knight — a devastating material loss.",

  "lesson": "Before moving a piece to an aggressive square, check whether it can be captured by a lower-value piece.",

  "reasoning_chain": [
    "Queen moved to h5",
    "Knight on f6 now attacks h5",
    "Queen has zero defenders on h5",
    "Opponent can play Nxh5, winning the queen",
    "Material loss: queen (9) for knight (3) = -6 points",
    "Classification: BLUNDER"
  ]
}
```

### POST /analyze/game

**Request:**
```json
{
  "pgn": "1. e4 e5 2. Nf3 Nc6 3. Bc4 ...",
  "player_color": "white",
  "player_level": "beginner"
}
```

**Response:**
```json
{
  "game_id": "uuid",
  "moves": [ { "move_number": 3, "move": "Qh5", "analysis": { ... } } ],
  "summary": {
    "total_blunders": 1,
    "total_mistakes": 2,
    "key_moments": [...],
    "recurring_weaknesses": ["premature_queen_movement", "king_safety_neglect"]
  }
}
```

---

## 7. Position Delta — Facts Layer (Layer 1)

This is the most important component. It produces only **objective observations**.

### What is computed:

```
POSITION BEFORE + MOVE + POSITION AFTER
              ↓
         POSITION DELTA
              ↓
  All of the following facts:
```

**Piece movement**
- Which piece moved, from where, to where
- Was a capture made? Which piece was captured?
- Was it en passant? Was it a promotion? Was it a castle?

**Attack map changes**
- New squares attacked by the moved piece
- Squares no longer attacked by the moved piece
- New pieces now attacking the moved piece (piece became attacked)
- Pieces no longer attacking the moved piece

**Defender changes**
- Pieces that lost a defender after the move (removal of defender)
- Pieces that gained a defender
- Count: `defender_count_before`, `defender_count_after` for each relevant piece

**Line changes**
- Files opened (a pawn moved or was captured, file is now open)
- Files closed
- Ranks opened/closed
- Diagonals opened/closed

**Mobility changes**
- Number of legal moves before vs after for each piece
- Delta: positive = piece became more active, negative = restricted

**King safety changes**
- Pawn shelter changes near king
- Open files near king (before vs after)
- Attacker proximity change
- Numeric delta: `king_safety_delta` (positive = safer, negative = more exposed)

**Material changes**
- `material_delta`: positive = gained material, negative = lost
- Which piece was captured

**Tactical flags**
- Is any piece now pinned?
- Is any piece now forked?
- Is there a new discovered attack?
- Are there new checks available?

**Pawn structure changes**
- New isolated pawn?
- New doubled pawn?
- New passed pawn?
- Pawn chain broken?

**Meta changes**
- Castling rights changed?
- En passant square created?
- Turn: is it now in check?

### What Position Delta does NOT do:
- It does NOT decide if a fact is good or bad
- It does NOT assign move quality
- It does NOT generate explanation text
- Evaluation of facts is the Inference layer's job

---

## 8. Knowledge Base — Concept Definitions

Each knowledge item follows this schema:

```json
{
  "id": "hanging_piece",
  "category": "tactics",
  "name": "Hanging Piece",

  "conditions": {
    "required": [
      "piece_attacked == true",
      "defender_count_after == 0"
    ],
    "supporting": [
      "attacker_value < target_value",
      "no_escape_square_available"
    ],
    "disqualifiers": [
      "material_loss_leads_to_mate",
      "stockfish_eval_positive_after_capture"
    ]
  },

  "confidence_rules": {
    "high":   "all required + at least 1 supporting + no disqualifiers",
    "medium": "all required + disqualifiers absent",
    "low":    "required met but disqualifier present"
  },

  "importance": "critical",

  "templates": {
    "beginner":      "Your {piece} on {square} can be captured and has no protection.",
    "intermediate":  "Your {piece} is a hanging piece — it is attacked by {attacker} and has {defender_count} defenders.",
    "advanced":      "{piece} hangs on {square} as {attacker} delivers a tempo-gaining threat with no adequate recapture."
  },

  "lesson": "Always count attackers and defenders before leaving a piece on an aggressive square."
}
```

### Knowledge Base files and their scope:

| File | Concepts Covered |
|------|-----------------|
| `tactics.json` | Fork, Pin, Skewer, Discovery, Deflection, Decoy, Removal of defender, Overloaded piece, Hanging piece, Back-rank weakness, Zwischenzug |
| `material.json` | Material gain, Material loss, Bad trade, Exchange sacrifice, Queen sacrifice |
| `development.json` | Develops piece, Develops with tempo, Repeated piece movement, Premature queen, Failure to develop, Connecting rooks |
| `piece_activity.json` | Active piece, Passive piece, Improved mobility, Reduced mobility, Trapped piece, Outpost |
| `king_safety.json` | King exposed, Castling opportunity, Loss of pawn shelter, Open file near king, Attack against king |
| `pawn_structure.json` | Isolated pawn, Doubled pawn, Backward pawn, Passed pawn, Pawn break, Weak square creation |
| `positional_concepts.json` | Space advantage, Weak square, Control of open file, Piece coordination, Good bishop, Bad bishop |
| `templates.json` | All explanation template strings, indexed by concept ID and player level |

---

## 9. Move Classification — Layer 3

### FLAW FIXED: Classification uses multiple signals, not centipawn loss alone.

```
CLASSIFICATION INPUT:
  eval_delta          (from Stockfish)
  material_delta      (from Position Delta)
  concepts_matched    (from Inference layer)
  stockfish_confirms  (does Stockfish agree the move is bad?)
  has_compensation    (tactical/positional compensation present?)
  causes_mate         (does the move lead to mate?)

CLASSIFICATION LOGIC:
  Run all signals → score → map to label
```

### Classification table:

| Label | Primary Signal | Additional Conditions |
|-------|---------------|----------------------|
| **Brilliant** | Eval improves significantly | Involves material sacrifice; Stockfish confirms compensation; difficult to find |
| **Great** | Eval improves significantly | No sacrifice, strong concept matched (outpost, tempo, etc.) |
| **Best** | Move matches Stockfish best move | — |
| **Good** | Eval loss < 0.3 | No significant negative concepts |
| **Inaccuracy** | Eval loss 0.3 – 0.9 | Missed a better continuation |
| **Mistake** | Eval loss 0.9 – 2.0 | Negative concept matched |
| **Blunder** | Eval loss > 2.0 OR material loss uncompensated | Critical concept matched (hanging piece, missed mate, etc.) |

### CRITICAL RULE — Sacrifice Detection:

```
IF material_delta < 0:
  → Check: does Stockfish eval remain positive after sacrifice?
  → Check: is there a forcing continuation in PV?
  → Check: does it lead to mate?

  IF any of the above = true:
    → NOT a blunder. Classify as Brilliant or Great.
  ELSE:
    → Classify as Blunder.
```

**A material loss is a FACT. Whether it is a blunder is an INFERENCE.**

### Phase rollout for classification:
- **Phase 1:** Only `Blunder` and `Best` (binary: good vs bad)
- **Phase 2:** Add `Mistake`, `Inaccuracy`, `Good`
- **Phase 3:** Add `Great`, `Brilliant`, `Missed Opportunity`

---

## 10. Explanation Layer — Layer 4

### Path A: Deterministic (always available)

```
Concept ID
    ↓
Look up templates.json
    ↓
Fill template variables from Position Delta
    ↓
Select template by player_level
    ↓
Return explanation string
```

Example:
```
concept:         hanging_piece
player_level:    intermediate
template:        "Your {piece} is a hanging piece — attacked by {attacker} with {defender_count} defenders."
variables:       piece=queen, attacker=knight on f6, defender_count=0
output:          "Your queen is a hanging piece — attacked by the knight on f6 with 0 defenders."
```

### Path B: LLM-assisted (optional)

The LLM receives **structured evidence only**, never raw FEN.

```json
{
  "task": "generate_chess_explanation",
  "player_level": "intermediate",
  "move": "Qh5",
  "classification": "BLUNDER",

  "engine": {
    "eval_before": 0.8,
    "eval_after": -3.5,
    "best_move": "Nf3",
    "continuation": ["Nxh5"]
  },

  "facts": [
    "queen moved from d1 to h5",
    "knight on f6 now attacks h5",
    "queen has 0 defenders on h5",
    "material loss if Nxh5: -6 points"
  ],

  "concepts": [
    { "id": "hanging_piece", "confidence": "high" },
    { "id": "premature_queen_development", "confidence": "medium" }
  ],

  "instruction": "Write a 2-3 sentence explanation for an intermediate player. Focus on causality. End with one reusable lesson. Do not invent chess facts not listed above."
}
```

**LLM rules:**
- Never trust LLM for move validation or eval numbers
- LLM output is always flagged as `source: llm` in the response
- If LLM is unavailable, fall back to Path A silently

### Explanation levels:

| Level | Style | Example |
|-------|-------|---------|
| **Beginner** | Short, concrete, visual | "Your queen was attacked and could be captured. You lost your queen." |
| **Intermediate** | Includes concept name | "Your queen became a hanging piece — the knight attacked it and there was no protection." |
| **Advanced** | Strategic and tactical chain | "Qh5 concedes the initiative: the queen is exposed to a tempo-gaining knight attack while your undeveloped pieces cannot provide adequate compensation." |

---

## 11. Causal Reasoning Chain

Every analysis should produce a readable reasoning chain, not just a label.

```
Queen moved to h5
    ↓
Knight on f6 now attacks h5
    ↓
Queen has 0 defenders on h5
    ↓
Opponent can capture queen (Nxh5)
    ↓
Material loss: queen (9) for knight (3) = net -6
    ↓
No compensation detected (eval: -3.5)
    ↓
Classification: BLUNDER
    ↓
Lesson: Check whether your piece can be captured before placing it aggressively
```

This chain is computed by `causal_chain.py` and is exposed in the API response as `reasoning_chain[]`. It powers the explanation UI and can be collapsed/expanded.

---

## 12. Testing Strategy

Chess reasoning must be heavily tested. Every concept needs a test suite.

### Test case structure per concept:

```
concept: hanging_piece

Test 1 — True positive:
  Position: Queen is attacked, zero defenders
  Expected: hanging_piece detected, confidence=high

Test 2 — False positive prevention:
  Position: Queen is attacked, one defender present
  Expected: hanging_piece NOT detected

Test 3 — Escape square:
  Position: Queen is attacked but can safely retreat
  Expected: hanging_piece NOT detected (or confidence=low)

Test 4 — Sacrifice exception:
  Position: Queen "hangs" but Stockfish confirms compensation
  Expected: NOT classified as blunder; classified as Brilliant/Great

Test 5 — Tactical compensation:
  Position: Queen is attacked but capturing attacker wins more
  Expected: Not classified as material loss; tactical_compensation detected
```

### Concept coverage required before Phase 2 deploy:
- hanging_piece ✓
- removal_of_defender ✓
- fork ✓
- pin ✓
- material_gain ✓

---

## 13. LLM Fallback Logic

```
Move analyzed
    ↓
Facts extracted
    ↓
Concept matched?
    ├── YES (high confidence) ──→ Deterministic template
    ├── YES (low confidence)  ──→ Try LLM if available
    │                               │
    │                               └── LLM unavailable → Deterministic template
    └── NO match              ──→ Try LLM if available
                                      │
                                      └── LLM unavailable → Generic template
                                          "This move changed the position significantly.
                                           The best continuation was {best_move}."
```

**The website functions fully without an LLM. LLM is a quality upgrade, not a dependency.**

---

## 14. Frontend — UI Specification

### Home page
```
[ Upload PGN ]    [ Paste PGN ]    [ Enter FEN ]
```

### Game Analysis view

```
┌─────────────────────┬──────────────────────────────┐
│                     │  Move List                   │
│   Chess Board       │  1. e4    e5                 │
│   (interactive)     │  2. Nf3   Nc6                │
│                     │  3. Bc4   Bc5                │
│   [◄] [►]           │  4. Qh5?? ← selected         │
│                     │                              │
├─────────────────────┴──────────────────────────────┤
│  ██ BLUNDER  Qh5??          Eval: +0.8 → -3.5      │
├────────────────────────────────────────────────────┤
│  What changed?                                     │
│  Your queen moved to h5, where it is attacked      │
│  by the knight on f6 with no defenders.            │
│                                                    │
│  Why it matters?                                   │
│  Black can play Nxh5, winning your queen.          │
│                                                    │
│  Better move: Nf3                                  │
│  Develops a piece and controls the center.         │
│                                                    │
│  💡 Lesson                                         │
│  Before placing a piece aggressively, check        │
│  whether it can be captured by a lower-value piece.│
└────────────────────────────────────────────────────┘
```

**UI principles:**
- Explanation text is the hero, not the eval number
- Eval bar is present but secondary
- Move list badges: green = good/best, yellow = inaccuracy, orange = mistake, red = blunder, purple = brilliant
- Lesson card is always displayed separately from the explanation

---

## 15. Technology Stack

| Layer | Technology | Reason |
|-------|-----------|--------|
| Frontend | React + Next.js | SSR, routing, ecosystem |
| Chess UI | react-chessboard + chess.js | Battle-tested, free |
| Backend | Python + FastAPI | python-chess ecosystem |
| Chess library | python-chess | Attack maps, FEN, move generation |
| Engine | Stockfish (subprocess) | Free, strongest open-source engine |
| Knowledge Base | JSON files | Simple, editable, version-controllable |
| Database | None initially; PostgreSQL later | Keep it simple first |
| Cache | None initially; Redis later | Add when game analysis needed |
| LLM | Optional; any OpenAI-compatible API | Fallback always available |
| Deployment | Vercel (frontend) + Render (backend) | Free tier available |

---

## 16. Non-Goals

The project must NOT attempt to:
- Beat Stockfish at calculation
- Encode every opening by hand
- Use LLM as chess calculator
- Require paid APIs
- Solve strategic positions without facts basis
- Build a local LLM
- Replace human coaching

---

## 17. Guiding Principle

Every feature must answer:

> **"What changed, why does it matter, and what can the player learn from it?"**

The system should move from:
```
Engine:            "You are -2.4."
```
to:
```
Inference Engine:  "Your move allowed a tactical sequence that wins your rook."
```
to:
```
Chess Coach:       "You were trying to activate your rook — a reasonable idea.
                   But moving it removed the only defender of your knight.
                   Before moving a defender, ask: what does this piece protect?"
```

That is the Chess Inference Engine.

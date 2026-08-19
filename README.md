# ♟️ Chess Inferential Engine

> **An AI-powered, multi-layered cognitive chess coaching system that explains the *"Why"* behind every move.**

Unlike traditional chess software that only outputs raw engine evaluations (e.g. `+1.8` or `-3.5`), the **Chess Inferential Engine** models human cognitive layers to diagnose board changes, match declarative tactical concepts, build causal reasoning chains, and deliver personalized coaching explanations across all skill levels.

---

## 📑 Table of Contents

- [Architectural Overview](#-architectural-overview)
- [The 4-Layer Cognition Pipeline](#-the-4-layer-cognition-pipeline)
- [Supported Concepts & Tactical Rules](#-supported-concepts--tactical-rules)
- [Move Quality Classification Tiers](#-move-quality-classification-tiers)
- [Technology Stack](#-technology-stack)
- [Project Directory Map](#-project-directory-map)
- [Local Setup & Running the App](#-local-setup--running-the-app)
- [Running Automated Tests](#-running-automated-tests)
- [API Reference](#-api-reference)
- [Production Deployment](#-production-deployment)

---

## 🏛️ Architectural Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                             USER INTERFACE                              │
│       Next.js 16 (React, Tailwind CSS, react-chessboard, Lucide)        │
│  - Full PGN Game & Single FEN Input     - Move List with Quality Badges │
│  - Interactive Board (Move Highlights)  - Animated Evaluation Bar       │
│  - Keyboard Navigation (← / → keys)     - Explanations & Causal Chains  │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │ HTTP (JSON)
┌────────────────────────────────────▼────────────────────────────────────┐
│                             API LAYER (FastAPI)                         │
│  - POST /analyze/move: Single move analysis                             │
│  - POST /analyze/game: Full PGN game review with recurring weaknesses   │
│  - GET /health: System health and readiness check                       │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │
┌────────────────────────────────────▼────────────────────────────────────┐
│                    LAYER 1: FACTS (Position Delta)                      │
│  - Evaluates pre/post FEN positions using python-chess & Stockfish      │
│  - Extracts attacks, defenders, line changes, mobility, material deltas │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │ PositionDelta
┌────────────────────────────────────▼────────────────────────────────────┐
│                    LAYER 2: INFERENCE (Concept Matcher)                 │
│  - Declarative JSON Rules: tactics.json & development.json              │
│  - Evaluates multi-field conditions, confidence & disqualifiers         │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │ List[ConceptMatch]
┌────────────────────────────────────▼────────────────────────────────────┐
│                  LAYER 3: CLASSIFICATION & CAUSAL CHAIN                 │
│  - classifier.py: BRILLIANT, GREAT, BEST, GOOD, INACCURACY, MISTAKE...  │
│  - causal_chain.py: Step-by-step plain English logical deduction        │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │ Classification + Reasoning Chain
┌────────────────────────────────────▼────────────────────────────────────┐
│                   LAYER 4: EXPLANATION & COACHING                       │
│  - template_generator.py: Deterministic multi-level template filling    │
│  - level_adapter.py: Elo rating mapping & jargon simplification         │
│  - llm_generator.py: Optional Claude AI coach with silent fallback      │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🧠 The 4-Layer Cognition Pipeline

### Layer 1: Facts Layer (`backend/engine/position_delta.py`)
Observes the concrete board state before and after a move to produce an immutable `PositionDelta`:
- **Piece Movement & Captures**: Start/end squares, piece types, captured piece value, castling, en passant, promotions.
- **Attack Map Changes**: Direct attackers on the moved piece, new pieces threatened by the move, removed threats.
- **Defender Tracking**: Pieces gaining/losing protectors and defender count on the target square.
- **Lines & King Safety**: Open/closed files and diagonals, king shield pawn pushes, open file exposure to the enemy king.
- **Tactical Primitives**: Direct calculation of absolute/relative pins, multi-target forks, discovered attacks, and check delivery.

### Layer 2: Inference Layer (`backend/inference/concept_matcher.py`)
Applies declarative chess heuristics defined in JSON knowledge bases (`backend/knowledge/`):
- **Declarative Rule Engine**: No hardcoded Python rules; conditions (`"moved_piece_attacked == true"`, `"defender_count_after == 0"`) are dynamically evaluated against `PositionDelta`.
- **Dual Sorting**: Matched patterns are ranked by importance (`critical` > `high` > `medium`) and confidence (`high` > `medium` > `low`).
- **Disqualifiers & Sacrifices**: Automatically demotes hanging piece alerts when engine evaluations confirm a sound tactical sacrifice.

### Layer 3: Classification & Causal Reasoning
- **Authoritative Move Classifier (`backend/inference/classifier.py`)**: Uses multi-metric heuristics (Stockfish evaluation delta, material balance, forced mate sequences, tactical patterns) to assign move quality.
- **Causal Chain Builder (`backend/inference/causal_chain.py`)**: Assembles up to 10 natural, sequential deduction steps explaining the cause-and-effect relationship of the move without centipawn jargon.

### Layer 4: Explanation Layer
- **Template Generator (`backend/explanation/template_generator.py`)**: Fills pre-authored JSON templates with safe `defaultdict` variable resolution (`piece`, `square`, `attacker`, `defender_count`, `eval_delta`, `best_move`).
- **Skill Level Adapter (`backend/explanation/level_adapter.py`)**: Adapts coaching text for **Beginner** (jargon-free), **Intermediate** (concept definitions), and **Advanced** (standard chess terminology).
- **Optional LLM Coach (`backend/explanation/llm_generator.py`)**: Sends structured factual prompts to Claude Haiku with zero-crash silent fallback to deterministic templates.

---

## 📚 Supported Concepts & Tactical Rules

| Concept ID | Name | Category | Description |
| :--- | :--- | :--- | :--- |
| `hanging_piece` | Hanging Piece | Tactics | A piece moved to an attacked square with zero defenders. |
| `removal_of_defender` | Removal of Defender | Tactics | Moving a piece leaves another friendly piece unprotected. |
| `fork` | Fork / Double Attack | Tactics | A piece simultaneously attacks two or more valuable enemy pieces. |
| `pin` | Pin | Tactics | Restricts an enemy piece whose movement would expose a more valuable piece. |
| `discovered_attack` | Discovered Attack | Tactics | Moving a piece reveals an attack from a friendly back-rank piece. |
| `material_gain` | Material Gain | Tactics | Safely capturing enemy material with net positive balance. |
| `develops_piece` | Develops Piece | Development | Mobilizing minor pieces (knights/bishops) toward active squares. |
| `develops_with_tempo` | Develops with Tempo | Development | Developing a piece while creating an immediate threat against an enemy piece. |
| `premature_queen_movement` | Premature Queen Move | Development | Early queen moves that expose the piece to tempo attacks by enemy pieces. |
| `repeated_piece_movement` | Repeated Piece Move | Development | Moving the same piece multiple times in the opening, delaying overall development. |
| `failure_to_develop` | Loss of Castling Rights | Development | Premature king moves that forfeit castling rights and delay back-rank coordination. |
| `connecting_rooks` | Connecting Rooks | Development | Castling to ensure king safety and harmonize heavy pieces. |

---

## 🏷️ Move Quality Classification Tiers

| Classification | Badge Color | Definition & Criteria |
| :--- | :--- | :--- |
| **`BRILLIANT`** | 🟣 Purple (`#7c3aed`) | Sound piece sacrifice (`material_delta <= -100`) yielding decisive evaluation advantage or forced mate. |
| **`GREAT`** | 🟢 Teal (`#0d9488`) | High positional or tactical gain ($\Delta \ge +0.5$) without simple material captures, executing key motifs (fork, pin, tempo). |
| **`BEST`** | 🟢 Green (`#16a34a`) | Matches the engine's highest-ranked move or delivers forced checkmate. |
| **`GOOD`** | 🟢 Light Green (`#4ade80`) | Solid move maintaining the evaluation ($\Delta > -0.3$). |
| **`INACCURACY`** | 🟡 Yellow (`#ca8a04`) | Slight positional concession or sub-optimal move ($-0.3 \ge \Delta > -0.9$). |
| **`MISTAKE`** | 🟠 Orange (`#ea580c`) | Noticeable error giving away positional or material edge ($-0.9 \ge \Delta > -2.0$). |
| **`BLUNDER`** | 🔴 Red (`#dc2626`) | Severe error ($\Delta \le -2.0$) resulting in significant loss of material or checkmate exposure. |

---

## 🛠️ Technology Stack

- **Backend**: Python 3.13 / FastAPI, Uvicorn, Pydantic v2, python-chess.
- **Engine**: Stockfish Chess Engine via UCI protocol (`SimpleEngine.popen_uci`).
- **Frontend**: Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS, `react-chessboard`, `chess.js`.
- **Testing**: Pytest & Python `unittest` (62 automated unit/integration tests).
- **Deployment**: Render (`render.yaml`, `Procfile`) & Vercel (`vercel.json`).

---

## 📁 Project Directory Map

```
chess-inferential-engine/
├── backend/
│   ├── api/
│   │   ├── routes/
│   │   │   ├── analyze.py       # POST /analyze/move & POST /analyze/game
│   │   │   └── health.py        # GET /health
│   │   └── main.py              # FastAPI application setup & CORS
│   ├── engine/
│   │   ├── position_delta.py    # LAYER 1: 27-field factual delta extractor
│   │   ├── position_parser.py   # FEN & PGN parsing & legal move application
│   │   └── stockfish_client.py  # Stockfish engine UCI wrapper
│   ├── explanation/
│   │   ├── level_adapter.py     # Elo-based player tier & jargon adaptation
│   │   ├── llm_generator.py     # LAYER 4B: Claude Haiku structured LLM generator
│   │   └── template_generator.py# LAYER 4A: Deterministic multi-level template generator
│   ├── inference/
│   │   ├── causal_chain.py      # LAYER 3B: Step-by-step causal logic builder
│   │   ├── classifier.py        # LAYER 3A: 7-tier move quality classifier
│   │   └── concept_matcher.py   # LAYER 2: Declarative JSON rule matcher
│   ├── knowledge/
│   │   ├── development.json     # Opening & development concept definitions
│   │   ├── tactics.json         # Tactical rules, conditions, and lessons
│   │   └── templates.json       # Coaching templates across player levels
│   ├── config.py                # Global thresholds, engine paths, and settings
│   └── models.py                # Dataclasses and Pydantic validation schemas
├── frontend/
│   ├── app/
│   │   ├── analyze/[id]/page.tsx# Interactive game review inspector
│   │   ├── page.tsx             # Home landing page with PGN upload & presets
│   │   └── layout.tsx           # Root layout & Tailwind fonts
│   ├── components/
│   │   ├── ChessBoard.tsx       # react-chessboard with square highlights
│   │   ├── EvalBar.tsx          # Animated vertical evaluation bar with blunder flash
│   │   ├── ExplanationPanel.tsx # 5-section coaching & reasoning UI
│   │   ├── LessonCard.tsx       # Actionable lesson highlight card
│   │   └── MoveList.tsx         # Score sheet with quality badges & active sync
│   ├── lib/
│   │   └── api.ts               # Typed TypeScript API client
│   └── vercel.json              # Vercel deployment configuration
├── tests/                       # Complete Pytest test suite (62 tests)
├── Procfile                     # Render process file
├── render.yaml                  # Render infrastructure specification
├── requirements.txt             # Python backend dependencies
└── README.md                    # Project documentation
```

---

## 🚀 Local Setup & Running the App

### Prerequisites
1. **Python 3.11+** installed.
2. **Node.js 18+** & `npm` installed.
3. **Stockfish Engine** downloaded on your system.

---

### Step 1: Start the Backend (Terminal 1)

1. Open PowerShell / Bash in the project root:
   ```bash
   # Install dependencies
   pip install -r requirements.txt
   ```
2. (Optional) If Stockfish is at a custom path, configure the environment variable:
   ```powershell
   # Windows PowerShell:
   $env:STOCKFISH_PATH = "C:\path\to\stockfish.exe"

   # Linux / macOS:
   export STOCKFISH_PATH="/usr/games/stockfish"
   ```
3. Start the FastAPI development server:
   ```bash
   uvicorn backend.api.main:app --reload --port 8000
   ```
4. Verify backend health:
   - Health endpoint: [http://localhost:8000/health](http://localhost:8000/health) $\rightarrow$ `{"status":"ok"}`
   - Interactive Swagger Docs: [http://localhost:8000/docs](http://localhost:8000/docs)

---

### Step 2: Start the Frontend (Terminal 2)

1. Open a new terminal window in `frontend/`:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
2. Open your browser and navigate to: **[http://localhost:3000](http://localhost:3000)**

---

### Step 3: Interactive Features to Try
1. **Quick Presets**: On the homepage, click **"Qh5 Blunder"** or **"Italian Game"** to test immediately.
2. **Board Synchronization**: Click on any move or press **$\leftarrow$ (Left Arrow)** and **$\rightarrow$ (Right Arrow)** to step through the position.
3. **Move Quality Badges**: See instant tags (`BLUNDER`, `BEST`, `GREAT`, `GOOD`, etc.).
4. **Coaching Explanations**: Inspect the *"What Changed?"*, *"Why It Matters"*, *"Recommended Alternative"*, *"Chess Lesson"*, and expand the *"Causal Reasoning Chain"*.
5. **Skill Level Toggle**: Switch between **Beginner**, **Intermediate**, and **Advanced** in real time.

---

## 🧪 Running Automated Tests

### Backend Test Suite
Run all 62 unit and integration tests covering all layers:
```bash
python -m pytest tests/ -v
```

### Frontend Production Build Test
Verify TypeScript compilation and Next.js static page generation:
```bash
cd frontend
npm run build
```

---

## 📡 API Reference

### 1. `POST /analyze/move`
Analyzes a single chess move and returns a detailed `MoveAnalysis`.

**Request Body:**
```json
{
  "fen_before": "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3",
  "move": "Qh5",
  "player_level": "intermediate",
  "use_llm": false
}
```

**Response Body:**
```json
{
  "move_san": "Qh5",
  "move_uci": "d1h5",
  "classification": "BLUNDER",
  "eval_before": 0.8,
  "eval_after": -3.5,
  "eval_delta": -4.3,
  "best_move": "Nf3",
  "best_move_explanation": "It develops with tempo against an exposed enemy piece.",
  "continuation": ["f6h5", "d2d4"],
  "position_delta": { ... },
  "concepts_matched": [
    {
      "concept_id": "hanging_piece",
      "confidence": "high",
      "evidence": ["moved_piece_attacked == true", "moved_piece_defender_count_after == 0"]
    }
  ],
  "reasoning_chain": [
    "Queen moved from d1 to h5",
    "Knight on f6 now attacks the queen on h5",
    "The queen has no defenders on h5",
    "Evaluation: +0.8 → -3.5 (-4.3 pawns)",
    "Classification: BLUNDER"
  ],
  "explanation": "Your queen is a hanging piece — it is attacked by black knight f6 with 0 defenders.",
  "lesson": "Always count attackers and defenders before leaving a piece on an aggressive square.",
  "explanation_source": "template",
  "player_level": "intermediate"
}
```

---

### 2. `POST /analyze/game`
Analyzes an entire chess game from PGN notation, calculates game-level aggregates, key moments, and recurring weaknesses.

**Request Body:**
```json
{
  "pgn": "1. e4 e5 2. Qh5 Nf6 3. Qxe5+ Be7 *",
  "player_level": "intermediate"
}
```

---

## 🌐 Production Deployment

- **Backend (Render)**: Pre-configured via `Procfile` and `render.yaml` (installs Stockfish binary via `apt-get` on build).
- **Frontend (Vercel)**: Pre-configured via `frontend/vercel.json` and supports `NEXT_PUBLIC_API_URL`.

---

## 📄 License
MIT License. Built for chess enthusiasts and learners.

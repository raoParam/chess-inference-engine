# ♟️ Chesslysis — Chess Inferential Engine

> **An AI-powered, multi-layered cognitive chess analysis, bot arena, and coaching platform that explains the *"Why"* behind every move.**

Unlike traditional chess software that only outputs raw engine numbers (e.g. `+1.8` or `-3.5`), **Chesslysis** runs Stockfish 19 directly in the browser via WebAssembly and pairs engine evaluations with a 4-layer Python inferential backend to diagnose board changes, match tactical and positional concepts, build causal reasoning chains, and deliver on-demand AI coaching.

---

## ✨ Key Features

- **Client-Side Stockfish 19 WASM Engine**: Zero-server-cost engine computation running in browser Web Workers (`StockfishEngine`), powering 2-pass full-game scanning, live multi-PV exploration lines, and best-move arrows.
- **Play vs Bots (`/play`)**: Challenge 4 custom bot personalities powered by configurable Stockfish strength profiles:
  - **Pippin (400 · Beginner)**, **Rooki (1000 · Intermediate)**, **Veyra (1600 · Early-Advanced)**, **Zerith (2400 · Advanced)**.
  - Supports **Untimed**, **Bullet** (`1+0`), **Blitz** (`3+0`, `3|2`, `5+0`), and **Rapid** (`10+0`, `15|10`) time controls with live clocks, no live engine hints during play, and 1-click **Analyze Game** post-match review.
- **Chess.com Integration & Game Library (`/`, `/profile`)**:
  - Connect any public Chess.com username (no password required) to browse monthly archives, filter by result/format/opponent, and switch between **Chess.com Games** and local **Bot Games** history.
  - View **Monthly & Yearly** rating history charts, lifetime & period win-rate breakdowns, white/black win rates, and average opponent ratings.
- **2-Pass Game Review & Report Card (`/analyse/[id]`)**:
  - Generates accuracy percentages, phase-by-phase evaluation graphs, move quality counts, opening detection, variation move trees, and interactive board exploration.
- **On-Demand AI Coaching (`Explain`)**:
  - Moves display `{move} is {classification}` by default; clicking **Explain** calls the backend LLM coach (Gemini / Groq) grounded on `PositionDelta` facts, with silent fallback to deterministic multi-level templates.
- **Customization & PWA / Android TWA**:
  - **8 Piece Sets** (`Maestro`, `Wood`, `Glass`, `Merida`, `Staunty`, `Sahne`, `Chessnut`, `Minimal`) and **4 Board Themes** (`Forest`, `Walnut`, `Slate`, `Graphite`).
  - Selectable move-classification loader animation (`Flipping move classes` or `Simple loader`) with an expanding outlight ring when classified.
  - **Full-Screen Focus Mode** on desktop and mobile, plus PWA manifest, Service Worker asset caching (`sw.js`), and Android TWA Digital Asset Links (`.well-known/assetlinks.json`).

---

## 🏛️ Architectural Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        FRONTEND (Next.js 16 + React)                    │
│  - Stockfish 19 WASM (Web Worker): 2-pass scans, live PV lines, bots    │
│  - Interactive Chessboard, EvalBar, MoveTree, GameReviewCard            │
│  - Chess.com Library, Monthly/Yearly Rating Charts, Play vs Bots        │
│  - IndexedDB analysis cache + Service Worker (piece & avatar caching)   │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │ HTTPS / JSON
┌────────────────────────────────────▼────────────────────────────────────┐
│                    BACKEND (FastAPI — Pure Inferential)                 │
│  - Evidence & Analysis API: /analyze/evidence/game, /move, /explain     │
│  - Chess.com Proxy & Cache: /chesscom/profile, /stats, /sync, /year     │
├─────────────────────────────────────────────────────────────────────────┤
│  Layer 1 — Facts (position_delta.py)                                    │
│    Attacks, defenders, pins, forks, skewers, king safety, pawn structure│
│  Layer 2 — Inference (concept_matcher.py)                               │
│    Declarative JSON rule matching (tactics.json & development.json)     │
│  Layer 3 — Classification & Causal Chain (classifier.py, causal_chain)  │
│    10-tier move quality labels + step-by-step plain-English deduction   │
│  Layer 4 — Explanation (llm_generator.py & template_generator.py)       │
│    On-demand Gemini / Groq coaching with deterministic template fallback│
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🏷️ Move Quality Classification Tiers

| Classification | Description |
| :--- | :--- |
| **`BRILLIANT`** | Sound minor/major piece sacrifice (`≥ 2` pawns net offered) maintaining a strong position (`ep_after ≥ 0.45`). |
| **`GREAT`** | True only-move maintaining balance where alternative engine lines drop significantly. |
| **`BEST`** | Matches the engine's top-ranked candidate move or delivers forced checkmate. |
| **`EXCELLENT`** | Near-optimal move with minimal expected-points loss. |
| **`GOOD`** | Solid move that keeps the position playable. |
| **`BOOK`** | Recognized opening-book theory move (`opening_book.py`). |
| **`INACCURACY`** | Slight positional or tactical concession. |
| **`MISTAKE`** | Noticeable error giving away material or positional advantage. |
| **`MISS`** | Missed winning tactical or positional opportunity. |
| **`BLUNDER`** | Severe error resulting in major material loss or decisive disadvantage. |

---

## 🛠️ Technology Stack

- **Frontend**: Next.js 16 (App Router, Turbopack), React 19, TypeScript, Tailwind CSS v4, `react-chessboard`, `chess.js`, Stockfish 19 WASM.
- **Backend**: Python 3.11+ / FastAPI, Uvicorn, Pydantic v2, `python-chess` (zero server-side chess engine binaries required).
- **LLM Coaching**: Gemini & Groq APIs (`backend/explanation/llm_generator.py`) with rate-limiting and deterministic template fallback.
- **Testing**: Pytest (`tests/`) & TypeScript (`tsc --noEmit` / `next build`).
- **Deployment**: Render (backend) & Vercel (frontend) + PWABuilder / Android TWA.

---

## 📁 Project Directory Map

```
chess-inferential-engine/
├── backend/
│   ├── api/
│   │   ├── routes/
│   │   │   ├── analyze.py        # /analyze/evidence/*, /analyze/game/evals, /analyze/move, /explain
│   │   │   ├── chesscom.py       # /chesscom/profile, /stats, /sync, /games/{user}/year/{year}
│   │   │   └── health.py         # GET /health
│   │   └── main.py               # FastAPI app & CORS
│   ├── engine/
│   │   ├── opening_book.py       # Opening recognition & ECO lookup
│   │   ├── position_delta.py     # Layer 1: objective board delta & motif extractor
│   │   └── position_parser.py    # FEN/PGN parsing & SAN/PV conversion
│   ├── explanation/
│   │   ├── level_adapter.py      # Elo-based skill tier adaptation
│   │   ├── llm_generator.py      # Layer 4B: Gemini / Groq coaching generator
│   │   ├── refutation.py         # Engine-verified refutation & continuation facts
│   │   └── template_generator.py # Layer 4A: Deterministic template coaching
│   ├── inference/
│   │   ├── causal_chain.py       # Layer 3B: Causal reasoning chain builder
│   │   ├── classifier.py         # Layer 3A: Move quality classifier
│   │   └── concept_matcher.py    # Layer 2: Declarative JSON rule matcher
│   ├── integrations/
│   │   └── chesscom.py           # Chess.com public API client & archive caching
│   ├── knowledge/                # tactics.json, development.json, templates.json
│   ├── config.py                 # Thresholds, API keys, rate-limit settings
│   └── models.py                 # Pydantic schemas & PositionDelta dataclass
├── frontend/
│   ├── app/
│   │   ├── page.tsx              # Home: Chess.com & Bot Game Library
│   │   ├── play/page.tsx         # Play vs Bots arena (Pippin, Rooki, Veyra, Zerith)
│   │   ├── analyse/page.tsx      # Free board analysis
│   │   ├── analyse/[id]/page.tsx # 2-pass Game Review & AI coaching inspector
│   │   ├── profile/page.tsx      # Chess.com profile, Monthly/Yearly charts & Appearance
│   │   ├── manifest.ts           # PWA Web App Manifest
│   │   └── globals.css           # Workspace, responsive, and badge animation styles
│   ├── components/               # ChessBoard, EvalBar, ExplanationPanel, GameReviewCard, NavigationShell, etc.
│   ├── lib/
│   │   ├── bots/                 # botConfig.ts & botStorage.ts
│   │   ├── engine/               # stockfishEngine.ts, gameAnalysis.ts, format.ts
│   │   ├── hooks/                # useEngineSettings, useReviewNavigation, useExploreMode, etc.
│   │   ├── api.ts                # Typed backend & Chess.com API client
│   │   └── ChessThemeContext.tsx # Board & 8 piece theme provider + preloader
│   └── public/
│       ├── bots/                 # Pippin.png, Rooki.png, Veyra.png, Zerith.png
│       ├── engines/              # Stockfish 19 WASM files
│       ├── pieces/               # 8 SVG piece sets
│       ├── .well-known/          # assetlinks.json for Android TWA
│       └── sw.js                 # Service Worker asset cache
├── tests/                        # Pytest backend & benchmark test suite
├── Procfile                      # Render process file
├── render.yaml                   # Render deployment spec
└── README.md                     # Project documentation
```

---

## 🚀 Local Setup & Running the App

### Prerequisites
1. **Python 3.11+**
2. **Node.js 18+** & `npm`

### Step 1: Start the Backend (Terminal 1)
```bash
pip install -r backend/requirements.txt
uvicorn backend.api.main:app --reload --port 8000
```
- Health check: [http://localhost:8000/health](http://localhost:8000/health)
- Swagger Docs: [http://localhost:8000/docs](http://localhost:8000/docs)

### Step 2: Start the Frontend (Terminal 2)
```bash
cd frontend
npm install
npm run dev
```
- Open **[http://localhost:3000](http://localhost:3000)**

---

## 🧪 Running Automated Tests

### Backend Test Suite
```bash
python -m pytest tests/ -v
```

### Frontend Typecheck & Production Build
```bash
cd frontend
npx tsc --noEmit
npm run build
```

---

## 🌐 Production Deployment

- **Backend (Render)**: Pure Python FastAPI service configured via `Procfile` and `render.yaml` (no Stockfish binary installation required).
- **Frontend (Vercel)**: Configured via `frontend/vercel.json`; defaults to `https://chess-inference-engine-1.onrender.com` in production or `NEXT_PUBLIC_API_URL` if provided.
- **Android APK (TWA / PWABuilder)**: Ready via `frontend/app/manifest.ts`, `frontend/public/sw.js`, `frontend/public/icon-maskable.png`, and `frontend/public/.well-known/assetlinks.json`.

---

## 📄 License
MIT License. Built for chess enthusiasts and learners.

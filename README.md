# ♟️ Chesslysis — Chess Inferential Engine

> **An AI-powered, multi-layered cognitive chess analysis, bot arena, and coaching platform that explains the *"Why"* behind every move.**

[![Live Website](https://img.shields.io/badge/Live-chesslysis.vercel.app-81b64c?style=for-the-badge)](https://chesslysis.vercel.app)
[![Download APK](https://img.shields.io/badge/Download-Android%20APK-0f3310?style=for-the-badge&logo=android&logoColor=white)](https://github.com/raoParam/chess-inference-engine/releases/latest/download/chesslysis.apk)

Unlike traditional chess software that only outputs raw engine numbers (e.g. `+1.8` or `-3.5`), **Chesslysis** runs Stockfish 19 directly in the browser via WebAssembly and pairs engine evaluations with a verified Python evidence pipeline that classifies moves and delivers on-demand coaching from legal continuations and board facts.

---

## 📸 Preview

| Game Review (`9. Qd8+!!`) | Generated Share Card |
| :---: | :---: |
| ![Chesslysis Game Review](frontend/public/guide/review-brilliant.png) | ![Chesslysis Share Card](frontend/public/guide/share-card.png) |

| Free Board Analysis | Play vs Bots |
| :---: | :---: |
| ![Chesslysis Free Board Analysis](frontend/public/guide/analyse.png) | ![Chesslysis Play vs Bots](frontend/public/guide/bots.png) |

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
  - Moves display their classification and evaluation by default. **Explain** builds a verified deterministic coaching draft, optionally improves its wording with a provider, and checks the result before display.
- **Shareable Game Reviews & PGN Export (`/share/[id]`, `/api/og/game`)**:
  - Short share links backed by **MongoDB Atlas** with a native **3-day TTL auto-expiry** (zero cron jobs required).
  - Server-rendered **Open Graph preview cards** (`next/og` + Inter font) matching the user's **local board theme, piece set, and avatar**, featuring the game's **brilliant move** (or final move), eval graph dots, accuracy, game rating, and exact SVG classification icons.
  - Native **Android share sheet** (`@capacitor/share` + `@capacitor/filesystem`) inside the APK sharing both the preview image and promotional link, plus clean **Copy / Export `.pgn`**.
- **Customization, Quick Guide & Native Android APK**:
  - **8 Piece Sets** (`Maestro`, `Wood`, `Glass`, `Merida`, `Staunty`, `Sahne`, `Chessnut`, `Minimal`) and **4 Board Themes** (`Forest`, `Walnut`, `Slate`, `Graphite`).
  - Once-only onboarding **Quick Guide** (reopenable via the homepage `?` icon or **Profile → Settings**) with a complete **Move Badge Legend** and full-screen zoomable preview images.
  - Selectable move-classification loader animation (`Flipping move classes` or `Simple loader`) with an expanding outlight ring when classified.
  - **Native Capacitor Android APK** built automatically via **GitHub Actions** and published to **GitHub Releases**, with Android App Links opening `/share/*` links directly inside the app. Website updates deploy live inside the APK automatically.

---

## 🏛️ Architectural Overview

Stockfish 19 runs in browser Web Workers. The FastAPI backend receives client evaluations and verifies submitted chess evidence without running its own search.

```text
Browser: Stockfish WASM → client evaluations and UCI continuations
   │
   ├─ POST /analyze/evidence/game or /analyze/evidence/move
   │    → opening book + move identity → classifier → grades and report
   │
   └─ Explain click → optional opponent-to-move threat probe
        → POST /analyze/evidence/explain
        → EvidencePack → verify → timeline + ledger
        → tactical motifs + static principles/effects → judge (Story)
        → deterministic coaching draft → optional provider wording → guard
        → headline, explanation, SAN continuation, lesson, confidence
```

Classification responses contain empty coaching fields. Only Explain generates the verified story. The legacy `/analyze/explain` endpoint adapts its request to the same pipeline. Unexplained positions use the deterministic draft directly.

### Evidence pack contract

The public `MoveEvidenceSchema` contains the played SAN/UCI, before/after FEN, player rating/history, client evaluations, depth, alternative root lines and played continuation. An optional opponent-to-move threat contains a FEN and one line. A line is `{cp, mate, depth, pv}`, with White-relative centipawn or signed mate scores and UCI moves. The adapter retains at most three before lines, two after lines and twelve plies per line. The verifier replays legal moves, drops invalid claims and records warnings and confidence.

See [docs/EVIDENCE_PACK.md](docs/EVIDENCE_PACK.md) for both request formats and [docs/ENGINE_MAP.md](docs/ENGINE_MAP.md) for endpoint contracts and the module map.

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
| **`FORCED`** | The only legal move available in the position (excluded from accuracy loss). |
| **`INACCURACY`** | Slight positional or tactical concession. |
| **`MISTAKE`** | Noticeable error giving away material or positional advantage. |
| **`MISS`** | Missed winning tactical or positional opportunity. |
| **`BLUNDER`** | Severe error resulting in major material loss or decisive disadvantage. |

---

## 🛠️ Technology Stack

- **Frontend**: Next.js 16 (App Router, Turbopack), React 19, TypeScript, Tailwind CSS v4, `react-chessboard`, `chess.js`, Stockfish 19 WASM, `next/og`.
- **Backend**: Python 3.11+ / FastAPI, Uvicorn, Pydantic v2, `python-chess` (zero server-side chess engine binaries required).
- **Ephemeral Share Storage**: MongoDB Atlas (`shared_games` collection with native 3-day TTL index on `expiresAt`, accessed exclusively via Next.js server routes).
- **Mobile**: Capacitor Android (`@capacitor/core`, `@capacitor/android`, `@capacitor/share`, `@capacitor/filesystem`) built on GitHub Actions CI.
- **LLM Coaching**: Gemini & Groq APIs (`backend/explanation/llm_generator.py`) with rate-limiting and deterministic template fallback.
- **Testing**: Pytest (`tests/`), TypeScript (`tsc --noEmit` / `next build`), and Playwright visual verification.
- **Deployment**: Render (backend), Vercel (frontend), and GitHub Releases (latest Android APK).

---

## 📁 Project Directory Map

```
chess-inferential-engine/
├── backend/
│   ├── api/
│   │   ├── routes/
│   │   │   ├── analyze.py        # /analyze/evidence/*, /analyze/game/evals, /analyze/explain
│   │   │   ├── chesscom.py       # /chesscom/profile, /stats, /sync, /games/{user}/year/{year}
│   │   │   └── health.py         # GET /health
│   │   └── main.py               # FastAPI app & CORS
│   ├── engine/
│   │   ├── opening_book.py       # Opening recognition & ECO lookup
│   │   ├── position_delta.py     # Movement identity and board geometry helpers
│   │   └── position_parser.py    # FEN/PGN parsing & SAN/PV conversion
│   ├── evidence/               # Verification, timeline, ledger, motifs, static effects, judge
│   ├── explanation/
│   │   ├── level_adapter.py      # Elo-based level
│   │   ├── compose.py            # Deterministic coaching draft
│   │   ├── story_prompt.py       # Draft-based provider prompt
│   │   ├── guard.py              # Verified output checks
│   │   └── llm_generator.py      # Provider transport and fallback
│   ├── inference/
│   │   └── classifier.py        # Move quality classifier
│   ├── integrations/
│   │   └── chesscom.py           # Chess.com public API client & archive caching
│   ├── knowledge/                # chess_terms.json, style_examples.json, style_guide.md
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
pip install -r requirements.txt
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
python -m pytest tests -q
```

### Golden quality report and offline benchmark

```bash
python scripts/golden_report.py
python scripts/golden_report.py --motifs
python scripts/benchmark_evidence.py --count 100
python scripts/demo_explain.py
```

The benchmark repeats the 16 golden positions to produce 100 packs and measures end-to-end latency and peak resident memory without an LLM. Puzzle dataset validation is optional and requires a separate local dataset.

### Frontend Typecheck & Production Build
```bash
cd frontend
npx tsc --noEmit
npm run build
```

---

## 🌐 Production Deployment

- **Backend (Render)**: Pure Python FastAPI service configured via `Procfile` and `render.yaml` (no Stockfish binary installation required).
- **Frontend (Vercel)**: Deployed at **[chesslysis.vercel.app](https://chesslysis.vercel.app)** with `frontend/vercel.json`.
  - Required server env var: `MONGODB_URI` (MongoDB Atlas connection string for 3-day share links).
  - Optional env vars: `MONGODB_DB` (defaults to `chesslysis`), `NEXT_PUBLIC_API_URL` (FastAPI backend URL).
- **Android APK (Capacitor + GitHub Actions)**: Built on `ubuntu-latest` via `.github/workflows/build-apk.yml` (Node 24, Java 21, auto-detected API 37 SDK) and published automatically to the **`latest` GitHub Release** as `chesslysis.apk`. Normal web updates appear live inside the APK without reinstalling.

---

## 📄 License
Repository code is MIT-licensed. The python-chess and Stockfish dependencies are GPLv3-licensed (or later); their respective license terms apply. The tactical detectors are original implementations and use no lichess-puzzler code. Local Lichess opening data is documented in `backend/data/LICENSE-LICHESS-OPENINGS.txt`.

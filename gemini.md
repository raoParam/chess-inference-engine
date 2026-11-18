# Chess Inference Engine — Project Progress & Work Log

This document tracks the tasks completed, current architectural state, and decisions made across development sessions.

---

## Completed Tasks

### Phase 0: Project Skeleton (Complete)

- [x] **TASK-001 — Initialize backend project**
  - Separated API, engine, inference, explanation, and knowledge layers.
  - Implemented `backend/config.py` with Stockfish settings and thresholds.
  - Implemented initial typed models in `backend/models.py`.
  - Implemented FastAPI app in `backend/api/main.py` with `GET /health` and `POST /analyze` stubs.
  - Created initial stubs for all 4 architecture layers.
- [x] **TASK-002 — Initialize frontend project**
  - Initialized Next.js 16 + TypeScript + Tailwind CSS application in `frontend/`.
  - Installed `react-chessboard` and `chess.js`.
  - Implemented placeholder components (`ChessBoard`, `MoveList`, `ExplanationPanel`, `EvalBar`, `LessonCard`).
  - Implemented routes (`/` home page and `/analyze/[id]` review page).
  - Verified clean compilation with `npm run build` and zero TypeScript errors (`tsc --noEmit`).
- [x] **TASK-003 — Data models & verification**
  - Defined all shared data structures (`PositionDelta`, `StockfishResult`, `ConceptMatch`, `MoveAnalysis`, `GameAnalysisSummary`) in `backend/models.py`.
  - Created `tests/test_models.py` verifying full instantiation, field validation, and JSON serialization.

---

### Phase 1: Facts Layer (Complete)

- [x] **TASK-004 — Stockfish client wrapper (`backend/engine/stockfish_client.py`)**
  - Implemented Stockfish communication using `chess.engine.SimpleEngine.popen_uci` per architecture rules.
  - Handled missing binaries gracefully via `FileNotFoundError` and custom `STOCKFISH_PATH` lookup.
  - Implemented `analyze()` with SAN formatting, PV move list, and mate-in-N detection (+-999).
  - Implemented `compare()` computing evaluation delta between before and after positions.
  - Created unit tests in `tests/test_stockfish_client.py` covering game-over states, invalid FENs, and mock engine analysis.
- [x] **TASK-005 — Position parser (`backend/engine/position_parser.py`)**
  - Implemented `parse_fen()` with python-chess board validation.
  - Implemented `apply_move()` supporting both UCI and SAN notation.
  - Implemented `parse_pgn()` with sequential move extraction and FEN continuity verification.
  - Created unit tests in `tests/test_position_parser.py`.
- [x] **TASK-006 — Position Delta: piece movement and captures (`backend/engine/position_delta.py`)**
  - Implemented `extract_piece_movement()` covering piece names, squares, captures, castling, en passant, and promotions.
- [x] **TASK-007 — Position Delta: attack map changes (`backend/engine/position_delta.py`)**
  - Implemented `extract_attack_changes()` tracking new/removed attackers on the moved piece, new/removed pieces attacked by the move, attacker minimum value, and threat presence.
- [x] **TASK-008 — Position Delta: defender changes (`backend/engine/position_delta.py`)**
  - Implemented `extract_defender_changes()` calculating defender count of moved piece before/after and tracking all friendly pieces that lost or gained defenders across the board.
- [x] **TASK-009 — Position Delta: line changes and king safety (`backend/engine/position_delta.py`)**
  - Implemented `extract_line_changes()` for opened, closed, and semi-opened files and diagonals.
  - Implemented `extract_king_safety()` calculating pawn shelter, open files near king, enemy attacker density in king zone, and composite `king_safety_delta`.
- [x] **TASK-010 — Position Delta: material, mobility, tactical flags, compute_position_delta (`backend/engine/position_delta.py`)**
  - Implemented `extract_material()` (material delta and captured piece value in centipawns).
  - Implemented `extract_mobility()` (legal moves before and after for the moving side).
  - Implemented `extract_tactical_flags()` (pin detection, fork detection, check, double check, discovered attacks).
  - Implemented `extract_pawn_structure()` (isolated pawns, doubled pawns, passed pawns).
  - Stored direct tactical fields on `PositionDelta` and `PositionDeltaSchema`: `moved_piece_attacked`, `moved_piece_attacker_value`, `moved_piece_defender_count_after`, `piece_moved_value`.
  - Implemented single public entrypoint `compute_position_delta(fen_before, move_uci) -> PositionDelta`.
  - Comprehensive unit tests in `tests/test_position_delta.py` with 100% pass rate.

---

## Pending Roadmap Tasks

### Phase 2: Inference Layer (Complete)

- [x] **TASK-011 — Knowledge Base: tactics concepts (`backend/knowledge/tactics.json`)**
  - Defined complete schemas for 5 tactics concepts: `hanging_piece`, `removal_of_defender`, `fork`, `pin`, `material_gain`.
  - Condition strings strictly reference official `PositionDelta` field names with allowed operators (`==`, `>`, `<`).
- [x] **TASK-012 — Knowledge Base: development concepts (`backend/knowledge/development.json`)**
  - Defined complete schemas for 6 development concepts: `develops_piece`, `develops_with_tempo`, `premature_queen_movement`, `repeated_piece_movement`, `failure_to_develop`, `connecting_rooks`.
- [x] **TASK-013 — Knowledge Base: explanation templates (`backend/knowledge/templates.json`)**
  - Implemented multi-level templates (`beginner`, `intermediate`, `advanced`) for all 11 concepts across tactics and development, plus `fallback`.
- [x] **Knowledge Base Verification Tests (`tests/test_knowledge_base.py`)**
  - Comprehensive schema validation ensuring every concept has valid fields, confidence rules, templates, lessons, matching template keys, and valid `PositionDelta` condition field names.
- [x] **TASK-014 — Concept matcher engine (`backend/inference/concept_matcher.py`)**
  - Implemented declarative rule evaluation reading directly from JSON knowledge bases.
  - Supports field type awareness (bool, int, list length, field-to-field comparisons) and the special `stockfish_eval_positive_after` sacrifice detection condition.
  - Implemented confidence scoring (`high`, `medium`, `low`) and dual-level result sorting by concept importance and match confidence.
  - Created unit tests in `tests/test_concept_matcher.py` (37 total tests passing across project).

---

### Phase 3: Classification Layer (Complete)

- [x] **TASK-015 — Multi-signal move classifier (`backend/inference/classifier.py`)**
  - Implemented multi-signal evaluation: checks checkmate/forced mate, compensated sacrifices, eval thresholds (`blunder`, `mistake`, `inaccuracy`), best move matches (`BEST`), and standard moves (`GOOD`).
  - Implemented `get_best_move_explanation()` producing concise explanatory statements.
  - Created unit tests in `tests/test_classifier.py`.
- [x] **TASK-016 — Causal chain builder (`backend/inference/causal_chain.py`)**
  - Implemented step-by-step plain English reasoning chain generation (piece movement, captures, attack vectors, lack of defenders, lost defenders, forks, pins, checks, evaluation shift in pawns, and classification result).
  - Enforced design rules: no centipawn terminology, no raw UCI strings, max 10 steps.
  - Created unit tests in `tests/test_causal_chain.py`.

---

### Phase 4: Explanation Layer (Complete)

- [x] **TASK-017 — Deterministic template generator (`backend/explanation/template_generator.py`)**
  - Implemented `generate_explanation()` and `format_eval_delta()` with caching of `templates.json` and lessons.
  - Resolved dynamic variables (`piece`, `square`, `from_square`, `attacker`, `defender_count`, `best_move`, `eval_delta`) with safe `defaultdict` fallback (`?`) to prevent crashes.
  - Implemented skill-level adaptation (`beginner`, `intermediate`, `advanced`) with robust fallback.
  - Created unit tests in `tests/test_template_generator.py`.
- [x] **TASK-018 — LLM-assisted generator with fallback (`backend/explanation/llm_generator.py`)**
  - Implemented `generate_with_llm()` calling Claude Haiku with grounded, structured facts (no raw FEN).
  - Implemented response parsing separating explanation and actionable lesson via `"Lesson:"`.
  - Silent exception fallback (`None`) ensuring deterministic template reliability.
  - Created unit tests in `tests/test_llm_generator.py`.

---

### Phase 5: API Layer (Complete)

- [x] **TASK-019 — POST /analyze/move endpoint (`backend/api/routes/analyze.py`)**
  - Integrated 4-layer inferential pipeline (FEN validation, move application, PositionDelta extraction, Stockfish evaluation, ConceptMatch inference, Classifier with Causal Chain reasoning, and LLM/deterministic explanation generator).
  - Implemented robust error handling (400 for invalid FEN/illegal moves, 503 if Stockfish is missing, 200 with fallback if LLM is unavailable).
- [x] **TASK-020 — POST /analyze/game endpoint (`backend/api/routes/analyze.py`)**
  - Implemented full PGN parser integration analyzing moves sequentially at optimal engine depth.
  - Computed game summary: total blunders, mistakes, inaccuracies, top 3 key moments by evaluation delta, and recurring concept weaknesses.
  - Created integration and unit tests in `tests/test_api.py` (57 total tests passing across project).

---

### Phase 6: Frontend Integration (Complete)

- [x] **TASK-021 — PGN upload and API client (`frontend/app/page.tsx`, `frontend/lib/api.ts`)**
  - Implemented typed TypeScript API client supporting both full PGN game analysis (`/analyze/game`) and single-move positions (`/analyze/move`).
  - Created interactive home page with sample presets, input validation, error handling, player-level selectors, and Claude AI toggle.
- [x] **TASK-022 — Move list with classification badges (`frontend/components/MoveList.tsx`)**
  - Formatted paired moves table with full color-coded badges (`BRILLIANT`, `GREAT`, `BEST`, `GOOD`, `INACCURACY`, `MISTAKE`, `BLUNDER`).
  - Implemented interactive selection state and keyboard navigation sync.
- [x] **TASK-023 — Interactive explanation panel (`frontend/components/ExplanationPanel.tsx`)**
  - Integrated 5 core teaching sections: Header with badges, "What Changed" facts list, "Why It Matters" prose, Recommended Better Move, `LessonCard`, and collapsible Causal Reasoning Chain.
- [x] **TASK-024 — Interactive board synchronization (`frontend/components/ChessBoard.tsx`, `frontend/app/analyze/[id]/page.tsx`)**
  - Integrated `react-chessboard` with automatic board position replay and blue/indigo highlights for last move squares.
  - Implemented Arrow Left / Arrow Right keyboard navigation.
- [x] **TASK-025 — Evaluation bar (`frontend/components/EvalBar.tsx`)**
  - Animated evaluation bar with -5.0 to +5.0 pawn clamping, score tags, and blunder flash transition animation.
- [x] Verified full Next.js 16 build (`npm run build`) and backend tests (`python -m pytest tests/ -v`).

---

### Phase 7: More Chess Concepts & Refinements (Complete)

- [x] **TASK-026 — Pin detection in position delta (`backend/engine/position_delta.py`, `backend/knowledge/tactics.json`)**
  - Detects absolute and relative pins restricting piece mobility.
- [x] **TASK-027 — Fork detection in position delta (`backend/engine/position_delta.py`, `backend/knowledge/tactics.json`)**
  - Detects multi-target piece and pawn forks.
- [x] **TASK-028 — Extended classification labels (`backend/inference/classifier.py`)**
  - Added `GREAT` moves (significant evaluation improvement with tactical/positional concepts without raw material capture).
  - Added `BRILLIANT` moves (sound piece sacrifice leading to decisive advantage/mate).
  - Added `discovered_attack` concept and templates to knowledge base.
  - Verified with 59 passing tests in `tests/`.

---

### Phase 8: Polish & Deployment (Complete)

- [x] **TASK-029 — Player level adaptation (`backend/explanation/level_adapter.py`)**
  - Implemented `estimate_level_from_elo()` mapping Elo ratings to coaching tiers (`beginner`, `intermediate`, `advanced`).
  - Implemented `adapt_lesson()` simplifying chess jargon for beginners while preserving technical nuance for advanced tiers.
- [x] **TASK-030 — Game summary & recurring patterns (`backend/api/routes/analyze.py`)**
  - Implemented `generate_game_summary()` identifying top key moments by evaluation shift and tracking recurring tactical weaknesses.
- [x] **TASK-031 — Error states & loading UI (`frontend/app/page.tsx`, `frontend/app/analyze/[id]/page.tsx`)**
  - Clear error notifications, input validation, and loading spinners.
- [x] **TASK-032 — Production deployment configuration (`Procfile`, `render.yaml`, `vercel.json`, `README.md`)**
  - Configured Render backend specifications with Stockfish installation, Next.js Vercel setup, and comprehensive documentation.

---

### Phase 9: Optional LLM Enhancement (Complete)

- [x] **TASK-033 — LLM safety guards & rate limiting (`backend/config.py`, `backend/api/routes/analyze.py`)**
  - Configured `LLM_MAX_CALLS_PER_GAME` rate limiting and silent fallback to deterministic templates.

---

## Final Project Status: 100% Complete & Verified 🚀
- All 33 tasks across Phases 0 through 9 are implemented and verified.
- **Backend Tests**: 62 / 62 unit & integration tests passing (`python -m pytest tests/ -v`).
- **Frontend Build**: Zero errors in production Next.js 16 build (`npm run build`).


### Phase 10: Server Engine Elimination & Pure Inferential Backend (Complete)

- [x] **TASK-034 — Server-Side Engine Removal & Client-Computation Architecture**
  - Removed all server-side chess engines (`backend/engine/stockfish_client.py`, `backend/engine/lightweight_engine.py`, `backend/engine/lichess_client.py`).
  - Shifted all chess engine calculations to client-side WebAssembly (`StockfishEngine("lite")` in browser).
  - Backend is 100% focused on inference and explanation: facts (`PositionDelta`), concepts (`ConceptMatcher`), classification (`Classifier`), causal reasoning (`CausalChain`), and structured LLM coaching explanations.
  - Eliminated `stockfish` python requirement and system package from `backend/requirements.txt`, `Dockerfile`, `backend/Dockerfile`, and `render.yaml`.
  - Streamlined `backend/api/routes/analyze.py` from 1,224 lines down to ~650 lines of clean, fast code.
  - Verified 116 / 116 tests passing in under 2 seconds.

---

### Phase 11: Accurate Brilliant & Great Move Classification (Complete)

- [x] **TASK-035 — Strict Minor/Major Piece Sacrifice & Only-Move Detection**
  - Implemented `is_minor_or_major_sacrifice()` in `backend/inference/classifier.py`:
    - Requires sound sacrifice of a minor or major piece (`knight`, `bishop`, `rook`, `queen` — pawns never count for Brilliant).
    - Requires net material offered $\ge 2$ pawns (e.g. piece for 0/1 pawn, exchange sacrifice of rook for minor piece or 0/1 pawn, queen sacrifice).
    - Excludes defended equal trades (e.g. defended knight attacked by bishop where mover recaptures).
    - Confirmed either on board en prise (undefended or attacked by strictly lower-value piece with difference $\ge 2$) or via PV continuation settling net down $\ge 2$.
    - Enforced engine guards: `(is_best_move or loss <= 0.025)`, `not is_recapture`, `ep_after >= 0.45` (not a bad position after), `ep_before < 0.90` (not overwhelmingly winning already).
  - Refined **GREAT** classification:
    - Identifies true only-moves that balance/maintain evaluation (`ep_after >= 0.40`) where all other engine lines drop significantly into a bad/worse position (`ep_best - ep_second >= 0.15` or `ep_second <= 0.35`).
    - Verified Englund Gambit line: `6. Nc3` and `7. Rb1` are properly awarded `GREAT`, not falsely tagged `BRILLIANT`.
  - Added full test coverage in `tests/test_classifier.py` (121 / 121 tests passing).

---

### Phase 12: Chesslysis UI Restructure, Navigation Shell & Pre-Scan Architecture (Complete)

- [x] **TASK-036 — Pre-Load Stockfish Evaluation & Zero-Flicker Navigation**
  - Moved full Stockfish game evaluation to the Home page with a responsive spinner and real-time progress card (`Evaluating move X of Y...`).
  - Pre-computes 100% of engine positions before routing to the review page, preventing live moves and classifications from changing in front of user's eyes.
  - Passes complete evaluations to `/analyze/game/evals` once; calls backend only for on-demand LLM explanations.
- [x] **TASK-037 — Rebranded UI to Chesslysis & Wireframe Alignment**
  - Restructured home page to strictly match wireframe `home.png`:
    - Brand name: **Chesslysis**
    - "Hello, User!" banner card
    - "Analyze game :" section with 4 interactive cards: Paste PGN, Paste FEN, Sample Games, Live Board.
    - PGN and FEN input boxes with presets and FEN direct board launcher.
- [x] **TASK-038 — Responsive NavigationShell & Three Core Routes**
  - Implemented `NavigationShell`:
    - Desktop: Collapsible sidebar with hamburger toggle menu, brand header, active item indicators.
    - Mobile: Clean 3-button bottom navigation bar (Home, Analysis, Profile).
  - Routes:
    - `/` $\rightarrow$ Home page (restructured per wireframe).
    - `/analysis` $\rightarrow$ Plain board interactive analysis with live EvalBar and Stockfish engine lines.
    - `/analysis/:id` $\rightarrow$ Complete game review page with zero-flicker pre-computed moves.
    - `/profile` $\rightarrow$ Profile page with "Coming Soon" roadmap card.
    - `/analyze/:id` $\rightarrow$ Re-exports analysis detail page for backwards compatibility.

---

### Phase 13: Chess.com-Level Interaction Polish & Best-Move Bug Fix (Complete)

- [x] **TASK-039 — Best-Move Classification Bug Fix & Threat Arrow Removal**
  - Fixed false `BEST` classification bug in `backend/inference/classifier.py` where zero-eval moves were treated as `loss <= 0.001`; now requires true engine top-candidate match and defaults unanalyzed moves to `GOOD` or `BOOK`.
  - Removed hardcoded `classification: "BEST"` in `frontend/app/analyse/page.tsx` on piece drops; now performs live Stockfish evaluation before assigning real move quality.
  - Completely removed threat arrows from all analysis routes (`/analyse`, `/analyse/:id`, `/analysis`, `/analysis/:id`); board exclusively renders the clean green arrow for the engine's best move.
- [x] **TASK-040 — Chess.com-Level Fluid Piece Movement & Visual Micro-Interactions**
  - Configured `snapToCursor={false}` and `allowDragOutsideBoard={true}` on `<Chessboard />`, eliminating the critical bug where `react-chessboard` clamped dragging coordinates to stale `(0, 0)` container offsets and forcibly jumped pieces to cursor center upon click.
  - Separated animation timings: `animationDuration={0}` in interactive mode for 1:1 instantaneous piece dragging and placement without drift; `animationDuration={200}` in review mode for smooth move stepping transitions.
  - Added `@keyframes chesscom-badge-pop` spring bounce animation (`0.2 -> 1.2 -> 0.94 -> 1.0`) for classification symbols on target landing squares.
  - Added drop-square highlighting (`customDropSquareStyle`), smooth active button press states (`active:scale-95`), and fluid cubic-bezier evaluation bar transitions.
  - Added full `prefers-reduced-motion` detection disabling animations for accessibility.

---

### Phase 14: Evidence-Driven Architecture & Phase C Component Decomposition (Complete)

- [x] **TASK-041 — Versioned Analysis Evidence Pipeline (v1.0)**
  - Introduced versioned canonical endpoints `POST /analyze/evidence/game`, `POST /analyze/evidence/move`, and `POST /analyze/evidence/explain` consuming typed `AnalysisEvidenceSchema`.
  - Added strict requirement: raw PGN without engine evaluations returns `HTTP 422 Unprocessable Content`. Opening-book preview preserved separately via `POST /analyze/fast` (`allow_book_only=True`).
  - Added graceful rate-limiting fallback: rate-limited or failed LLM explanations gracefully degrade to deterministic template coaching with `rate_limited=True` and `explanation_source="template"` without failing.
  - Added full test coverage in `tests/test_evidence_pipeline.py`.
- [x] **TASK-042 — Modular Chessboard & Page Architecture Decomposition**
  - Streamlined `frontend/components/ChessBoard.tsx` from ~550 to ~120 lines by extracting focused hooks:
    - `useBoardDimensions`: Container resizing and reduced motion detection.
    - `SquareBadge`: Pixel-offset classification badge rendering with pop animation.
    - `useSquareHighlights`: Layered square styling, check glow, legal move rings/dots.
    - `useBoardInteractions`: Move handling, click-to-move, and vertical promotion dialog.
  - Centralized design tokens and classification configs into `frontend/lib/constants/chessTokens.tsx`.
  - Streamlined `frontend/app/analyse/[id]/page.tsx` from 763 down to 350 lines by extracting:
    - `useEngineSettings`: Centralized localStorage persistence and settings state.
    - `useReviewNavigation`: Position replay, move stepping, and keyboard navigation.
    - `useExploreMode`: Branching exploration and client-side engine evaluation.
    - `useBestMoveArrow`: Top candidate engine arrow resolution.

---

### Phase 15: Chess.com-Grade UX Polish (Phase D — Complete)

- [x] **TASK-043 — Legality Guarded Pawn Promotions & Visual Feedback**
  - Fixed premature promotion dialog bug: `handlePromotionCheck` now strictly validates destination legality in `chess.js` before displaying the vertical promotion dialog, preventing illegal promotions.
  - Fixed legal move indicator CSS layering bug: switched from shorthand `background` to `backgroundImage`, preserving underlying `lastMoveFrom`/`lastMoveTo` square tints beneath legal move dots and capture rings.
  - Removed duplicate outer container borders and shadows around the chessboard, eliminating the double-rim artifact.
  - Added `touch-none` (`touch-action: none`) to the chessboard wrapper to prevent mobile pull-to-refresh or page dragging during piece movement.
- [x] **TASK-044 — Dual-Orientation EvalBar & Extended Keyboard Navigation**
  - Added `boardOrientation` support to `EvalBar`: when board is flipped to Black, the eval bar smoothly inverts to align with the player's perspective.
  - Extended keyboard shortcuts across analysis and review pages:
    - `ArrowLeft` / `ArrowRight`: Step previous / next move.
    - `ArrowUp` / `Home`: Jump to starting position.
    - `ArrowDown` / `End`: Jump to latest move.
    - `f` / `F`: Toggle board orientation (flip).
  - Enhanced synthesized Web Audio effects in `frontend/lib/audio.ts` with distinct tactile checkmate chimes and castling double-taps (100% synthesized, zero external audio assets).
  - Fixed Tailwind `py-0.2` bug in `MoveList.tsx` with crisp `py-[2px]` and accessible `aria-current="step"` indicators.

---

### Phase 16: Chess Analysis & Coaching Quality (Phase E — Complete)

- [x] **TASK-045 — Tactical & Positional Concept Expansion**
  - Added new tactical motif: `skewer` in `backend/engine/position_delta.py` with multi-directional slider ray tracing and target verification.
  - Added new tactical motif: `passed_pawn` in `backend/knowledge/tactics.json` identifying passed pawn creations and pushes.
  - Added new positional concepts in `backend/knowledge/development.json`: `isolated_pawn` and `weakened_king_shelter`.
  - Added multi-tier coaching explanations in `backend/knowledge/templates.json` for all new concepts across `beginner`, `intermediate`, and `advanced` skill tiers.
  - Fixed false `greek_gift` classification bug: added `captured_piece == pawn` to prevent standard bishop checks from falsely claiming a Greek Gift sacrifice.
  - Added contextual best-move explanations in `backend/inference/classifier.py` for all new concepts.
- [x] **TASK-046 — Causal Chain & Grounded Opponent Refutations**
  - Implemented `continuation_facts()` in `backend/explanation/refutation.py` generating deterministic, engine-verified continuation statements for positive moves (`BEST`, `GREAT`, `BRILLIANT`, `EXCELLENT`).
  - Integrated `cause_facts` into `build_reasoning_chain()` in `backend/inference/causal_chain.py`:
    - Step-by-step causal chain articulates: 1) What changed, 2) Tactical patterns created (skewers, forks, pins, checks), 3) Why it worked or failed, 4) What the opponent can do next (punishment/refutation line), 5) Evaluation shift and classification.
  - Integrated deterministic refutation facts into `generate_explanation()` in `backend/explanation/template_generator.py`:
    - For inaccuracies, mistakes, and blunders, explanations clearly state the opponent's strongest reply and material threat before recommending the better alternative.
    - Preserves 100% deterministic fallback when LLM keys are absent or services are rate-limited.
- [x] **TASK-047 — Comprehensive Coaching Quality Verification**
  - Created `tests/test_coaching_quality.py` validating skewer detection, passed pawn advances, isolated pawn creation, weakened king shelter, causal refutation on blunders, and end-to-end evidence-grounded pipelines.
  - 136 / 136 backend unit & integration tests passing (`python -m pytest tests/ -v`).
  - Zero errors in production Next.js 16 build (`npm run build`).

---

### Phase 17: Chess Accuracy Benchmark (Phase F — Complete)

- [x] **TASK-048 — Curated Benchmark Suite & Precision Corrections**
  - Created reproducible benchmark package in `benchmark/` (`schema.py`, `dataset.py`, `evaluator.py`, `reporter.py`, `run_benchmark.py`).
  - Curated 50 manually verified test positions covering tactical motifs (forks, pins, skewers, discovered attacks, sacrifices, mating threats), positional concepts (passed/isolated pawns, king safety, development, tempo), move classifications (`BEST`, `GREAT`, `BRILLIANT`, `GOOD`, `EXCELLENT`, `INACCURACY`, `MISTAKE`, `BLUNDER`, `MISS`), tactical refutations, and edge cases (forced moves, equal positions, mate sequences, depth 0/missing engine evidence).
  - Fixed false-positive `BRILLIANT` bug in Check 3 of `is_minor_or_major_sacrifice` in `backend/inference/classifier.py` by excluding the landing square (`sq != move_obj.to_square`) to prevent equal trades from registering as sacrifices.
  - Eliminated false mating triggers in `backend/knowledge/tactics.json` by adding `is_checkmate: bool = False` to `PositionDelta` and enforcing `is_checkmate == true` for `smothered_mate` and `back_rank_mate`.
  - Added square coordinate literal support in `tests/test_knowledge_base.py` to allow square-targeted motifs like Greek Gift (`to_square == h7`).
  - Created regression suite `tests/test_benchmark.py` validating automated performance thresholds ($\ge 95\%$ accuracy, recall, refutation, grounding; 0 false brilliancies/greats).
  - Executed benchmark: **50 / 50 passing positions (100.0%)**, **100.0% classification accuracy**, **100.0% macro recall**, **100.0% refutation correctness**, **100.0% grounding**, **0 false brilliancies**, **0 false greats**.
  - Generated reproducible benchmark reports in `benchmark/report.md` and conversation artifact.

---

### Phase 18: Native Drag Performance Optimization (Phase G — Step 3 Complete)

- [x] **TASK-049 — High-Refresh Native Drag Performance via TouchBackend**
  - Inspected `react-chessboard` (v4.7.3) and discovered that desktop defaults to `HTML5Backend`, where native browser `dragover` events are throttled to ~20-30Hz, dropping up to ~80% of positional updates during rapid piece manipulation.
  - Replaced desktop `HTML5Backend` bottleneck with `TouchBackend` from `react-dnd-touch-backend` (already bundled dependency of `react-chessboard`, adding zero new dependencies or duplicate DnD providers).
  - Configured optimal `TOUCH_BACKEND_OPTIONS` (`enableMouseEvents: true`, `enableTouchEvents: true`, `delayMouseStart: 0`, `delayTouchStart: 0`, `touchSlop: 3`, `ignoreContextMenu: true`):
    - Replaces throttled HTML5 `dragover` events with unthrottled DOM `mousemove` events running at the display refresh rate (60Hz / 120Hz / 144Hz).
    - Preserves click-to-move and legal move dots/rings via `touchSlop: 3` (cleanly segregating clicks from drags).
    - Preserves vertical promotion dialog and custom promotion choices (`wQ`, `wR`, `wB`, `wN`).
    - Preserves mobile viewport touch gestures and touch tap-to-move.
    - Preserves board orientation flipping (`white` / `black`) and square highlights/badges.
  - Measured before/after metrics using Playwright browser testing:
    - **Position Updates**: 10 updates across 60 steps (baseline HTML5Backend) $\rightarrow$ **62 updates across 60 steps (100% update fidelity with TouchBackend)**.
    - **Average Frame Time**: 107.11ms $\rightarrow$ **19.23ms** (median/p95: 16.8ms, running fluidly at 60fps refresh).
    - **Max Frame Time**: 516.6ms $\rightarrow$ **133.3ms**.
    - **DragOver Throttling**: 56 throttled events $\rightarrow$ **0 throttled events**.
  - All 143 backend unit/integration tests passing (`python -m pytest tests/ -v`).
  - Production Next.js build verified with zero errors (`npm run build`).

---

### Phase 19: Single Chessboard Instance Refactor (Phase G — Step 4 Complete)

- [x] **TASK-050 — Elimination of Duplicate Chessboard Instances & Responsive Layout Consolidation**
  - Refactored both `/analyse` and `/analyse/[id]` to eliminate duplicate desktop and mobile `ChessBoard` instances (`analysis-board-desktop`/`analysis-board-mobile` and `review-board-desktop`/`review-board-mobile`).
  - Implemented a unified CSS-responsive parent grid (`grid grid-cols-1 lg:grid-cols-12 gap-5`) mounting **exactly one `ChessBoard`** (`id="analysis-board"` / `id="review-board"`):
    - Desktop (`lg:`): Left column (`lg:col-span-7 xl:col-span-8 lg:order-1`) renders `EvalBar` + `ChessBoard`. Right column (`lg:col-span-5 xl:col-span-4 lg:order-2`) renders `ExplanationPanel`, `AnalysisLines`, and `MoveList`.
    - Mobile/Tablet (`< lg:`): Single-column flex layout (`max-w-[540px]`) arranges `AnalysisLines` $\rightarrow$ `ExplanationPanel` $\rightarrow$ `EvalBar` $\rightarrow$ `ChessBoard` $\rightarrow$ `MoveStrip` via CSS `order-` utilities.
  - Sizing & Aspect Ratio: Preserved strict 1:1 aspect ratio across all breakpoints (538x538px at 1440px, 478x478px at 768px, 372x372px at 390px).
  - Resizing Stability: Verified that dynamic viewport resizing (1440px $\rightarrow$ 390px $\rightarrow$ 768px $\rightarrow$ 1440px) retains the identical DOM element instance (`isSameMountedElement: true`), keeping board move state, piece positions, and square highlights 100% intact with zero remounts.
  - Measured DOM reduction via Playwright:
    - **Total DOM Nodes**: 1,013 $\rightarrow$ **566** on `/analyse` (-44.1%); 1,042 $\rightarrow$ **584** on `/analyse/[id]` (-43.9%).
    - **Board Squares in DOM**: 128 $\rightarrow$ **64 (exactly 64 squares)**.
    - **Pieces in DOM**: 64 $\rightarrow$ **32 pieces**.
    - **Console / Hydration Issues**: 0 errors, 0 hydration warnings.
  - Verified drag-and-drop, click-to-move, board flipping (`f`), and pawn promotion.
  - Preserved all uncommitted changes across frontend and backend.

---

### Phase 20: Drag-Start Rendering Optimization (Phase G — Step 5 Complete)

- [x] **TASK-051 — Optimize Drag-Start Rendering & Square Highlight Memoization**
  - Investigated `useBoardInteractions.ts` and `useSquareHighlights.ts` drag-start bottlenecks:
    - `handlePieceDragBegin` called synchronous `setSelectedSquare(sourceSquare)`, which forced full React state reconciliation across all 64 `<Square>` subcomponents in `react-chessboard` on pointer-down/drag-start before the drag gesture even began.
    - Recomputed `chess.moves({ square, verbose: true })` and instantiated `new Chess(fen)` redundantly on drag-start, promotion checks, and drop validation.
    - `useSquareHighlights` computed 64-square custom styles fresh on each render without separating static base styles (last move, check) from interactive click selection styles.
  - Implemented LRU legal moves cache in `frontend/components/chessboard/useBoardInteractions.ts`:
    - Added `legalMovesCacheRef` (`useRef<Map<string, Move[]>>`) keyed by `${position}:${sq}` with 256-entry capacity.
    - Replaced redundant `chess.moves` and `new Chess(fen)` calls with `getLegalMovesForSquare(sq)` across legal move lookups, `handlePromotionCheck`, and `handlePieceDrop`.
    - Made `handlePieceDragBegin` a zero-render no-op when `selectedSquare === null`, preventing any React commit during drag gestures while preserving full click-to-move on square clicks.
  - Implemented layered style memoization in `frontend/components/chessboard/useSquareHighlights.ts`:
    - Split highlight generation into stable `baseStyles` (keyed on `position`, `lastMove`, and `inCheck`) and interactive selection styles.
    - When `selectedSquare === null`, returns memoized `baseStyles` referentially unchanged, allowing React prop diffing to completely skip reconciling the 64 squares during drag start and piece movement.
  - Passed `position` prop into `useSquareHighlights` in `frontend/components/ChessBoard.tsx` for stable base style cache invalidation across moves.
  - Profiled and measured before/after performance with Playwright & Chrome Performance Profiler:
    - **Drag-Start Duration**: 141.1ms $\rightarrow$ **59.7ms** (-57.7% latency reduction).
    - **Square DOM Mutations on Drag Start**: 7 mutations $\rightarrow$ **1 mutation** (only the dragged piece element moves; zero square style re-renders).
    - **Main-Thread Long Tasks on Drag Start**: 3 long tasks $\rightarrow$ **1 long task**.
    - **Drag Smoothness with Active Stockfish**: p95 frame time **16.8ms** (solid 60fps refresh), max frame time reduced from **216.7ms** $\rightarrow$ **67.9ms** (-68.7%).
    - **Click-to-Move & Drag-to-Move**: 100% verified (selection highlighting, legal move radial dots, capture target rings, promotion dialog, and drop validation).
  - All 143 backend unit/integration tests passing (`python -m pytest tests/ -v`).
  - Production Next.js Turbopack build verified with zero errors (`npm run build`).

---

## Final Project Status: 100% Complete & Verified 🚀
- All Phase C, Phase D, Phase E, Phase F, and Phase G (Steps 3, 4 & 5) tasks implemented and verified.
- **Backend Tests**: 143 / 143 unit & integration tests passing (`python -m pytest tests/ -v`).
- **Frontend Build**: Zero errors in production Next.js 16 build (`npm run build`).

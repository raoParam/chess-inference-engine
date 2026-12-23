# Backend engine map

Current inventory after the verified evidence migration and legacy pipeline removal.

## Module inventory

Paths are relative to the repository root.

| Module | Purpose |
| --- | --- |
| `backend/config.py`, `logging_config.py` | Configuration, provider settings and logging. |
| `backend/models.py` | Client evaluation and compatibility API models. |
| `backend/api/main.py`, `api/routes/health.py` | FastAPI application and health endpoint. |
| `backend/api/routes/analyze.py` | Classifies client evaluations and runs the verified explanation pipeline on request. |
| `backend/api/routes/chesscom.py`, `integrations/chesscom.py` | Public profile, archives, statistics and cached games. |
| `backend/engine/position_parser.py` | Legal FEN, SAN/UCI, PGN and notation conversion. |
| `backend/engine/position_delta.py` | Movement identity extraction for classification and response compatibility; standalone geometry helpers used by regression tests. |
| `backend/engine/opening_book.py`, `data/build_book.py` | Local opening book lookup and offline generation. |
| `backend/inference/classifier.py` | Expected points, move grades, verified sacrifice acceptance and missed opportunities. |
| `backend/evidence/types.py`, `config.py`, `pack.py` | Internal evidence dataclasses, thresholds and bounded API schemas. |
| `backend/evidence/adapter.py`, `verify.py` | Convert both explanation contracts and verify submitted moves, lines and mate claims. |
| `backend/evidence/timeline.py`, `ledger.py` | Legal replay, quiet-end material, exchange evaluation and board ledger. |
| `backend/evidence/motifs/base.py`, `registry.py` | Detector context, countermeasure tests and registration. |
| `backend/evidence/motifs/exchanges.py`, `forks.py`, `pins.py`, `lines.py` | Material exchanges, forks, pins and geometric line tactics. |
| `backend/evidence/motifs/defenders.py`, `forcing.py`, `material.py` | Defender tactics, forcing moves and material motifs. |
| `backend/evidence/motifs/mate_generic.py`, `mates.py` | Verified checkmate and named pattern recognition. |
| `backend/evidence/static/features.py`, `finder.py`, `effects.py` | Positional features, comparisons and verified move effects. |
| `backend/evidence/judge.py`, `requirements.py`, `knowledge.py` | Story selection, required factual details and coaching vocabulary lookup. |
| `backend/explanation/compose.py`, `story_prompt.py`, `guard.py` | Deterministic draft, constrained phrasing, caching and validation. |
| `backend/explanation/llm_generator.py`, `level_adapter.py` | Provider chain and Elo-to-level mapping. |

Packaged opening data is local in `backend/data/opening_book.json` and `lichess_openings_trie.json`. Original coaching drafts are in `backend/knowledge/chess_terms.json`, `style_examples.json` and `style_guide.md`.

## Endpoint contracts

All JSON fields appear below in their named schema definitions. The request column also records path/query parameters and default values. Framework validation errors return HTTP 422 with `detail` containing validation entries (`loc`, `msg`, `type`, and potentially `input` and `ctx`); explicit HTTP errors return `detail`. The client sends evaluation data; the backend does not request engine searches.

| Method | Path | Request | Successful response and behavior |
| --- | --- | --- | --- |
| GET | `/health` | No parameters | HealthResponse. |
| POST | `/analyze/game/evals` | AnalyzeGameEvalsRequest | GameAnalysisResponse; uses supplied per-position evaluations. |
| POST | `/analyze/game` | AnalyzeGameRequest | GameAnalysisResponse; requires client positions at runtime. |
| POST | `/analyze/explain` | ExplainMoveRequest; request address/header used for rate limit | MoveAnalysisSchema; on-demand verified coaching with deterministic fallback. |
| POST | `/analyze/evidence/game` | AnalysisEvidenceSchema | ExplanationResponseSchema; versioned whole-game classification only. |
| POST | `/analyze/evidence/move` | MoveAnalysisEvidenceRequest | MoveExplanationItemSchema; versioned single-move classification only. |
| POST | `/analyze/evidence/explain` | ExplainEvidenceRequest; request address/header used for rate limit | MoveExplanationItemSchema; versioned verified on-demand explanation. |
| GET | `/chesscom/profile/{username}` | Path username | ChessComProfileSchema; validates public username. |
| GET | `/chesscom/stats/{username}` | Path username; query force_refresh=false | Untyped object containing any available keys bullet, blitz, rapid, daily; each is the upstream mode object (e.g. last, best, record). No fixed nested response schema. |
| GET | `/chesscom/games/{username}` | Path username; query limit=null, force_refresh=false, year=null, month=null | ChessComGamesResponse; synchronizes or reads a monthly archive. |
| GET | `/chesscom/games/{username}/year/{year}` | Path username, year; query force_refresh=false | ChessComGamesResponse; annual archive (month=null). |
| POST | `/chesscom/sync` | SyncRequest | ChessComGamesResponse; synchronizes requested archive. |
| GET | `/chesscom/game/{uuid}` | Path uuid | ChessComGameSchema; 404 if the game is absent from the cache. |

FastAPI also exposes GET `/openapi.json` (OpenAPI object containing openapi, info, paths, components), GET `/docs` (Swagger UI HTML), GET `/docs/oauth2-redirect` (OAuth redirect HTML), and GET `/redoc` (ReDoc HTML). These framework routes have no declared body or query parameters.

### Request and response fields

Required/default values are defined in `backend/models.py`, `backend/api/routes/health.py` and `backend/api/routes/chesscom.py`. The following field inventories include nested model references and optional/default fields; they do not imply all values are required.

| Schema | JSON fields |
| --- | --- |
| HealthResponse | status, engine_mode |
| ClientLine | multipv, depth, cp, mate, pv |
| ClientPositionEval | fen, depth, cp, mate, best_move (input alias bestMove), pv, lines (ClientLine[]), stage |
| AnalyzeGameRequest | pgn, use_llm, api_key, user_provider, positions (ClientPositionEval[]) |
| AnalyzeGameEvalsRequest | pgn, positions (ClientPositionEval[]) |
| ExplainMoveRequest | fen_before, move, eval_before, eval_after, best_move, pv, analysis_stage, analysis_depth, api_key, user_provider, classification_override, evidence_pack, player_level |
| EngineCandidateLineSchema | multipv, depth, score_cp, mate_in, best_move_uci, best_move_san, pv |
| PositionEvalEvidenceSchema | score_cp, mate_in, depth, best_move_uci, best_move_san, pv, alt_lines (EngineCandidateLineSchema[]), played_line (EngineCandidateLineSchema) |
| MoveEvidenceSchema | index, turn, san, uci, fen_before, fen_after, eval_before (PositionEvalEvidenceSchema), eval_after (PositionEvalEvidenceSchema), time_spent_ms, stage, history_uci, player_rating, threat |
| AnalysisEvidenceSchema | schema_version, client_engine, game_metadata, moves (MoveEvidenceSchema[]) |
| MoveAnalysisEvidenceRequest | schema_version, move_evidence (MoveEvidenceSchema), player_level, use_llm, api_key, user_provider |
| ExplainEvidenceRequest | schema_version, move_evidence (MoveEvidenceSchema), player_level, api_key, user_provider, classification_override |
| PositionDeltaSchema | move_uci, move_san, color, piece_moved, from_square, to_square, captured_piece, new_attackers_on_moved_piece, removed_attackers_on_moved_piece, new_pieces_attacked_by_move, removed_pieces_attacked_by_move, pieces_losing_defenders, pieces_gaining_defenders, opened_files, closed_files, opened_diagonals, closed_diagonals, mobility_delta, king_safety_delta, material_delta, pins_created, forks_created, discoveries_created, skewers_created, checks_available, moved_piece_attacked, moved_piece_attacker_value, moved_piece_defender_count_after, piece_moved_value, new_isolated_pawns, new_doubled_pawns, new_passed_pawns, castling_rights_changed, is_check, is_checkmate, is_castling, is_en_passant, is_promotion |
| ConceptMatchSchema | concept_id, confidence, evidence, disqualifiers_present |
| MoveAnalysisSchema | move_san, move_uci, classification, eval_before, eval_after, eval_delta, best_move, best_move_explanation, continuation, continuation_san, position_delta (PositionDeltaSchema), concepts_matched (ConceptMatchSchema[]), reasoning_chain, explanation, lesson, explanation_source, rate_limited, analysis_degraded, analysis_stage, analysis_depth, opening_name, opening_book_hit, book_moves, eval_source, ep_loss, headline, because, line, story_type, confidence, warnings |
| GameAnalysisSummarySchema | total_blunders, total_mistakes, total_inaccuracies, key_moments (MoveAnalysisSchema[]), recurring_weaknesses, opening_name, opening_eco |
| GameAnalysisResponse | game_id, moves (MoveAnalysisSchema[]), summary (GameAnalysisSummarySchema), opening_name, opening_eco |
| MoveExplanationItemSchema | index, san, uci, fen_before, fen_after, classification, classification_reason, eval_before, eval_after, eval_delta, ep_loss, best_move, best_move_uci, continuation_san, position_delta (PositionDeltaSchema), concepts_matched (ConceptMatchSchema[]), reasoning_chain, explanation, lesson, explanation_source, rate_limited, llm_metadata, headline, because, line, story_type, confidence, warnings |
| ExplanationResponseSchema | schema_version, game_id, summary (GameAnalysisSummarySchema), moves (MoveExplanationItemSchema[]), opening_name, opening_eco |
| ChessComProfileSchema | username, name, avatar, title, country, location, followers, joined, last_online, is_streamer, url |
| ChessComPlayerSchema | username, rating |
| ChessComGameSchema | uuid, url, pgn, fen, white (ChessComPlayerSchema), black (ChessComPlayerSchema), player_color, player_result, result, winner, time_control, time_class, rules, rated, opening_name, eco, end_time |
| ChessComStatsSchema | wins, losses, draws, unknown, win_rate |
| ChessComGamesResponse | username, profile (ChessComProfileSchema), games (ChessComGameSchema[]), synced_count, archived_count, cache_hit, year, month, stats (ChessComStatsSchema) |
| SyncRequest | username, limit, year, month, force_refresh |

All CP/mate scores are White-relative. The verified pack bounds each PV to 12 plies; legacy evidence lists up to 30 plies are accepted and trimmed. The public analysis response models retain their compatibility fields.

## Runtime paths

- **Classification:** client evaluations → legal move identity and opening lookup → expected points and classifier → classification response. `position_delta` contains lightweight move identity, capture and check metadata. Expensive before/after delta analysis is not run.
- **Explanation:** click Explain → adapter → verify evidence → replay/timeline and ledger → tactical motifs and static effects → story → deterministic coach draft → optional provider phrasing → guard → plain-text response. UNEXPLAINED always uses the deterministic draft.
- Classification endpoints return empty strings for `explanation`, `lesson`, `explanation_source`, `best_move_explanation` / `classification_reason`, and empty arrays for `concepts_matched` and `reasoning_chain`. The response still includes the grade, scores, EP loss, SAN/UCI, best move, continuation and opening metadata. Explanation endpoints fill coaching fields only on demand, including legacy `/analyze/explain`.
- Frontend retains these compatibility fields in both MoveAnalysis and MoveExplanationItem. It uses movement origin/destination for navigation and badges, evaluation/EP loss for review, best move and SAN continuation for the board, and headline, explanation, lesson, line, confidence and story type after Explain. Legacy cached text without a story is cleared.

## Removed legacy pipeline

The deprecated concept matcher, causal chain, template generator, tactical patterns, candidate selector, refutation helper, old prompt builder and their rule/template JSON data were removed. The unused `/analyze/move` and `/analyze/fast` routes and frontend wrappers were deleted. No production callers of the old refutation helper remain. The archived 50-position benchmark now exercises the classifier and verified composer; its old concept/refutation wording targets are retained for historical comparison, not enforced as new detector acceptance thresholds.

## Engine and network

The backend consumes client Stockfish results. It does not launch Stockfish, use python-chess engine search or query a remote analysis engine. Opening recognition reads local files. Explanation-provider calls and the separate Chess.com public archive integration remain. See [EVIDENCE_PACK.md](EVIDENCE_PACK.md) for the evidence contract.

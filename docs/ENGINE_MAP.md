# Backend engine map

Audit scope: the existing backend Python modules, packaged data, FastAPI routes and dependencies. This is an inventory of the current implementation. No inference implementation or public API was changed.

## Module inventory

Paths are relative to the repository root.

| Module | Purpose |
| --- | --- |
| `backend/__init__.py` | Backend package marker. |
| `backend/config.py` | Loads environment configuration and defines evaluation thresholds, provider settings and rate limits. |
| `backend/logging_config.py` | Configures application logging. |
| `backend/models.py` | Internal position, engine-result and concept dataclasses; Pydantic request and response contracts. |
| `backend/api/main.py` | Builds the FastAPI application, configures CORS and lifespan, mounts routers. |
| `backend/api/routes/health.py` | Reports service health and client engine mode. |
| `backend/api/routes/analyze.py` | Validates positions and moves, normalizes browser evaluations, orchestrates inference, explanations and game summaries. |
| `backend/api/routes/chesscom.py` | Read-only Chess.com profile, statistics, archive, sync and cached-game endpoints. |
| `backend/engine/__init__.py` | Engine helper package marker; its Stockfish-communication description is stale. |
| `backend/engine/position_parser.py` | Validates FEN, applies legal SAN/UCI moves, parses PGN and converts UCI continuations to SAN. |
| `backend/engine/position_delta.py` | Compares boards for piece movement, attacks, defenders, lines, mobility, material, king safety, tactical flags and pawn structure. |
| `backend/engine/tactical_patterns.py` | Loads mate-pattern definitions and recognizes selected patterns from board geometry. |
| `backend/engine/opening_book.py` | Loads cached local opening-position and sequence tables and marks theoretical continuations. |
| `backend/inference/__init__.py` | Inference package marker. |
| `backend/inference/classifier.py` | Computes expected points, grades moves, checks sacrifice evidence and missed opportunities, describes recommended moves. |
| `backend/inference/concept_matcher.py` | Matches declarative knowledge rules against position deltas and client scores; assigns qualitative confidence. |
| `backend/inference/causal_chain.py` | Assembles reasoning strings from changes, concept tags, continuation facts and scores. |
| `backend/inference/candidate_selector.py` | Selects proposed deeper-analysis candidates from classifications and tactical flags; no production caller found. |
| `backend/explanation/__init__.py` | Explanation package marker. |
| `backend/explanation/refutation.py` | Replays supplied legal moves to derive material, mating, fork, pin and reply observations. |
| `backend/explanation/template_generator.py` | Builds deterministic coaching text and lessons from concepts and refutation strings. |
| `backend/explanation/level_adapter.py` | Adapts lessons for skill levels and provides an Elo-to-level helper. |
| `backend/explanation/llm_generator.py` | Builds prompts and calls the configured Anthropic, Gemini and Groq providers with fallback. |
| `backend/integrations/__init__.py` | Integrations package marker. |
| `backend/integrations/chesscom.py` | Fetches published profile, statistics and archive data; normalizes games and caches results. |
| `backend/data/build_book.py` | Offline generator for the hand-authored FEN-keyed opening book. |
| `backend/scripts/test_gemini_keys.py` | Git-ignored local Gemini credential diagnostic script; outside the deployed inference path and not executed during the audit. |

Packaged data: `backend/data/opening_book.json` holds the FEN-keyed opening book; `lichess_openings_trie.json` holds a local sequence trie. The five ECO TSV files, README and license record its source. `backend/knowledge/tactics.json`, `development.json`, `templates.json` and `checkmate_patterns.json` describe the current concept rules, wording and mate patterns.

## Endpoint contracts

All JSON fields appear below in their named schema definitions. The request column also records path/query parameters and default values. Framework validation errors return HTTP 422 with `detail` containing validation entries (`loc`, `msg`, `type`, and potentially `input` and `ctx`); explicit HTTP errors return `detail`. The client sends evaluation data; the backend does not request engine searches.

| Method | Path | Request | Successful response and behavior |
| --- | --- | --- | --- |
| GET | `/health` | No parameters | HealthResponse. |
| POST | `/analyze/move` | AnalyzeMoveRequest | MoveAnalysisSchema; validates move and optional evaluation FENs, then analyzes. |
| POST | `/analyze/game/evals` | AnalyzeGameEvalsRequest | GameAnalysisResponse; uses supplied per-position evaluations. |
| POST | `/analyze/game` | AnalyzeGameRequest | GameAnalysisResponse; requires client positions at runtime. |
| POST | `/analyze/fast` | AnalyzeGameRequest | GameAnalysisResponse; allows book-only preview without position evaluations. |
| POST | `/analyze/explain` | ExplainMoveRequest; request address/header used for rate limit | MoveAnalysisSchema; on-demand coaching with provider fallback. |
| POST | `/analyze/evidence/game` | AnalysisEvidenceSchema | ExplanationResponseSchema; versioned whole-game classification and explanation. |
| POST | `/analyze/evidence/move` | MoveAnalysisEvidenceRequest | MoveExplanationItemSchema; versioned single-move analysis. |
| POST | `/analyze/evidence/explain` | ExplainEvidenceRequest; request address/header used for rate limit | MoveExplanationItemSchema; versioned on-demand explanation. |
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
| AnalyzeMoveRequest | fen_before, move, use_llm, api_key, user_provider, tier, eval_before (ClientPositionEval), eval_after (ClientPositionEval) |
| AnalyzeGameRequest | pgn, use_llm, api_key, user_provider, positions (ClientPositionEval[]) |
| AnalyzeGameEvalsRequest | pgn, positions (ClientPositionEval[]) |
| ExplainMoveRequest | fen_before, move, eval_before, eval_after, best_move, pv, analysis_stage, analysis_depth, api_key, user_provider, classification_override |
| EngineCandidateLineSchema | multipv, depth, score_cp, mate_in, best_move_uci, best_move_san, pv |
| PositionEvalEvidenceSchema | score_cp, mate_in, depth, best_move_uci, best_move_san, pv, alt_lines (EngineCandidateLineSchema[]), played_line (EngineCandidateLineSchema) |
| MoveEvidenceSchema | index, turn, san, uci, fen_before, fen_after, eval_before (PositionEvalEvidenceSchema), eval_after (PositionEvalEvidenceSchema), time_spent_ms, stage, history_uci, player_rating |
| AnalysisEvidenceSchema | schema_version, client_engine, game_metadata, moves (MoveEvidenceSchema[]) |
| MoveAnalysisEvidenceRequest | schema_version, move_evidence (MoveEvidenceSchema), player_level, use_llm, api_key, user_provider |
| ExplainEvidenceRequest | schema_version, move_evidence (MoveEvidenceSchema), player_level, api_key, user_provider, classification_override |
| PositionDeltaSchema | move_uci, move_san, color, piece_moved, from_square, to_square, captured_piece, new_attackers_on_moved_piece, removed_attackers_on_moved_piece, new_pieces_attacked_by_move, removed_pieces_attacked_by_move, pieces_losing_defenders, pieces_gaining_defenders, opened_files, closed_files, opened_diagonals, closed_diagonals, mobility_delta, king_safety_delta, material_delta, pins_created, forks_created, discoveries_created, skewers_created, checks_available, moved_piece_attacked, moved_piece_attacker_value, moved_piece_defender_count_after, piece_moved_value, new_isolated_pawns, new_doubled_pawns, new_passed_pawns, castling_rights_changed, is_check, is_checkmate, is_castling, is_en_passant, is_promotion |
| ConceptMatchSchema | concept_id, confidence, evidence, disqualifiers_present |
| MoveAnalysisSchema | move_san, move_uci, classification, eval_before, eval_after, eval_delta, best_move, best_move_explanation, continuation, continuation_san, position_delta (PositionDeltaSchema), concepts_matched (ConceptMatchSchema[]), reasoning_chain, explanation, lesson, explanation_source, rate_limited, analysis_degraded, analysis_stage, analysis_depth, opening_name, opening_book_hit, book_moves, eval_source, ep_loss |
| GameAnalysisSummarySchema | total_blunders, total_mistakes, total_inaccuracies, key_moments (MoveAnalysisSchema[]), recurring_weaknesses, opening_name, opening_eco |
| GameAnalysisResponse | game_id, moves (MoveAnalysisSchema[]), summary (GameAnalysisSummarySchema), opening_name, opening_eco |
| MoveExplanationItemSchema | index, san, uci, fen_before, fen_after, classification, classification_reason, eval_before, eval_after, eval_delta, ep_loss, best_move, best_move_uci, continuation_san, position_delta (PositionDeltaSchema), concepts_matched (ConceptMatchSchema[]), reasoning_chain, explanation, lesson, explanation_source, rate_limited, llm_metadata |
| ExplanationResponseSchema | schema_version, game_id, summary (GameAnalysisSummarySchema), moves (MoveExplanationItemSchema[]), opening_name, opening_eco |
| ChessComProfileSchema | username, name, avatar, title, country, location, followers, joined, last_online, is_streamer, url |
| ChessComPlayerSchema | username, rating |
| ChessComGameSchema | uuid, url, pgn, fen, white (ChessComPlayerSchema), black (ChessComPlayerSchema), player_color, player_result, result, winner, time_control, time_class, rules, rated, opening_name, eco, end_time |
| ChessComStatsSchema | wins, losses, draws, unknown, win_rate |
| ChessComGamesResponse | username, profile (ChessComProfileSchema), games (ChessComGameSchema[]), synced_count, archived_count, cache_hit, year, month, stats (ChessComStatsSchema) |
| SyncRequest | username, limit, year, month, force_refresh |

The legacy client CP fields are White-relative; normalized internal `StockfishResult.eval` is in pawns. Legacy PV length is limited to 20 (single explain permits 50), legacy multipv to 5 and game/evals positions to 700 by schema. Versioned evidence PVs allow 30, alternative lines 5 and game moves 800. These are existing contracts; the new fixed types and bounds have not been introduced.

## Runtime flow and reuse

The present path is client evaluation normalization → position delta → classification, concept matching and refutation → causal chain → template or LLM → response. Opening recognition can bypass inference for book moves. There is no independent comprehensive evidence verifier, quiet-end timeline, ledger, formal motif registry, story type or structured output guard yet.

| Existing piece | Reuse and limits |
| --- | --- |
| position_delta | Reuse board parsing, move/capture facts and before/after geometry after checking units and legality. Its material values are centipawns; its mobility difference and tactical flags are observations, not causal proof. |
| refutation | Reuse legal replay and material bookkeeping (`_walk`, `_material`) and review `_fork_targets`. The replay silently truncates after an illegal move or eight plies. Its settled balance can retreat from a capture at the limit, and a single mating continuation cannot prove mate is forced. Fork filtering uses attack/defense counts and target values; it does not test every legal defense. |
| classifier | Reuse `expected_points`, `move_expected_points`, classification and same-root candidate score handling. `expected_points` accepts pawns and mover color, clamps non-mate cp to ±1000 and adjusts slope by rating. Default rating 1600 yields the specified logistic slope. The grade is not itself evidence of the tactical reason. |
| llm_generator | Reuse provider selection and fallback infrastructure. The present prompt consumes scores, concept tags and prose facts and returns free text; there is no story-only input or output guard. |
| opening book | Reuse local FEN lookup and sequence traversal to identify book behavior without engine or network calls. |
| position_parser | Reuse legal FEN and move parsing and notation conversion; independently validate full supplied lines. |

## Reliability findings

- `development.json` defines `develops_piece` using positive mobility change alone, with a supporting unattacked-piece rule and king disqualifier. A queen capture on e5 after 1.e4 e5 2.Qh5 Nc6 matches it; 1.e4 e5 2.Nf3 does not because the computed mobility change is negative. Neither tag is reliable proof of development.
- `extract_tactical_flags` calls any new slider attack on an enemy piece a discovery. It does not require that the target matters, that the line produces a material gain or that the defender's replies have been tested. The ordinary pawn capture b5xc4 in the audit sample also receives the discovered-attack tag, although the new attack alone cannot establish the move's tactical purpose.
- `hanging_piece` uses geometric attacks and defender counts, plus evaluation/material conditions, without SEE or full legal recapture analysis. Disqualified concepts can still be returned at low confidence. The fork and pin flags likewise do not prove a profitable tactic or test countermeasures.
- `tactical_patterns.py` uses several simplified geometric pattern predicates. The current matcher adds high confidence to a recognized pattern; the predicates must be audited against formal mating requirements before reuse as proof.
- `template_generator.py` can select the first available concept for a bad move when no negative concept exists, even when it is unrelated to the score loss. Fallback templates mention evaluation and engine recommendations; generic best-move sentences may assert a reason without verified best-line facts. `causal_chain.py` also emits evaluation prose. Neither verifies the final wording against the board.
- The existing eval adapters accept reported cp/mate and most PVs without validating every ply or mate distance. A missing evaluation becomes zero for a nonterminal position; zero then means unavailable data or equality. `refutation.py` derives concrete facts only from the legal prefix, and its wording sometimes calls the supplied single line forced or best.
- Existing Chess.com archive calls are outside the explanation pipeline, but are network calls besides the LLM providers. The new evidence pipeline must remain offline; this read-only audit leaves the existing integration intact.

### Reproducible audit observations

The following outputs were obtained from the existing `compute_position_delta` and `match_concepts` functions on legally replayed SAN positions, without engine calls:

```json
{"san":"Qxe5+","fen":"r1bqkbnr/pppp1ppp/2n5/4p2Q/4P3/8/PPPP1PPP/RNB1KBNR w KQkq - 2 3","move":"h5e5","mobility_delta":5,"material_delta":100,"discoveries":[],"concepts":["hanging_piece","material_gain","develops_with_tempo","premature_queen_movement","develops_piece"]}
{"san":"Nf3","fen":"rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2","move":"g1f3","mobility_delta":-2,"material_delta":0,"discoveries":[],"concepts":[]}
{"san":"bxc4","fen":"1r1qkbnr/p3pp1p/n2p4/1pp5/P1PPPp2/7P/1P2B2R/RNBQK1N1 b Qk - 0 10","move":"b5c4","mobility_delta":2,"material_delta":100,"discoveries":["discovered_attack"],"concepts":["hanging_piece","material_gain","discovered_attack","develops_piece","isolated_pawn"]}
```

## Engine and network audit

Execution search:

```text
rg -l -i --no-ignore 'chess\.engine|subprocess|popen|simpleengine|stockfish\.exe|lichess\.org/api|local[_ -]?engine' backend -g '*.py' -g 'Dockerfile' -g 'requirements*.txt'
[no matches; exit 1]
```

The backend Dockerfile installs only `requirements.txt` and runs Uvicorn. Dependencies are FastAPI, Uvicorn, python-chess and Pydantic. No local Stockfish binary invocation, python-chess engine adapter, engine process launch or Lichess analysis API was found.

Remaining name references (complete file-level grep output):

```text
rg -l -i --no-ignore 'stockfish|lichess|local[_ -]?engine' backend -g '*.py' -g 'Dockerfile' -g 'requirements*.txt' -g 'LICENSE*' -g 'README.md' -g 'tactics.json'
backend/explanation/llm_generator.py
backend/explanation/template_generator.py
backend/data/README.md
backend/models.py
backend/data/LICENSE-LICHESS-OPENINGS.txt
backend/knowledge/tactics.json
backend/engine/__init__.py
backend/engine/tactical_patterns.py
backend/api/routes/analyze.py
backend/inference/concept_matcher.py
backend/engine/position_parser.py
backend/inference/classifier.py
backend/engine/opening_book.py
backend/inference/causal_chain.py
```

These are client-result dataclasses/parameters, stale comments, metadata labels, an evaluation condition, imported types, and local Lichess opening data with its license. `opening_book.py` uses local `open()` and JSON parsing, not a remote API. The data also includes `lichess_openings_trie.json` and the five opening TSVs.

Outbound call-site grep identifies `llm_generator.py:150,215,315` (Anthropic/Gemini/Groq via urllib) and `integrations/chesscom.py:69,209` (published profile/archive data via urllib). An additional ignored local script, `backend/scripts/test_gemini_keys.py`, uses urllib and was not run. No network request was made to perform this audit.

## Dead or disconnected code

- `template_generator.generate_explanation` repeats the lesson adaptation and return after an unconditional return (unreachable).
- `inference/candidate_selector.py` has no production callers. Its individual candidate predicate is exercised by classifier tests; the list selector has no external caller found.
- `opening_book.lookup_opening_sequence`, `is_book_move_sequence` and `is_book_move` have no production call sites. The route imports `is_book_move_sequence` and `OpeningBookEntry` without using them. The FEN lookup and `classify_game_opening_sequence` are live.
- `level_adapter.estimate_level_from_elo` is tested but not called by the current routes; lesson adaptation is live.
- `tactical_patterns.py` imports `ConceptMatch` and `StockfishResult` without using either. The detector itself is live.
- The packaged opening data generator is deliberately offline, not dead. Public compatibility endpoints and test-only helpers are retained. No deletion is proposed in this task; absence of in-repository call sites does not exclude external callers.

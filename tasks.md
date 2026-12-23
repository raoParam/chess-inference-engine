# CHESSLYSIS — Explanation Engine Build Plan (TASKS.md)

## Mission
The backend explains a chess move in **chess terms, not engine terms**, with **verified proof**.
- The browser (Stockfish Lite WASM) sends evaluations and lines.
- The backend verifies them and builds evidence (tactics, then static principles).
- A small "dumb" LLM only phrases the evidence. It never finds reasons itself.

Pipeline:
`EvidencePack -> verify -> timeline -> ledger -> tactical motifs -> static principles -> judge (Story) -> knowledge pack + examples -> LLM (JSON) -> guard -> response`

---

## RULES FOR THE CODING AGENT (read every time)
1. Do ONLY the first task whose `Status:` is TODO. Do not start the next one.
2. No chess engine on the backend: no Stockfish, no Lichess API, no network calls except the LLM providers already in `llm_generator.py`. Allowed deps: python-chess, stdlib, what is already in `requirements.txt`. Ask before adding anything new.
3. Host is free-tier: 512 MB RAM, 0.1 vCPU. The whole evidence pipeline for one move must run in < 300 ms on a normal laptop. No heavy work at import time.
4. Never state a fact that code did not verify. Detectors return evidence or `None`. **Precision beats recall. If unsure, return None.**
5. Do not copy code from `lichess-puzzler` (AGPL). Write detectors yourself. Do not paste commentator or YouTube transcripts. All example text is original.
6. Do not touch `frontend/` unless the task is marked FRONTEND. Keep the public API backward compatible.
7. Do not commit or push. Never print or log API keys. Never commit `.env`.
8. Every task ends with: new tests passing (`python -m pytest tests -q`), `Status:` changed to DONE in this file, and a report in the format below.
9. If the spec conflicts with the real code, stop and report BLOCKED with the exact conflict. Do not redesign on your own.
10. Keep modules small and typed. Dataclasses for internal types, pydantic only at the API edge.

## REPORT FORMAT (reply with exactly this)
```
TASK: <id>
STATUS: DONE | BLOCKED
FILES: <created/changed, one per line>
TESTS: <last 10 lines of pytest output>
EVIDENCE: <2-3 real outputs (JSON) of the new code on test positions>
DEVIATIONS: <anything different from the spec and why, or "none">
QUESTIONS: <or "none">
```

---

## FIXED TYPES (use these exact names, in `backend/evidence/types.py`)
- `EvidencePack`: `fen_before`, `move_uci`, `engine`, `depth_reached`, `before_lines[<=3]`, `after_lines[<=2]`, `threat` (optional: `fen`, `line`). A line = `{cp|None, mate|None, depth, pv: [uci, ...<=12]}`. cp/mate are from White's point of view.
- `VerifiedPack`: the pack plus `played_line`, `best_line`, `reply_line`, `warnings[]`, `confidence` (0..1).
- `Ply`: `uci, san, side, piece, captured, is_check, is_mate, legal_replies, forced (bool), material_after (mover POV, pawns), fen_after`.
- `Timeline`: `plies[Ply]`, `quiet_end_index`, `material_swing` (mover POV, pawns, measured at quiet end).
- `Ledger`: static facts for one position (attackers, defenders, SEE, loose pieces, pins, king zone, pawn structure, files).
- `MotifEvidence`: `motif_id, side ("mover"|"opponent"), line ("played"|"best"|"threat"), ply_index, squares[], pieces[], roles{}, works_because[str], countermeasures[{name, available, effective (bool|None), detail}], impact{material_swing, mate_in, ep_swing}, certainty (0..1, 1.0 = geometric proof), fact (one plain sentence)`.
- `StaticFinding`: `feature_id, side, value_played, value_best, gap (0..1), phase, fact, hedge (always True)`.
- `Story`: `type ("TACTICAL"|"STATIC"|"UNEXPLAINED"|"NONE"), main, support[<=2], proof_line_san[], confidence (0..1), mover, classification, ep_loss, notes[]`.

Expected points: `EP = 1/(1+exp(-0.00368208*cp))`. Reuse the existing function in the classifier module.

---

# PHASE 0 — Foundation

## T0 — Audit and map (read-only, except one doc)
Status: DONE
Create `docs/ENGINE_MAP.md`:
- every backend module with one line of purpose, every endpoint with request/response fields;
- confirm no Stockfish / Lichess / local-engine code is left (grep) and list leftovers;
- list which existing pieces the new pipeline will reuse (position_delta, refutation, classifier, llm_generator, opening book) and which parts are unreliable (concept matcher tags like develops_piece and discovered_attack on plain captures, template wording);
- list dead code. Do NOT delete anything yet.
Acceptance: the doc exists, grep results are pasted in the report.

## T1 — Golden test set
Status: DONE
Create `tests/golden/cases.jsonl`, `tests/golden/build_cases.py`, `tests/test_golden_cases_valid.py`.
- Build positions by **playing SAN sequences with python-chess** in `build_cases.py` (never hand-type FENs, except where given below). The script writes `cases.jsonl`. Eval numbers (`cp`) are hand-chosen plausible values. PVs are hand-written, and the script asserts every PV replays legally.
- Case schema: `{id, description, fen_before, move_uci, before_lines, after_lines, threat|null, classification_expected, expect: {story_type, motif_ids[], must_mention_squares[], must_not_mention[], also_ok[] (optional)}}`. Optional motifs may fire alongside required motifs without counting as extras.
- Seed cases (at least these 10):
  1. `scholar_mate_allowed`: 1.e4 e5 2.Qh5 Nc6 3.Bc4, played ...Nf6 (g8f6), after-PV `[h5f7]` (mate in 1 against mover). Expect mate_against, f7.
  2. `legal_mate_allowed`: 1.e4 e5 2.Nf3 d6 3.Bc4 Bg4 4.Nc3 g6 5.Nxe5, played ...Bxd1 (g4d1), after-PV `[c4f7, e8e7, c3d5]`. Expect mate pattern Légal.
  3. `queen_hangs`: 1.e4 e5 2.Qh5 Nc6, played 3.Qxe5+ (h5e5), after-PV `[c6e5]`. Expect hanging_piece (queen, e5), swing about -8.
  4. `back_rank_played`: FEN `6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1`, played a1a8. Expect back_rank_mate, BEST.
  5. `smothered_played`: FEN `6rk/6pp/8/6N1/8/8/8/7K w - - 0 1`, played g5f7. Expect smothered_mate.
  6. `royal_fork_played`: FEN `4k3/8/q7/3N4/8/8/8/4K3 w - - 0 1`, played d5c7, after-PV `[e8d7, c7a6]`. Expect fork on e8 and a6.
  7. `missed_free_piece`: build a case where the best line wins an undefended piece and the played move is a quiet developing move that ignores it. Verify with python-chess asserts.
  8. `quiet_develop`: 1.e4 e5, played Nf3. Expect story NONE or STATIC and no tactical motifs.
  9. `only_move_defence`: build a case where the best move is the only one that avoids mate in 1 (big gap between line 1 and line 2).
  10. `unexplained_swing`: synthetic. Big eval drop (about -300) with a PV of quiet moves and no motif. Expect UNEXPLAINED.
- `test_golden_cases_valid.py`: every case has a legal FEN, a legal move, and legal PVs, and the schema validates.
- Also create `scripts/golden_report.py` (stub). Later tasks make it call the real pipeline and print a pass/fail table.
Acceptance: all cases valid, the user can add new lines to `cases.jsonl` by hand.

## T2 — Evidence pack and verification
Status: DONE
Create `backend/evidence/pack.py` (pydantic models at the edge, dataclasses inside) and `backend/evidence/verify.py`.
`verify_pack(pack) -> VerifiedPack` checks:
1. FEN legal, move legal in FEN.
2. Every PV replays legally. On the first illegal move: truncate there, add a warning, lower confidence.
3. First PV move of `before_lines[0]` equals the engine best move; the played line is `[move_uci] + after_lines[0].pv`.
4. Mate claim: if `mate = n`, replaying the PV must reach checkmate within `2|n|-1` plies, otherwise drop the mate claim (warning).
5. Material vs cp sanity: if the PV's material result (at its quiet end) contradicts cp by more than 3 pawns, flag `eval_conflict` and lower confidence.
6. Depth floor: `depth < MIN_DEPTH` (config, default 10) lowers confidence and adds `shallow`.
7. Bounds: max 3+2 lines, PV <= 12 plies, cp clamped.
Wire it as an optional `evidence_pack` field on the existing explain request. If absent, the old path stays unchanged.
Tests: one test per check, using golden cases.

## T3 — Timeline, material, SEE
Status: DONE
Create `backend/evidence/timeline.py`:
- `replay(fen, ucis, max_plies=12) -> Timeline` (fields above, `forced` = exactly one legal reply for the side to move).
- Material values P1 N3 B3 R5 Q9, mover POV.
- `quiet_end(timeline)`: end index = after the last capture within the line (never end mid-exchange). If no capture, end = min(2, len).
- `material_swing(fen, ucis)`.
- `see(board, square, side)`: static exchange evaluation (swap algorithm using `board.attackers`).
Tests: golden `queen_hangs` swing = -8; `legal_mate_allowed` timeline ends in mate with `forced` true on the king move; SEE on hanging vs defended pieces.

## T4 — Ledger (static facts per position)
Status: DONE
Create `backend/evidence/ledger.py`: `build_ledger(board) -> Ledger` with, per side:
- for every piece: attackers, defenders, SEE gain/loss, status (`hanging`, `loose`, `attacked_defended`, `safe`);
- absolute and relative pins (pinner, pinned, behind);
- skewer-shaped lines and x-rays (data only);
- king zone: pawn shield count, open files near the king, castling rights, king in centre flag, attackers on the zone;
- pawn structure: isolated, doubled, backward, passed, protected passed, chain bases, islands;
- open and half-open files, outposts and holes, bishop pair, good/bad bishop flag;
- development count (minor pieces off the back rank) and phase (opening/middlegame/endgame by material and move number).
Also `ledger_delta(before, after)`: what appeared and disappeared.
Tests: known positions for each field (build them with python-chess and assert).

---

# PHASE 1 — Backend tactical evaluation model

## T5 — Motif framework + batch 1
Status: DONE
Create `backend/evidence/motifs/` with `registry.py` (decorator `@motif("id")`, `run_all(verified_pack, timelines, ledgers) -> [MotifEvidence]`), `base.py`, and detectors in separate files.
Framework rules:
- Run on the **played line**, the **best line** (to catch missed tactics) and the **threat line**.
- Each detector fills `works_because` (preconditions checked on the board) and `countermeasures` with each defender option actually tested (pin: unpin, interpose, attack the pinner; fork: counter-check, move a target, defend the other; mate: block, capture, king flight).
- Test every legal reply matching each countermeasure with a one-ply static exchange or immediate mate check. Set `effective` to true if any reply avoids the loss, false if none do, or null if the result is unknown. Claim no defence only if every legal reply has been tested and is ineffective. Describe material in points and use piece names when supported.
- `impact` is computed from the timeline: material swing at quiet end, mate_in, and `ep_swing` from cp values.
Batch 1 detectors: `hanging_piece`, `bad_exchange` (SEE ends negative), `missed_capture` (best line wins material, played line doesn't), `mate_against` / `missed_mate` / `mate_played` (generic), `fork` (reuse `_fork_targets` from refutation.py if it is correct, otherwise rewrite; include royal fork, family fork), `pin` (absolute and relative, with whether it actually wins something).
Tests: each detector has positives AND negatives (a fork that wins nothing must not report as the reason; a defended piece is not hanging).

## T6 — Motif batch 2
Status: DONE
`skewer`, `discovered_attack`, `discovered_check`, `double_check`, `removal_of_defender` (undermining), `overloading`, `deflection_decoy`, `trapped_piece`, `x_ray`, `zwischenzug`, `desperado`, `perpetual_check`, `sacrifice` (type: piece / exchange / pawn, `sound` if the quiet end recovers material or mates), `promotion_threat`, `back_rank_weakness` (no luft + enemy heavy piece access).
Same framework rules. Precision first: skip a detector if you cannot define it formally. List skipped ones in DEVIATIONS.

## T7 — Mate pattern library
Status: DONE
`backend/evidence/motifs/mates.py`: when the line ends in checkmate (played, best, or allowed), name the pattern. Patterns (from the chess dictionary): back-rank, smothered, Scholar's, fool's, Légal's, Anastasia's, Arabian, Boden's, Damiano's, Dovetail, Epaulette, Hook, Opera, Swallow's Tail, Blackburne's, Vukovic, Lolli, Greco, Pillsbury's, Morphy's, Max Lange's, Kill Box, Corner, Corridor, Ladder.
- Each pattern is a formal predicate on the final position plus the mating piece and the king's escape squares (document each one in a docstring with a diagram in FEN).
- Output `works_because`: why the king has no flight square and who covers each one.
- If two patterns match, choose the more specific. If none match, the pattern is `generic_mate` (never invent a name).
- Include the sacrifice chain when it exists: sacrifice, forced reply, mate (use `forced`).
Tests: one position per implemented pattern, built from a famous short game or a FEN checked with python-chess.

---

# PHASE 2 — Backend static principle finding

## T8 — Static features
Status: DONE
`backend/evidence/static/features.py`: functions returning 0..1 per side for a board:
`development`, `center_control`, `king_safety`, `mobility`, `bishop_scope` (long diagonal open), `knight_outposts`, `rook_activity` (open file, 7th rank), `pawn_structure_health`, `space`, `piece_coordination` (loose pieces, defended pieces), `bishop_pair`.
Each function is documented with its formula and has a unit test on at least two contrasting positions.

## T9 — Static finder
Status: DONE
`backend/evidence/static/finder.py`: `find_static(verified_pack, ledgers) -> [StaticFinding]`.
- Compute features at the end of the played line and the end of the best line (quiet end), for both sides.
- `gap` = normalised difference between played and best, weighted by phase (config table: e.g. opening: development, centre, king safety weigh most; endgame: king activity, passed pawns).
- Map findings to dictionary terms where a feature has a name (isolated pawn, doubled pawns, bad bishop, outpost, open file, king in centre, luft, bishop pair, space).
- All findings carry `hedge=True`.
Tests: opening move that blocks the c-pawn with Nc3 vs Nf3; delaying castling; creating a doubled pawn.

---

# PHASE 3 — Backend final judgement

## T10 — Judge (router)
Status: DONE
`backend/evidence/judge.py`: `build_story(verified_pack) -> Story`. Config in `backend/evidence/config.py` (all thresholds in one place):
1. `TACTIC_MIN_MATERIAL = 2.0`, `TACTIC_MIN_EP = 0.10`, `STATIC_MAX_EP = 0.12`, `STATIC_MIN_GAP = 0.15`.
2. Run T5-T7 motifs. If a motif with `certainty >= 0.9` and impact above the thresholds exists, `type = TACTICAL`, pick by highest impact. Add up to 2 supporting facts.
3. Else if `|ep_swing| < STATIC_MAX_EP` and a static finding has `gap >= STATIC_MIN_GAP`: `type = STATIC`.
4. Else if `|ep_swing|` is large and nothing verified explains it: `type = UNEXPLAINED` (no invented reason).
5. Else `NONE`.
6. Works for good moves too: a BEST/GREAT/BRILLIANT move gets a positive story from motifs played by the mover (fork, sound sacrifice, mate) or static gains.
7. Also build `best_move_story` (same machinery on the best line) used for "what to play instead".
8. Add `confidence` from the pack confidence and the motif certainty.
9. Dedupe overlapping motifs on the same event (hanging_piece subsumes bad_exchange; a verified mate subsumes back_rank_weakness). For positive stories (BEST/GREAT/BRILLIANT) measure impact against the second-best line (gap), not against the eval before the move, because a best move keeps the eval.
Tests: every golden case; the report script `scripts/golden_report.py` now calls `build_story` and prints a pass/fail table by case.

---

# PHASE 4 — Evidence + knowledge to the LLM

## T11 — Knowledge pack (chess terms + style)
Status: DONE
Create under `backend/knowledge/`:
1. `chess_terms.json`: one entry per motif and static feature implemented so far: `{id, term, category, plain_meaning, why_it_works, how_to_avoid, how_to_exploit, say_it_like: [templates with {placeholders}], lesson, level_notes: {beginner, advanced}}`. All text original, plain language, no engine words.
2. `style_guide.md` (voice rules): talk to the player directly ("you" if the player's colour is known, else "White"/"Black"); stakes first ("that's a free queen"); one reason per move; show the proof line in SAN; end with one lesson sentence; tone scales with severity (excited for brilliant, firm for blunder, calm for inaccuracy); short sentences. **Banned vocabulary** (never in output): centipawn, eval, evaluation, depth, engine, PV, Stockfish, "the computer says". Exception: UNEXPLAINED stories may say "a deeper line".
3. `style_examples.json`: 30-40 original examples `{story (compact JSON), explanation {headline, because, line, lesson}}` covering each story type and classification. The user may add `docs/style_notes.md` (his own observations of commentators' style). Read it if it exists, and never copy phrases from any transcript.
4. `backend/evidence/knowledge.py`: key lookup `terms_for(story)` and `examples_for(story, k=2)` (by motif id, then story type; no embeddings).
Mark in the report which entries are drafts needing human review.

## T12 — Prompt builder, guard, fallback, cache
Status: DONE
`backend/explanation/story_prompt.py`, `guard.py`, `compose.py`:
1. Prompt = rules + `Story` facts + terms + 2 examples. Required output: JSON `{headline, because, line, lesson}`. The prompt forbids new squares, pieces or numbers, requires hedged wording for static findings, and requires the "deeper line" wording for UNEXPLAINED.
2. `guard(output, story)`: JSON schema valid; every square mentioned is in the story squares or the move squares; every piece named is in the story pieces; every material number matches the facts; no banned vocabulary; length limits. Permit one phrasing repair for format or voice failures only. Content failures immediately use the fallback.
3. `compose_from_story(story)`: deterministic fallback built from `say_it_like` templates plus the facts. It must be good enough to ship alone.
4. Cache key: `(fen_before, move_uci, story_type, motif_id, level)`.
5. Reuse the existing provider chain (user key -> Groq -> Gemini -> fallback). Cap output tokens.
Tests: a fake LLM returns (a) a good answer, (b) an answer with a wrong square, (c) one with banned words, (d) invalid JSON. Check that guard and fallback behave.

## T13 — Endpoint wiring + contract doc
Status: DONE
Wire the pipeline into /analyze/evidence/explain (the frontend already calls /analyze/evidence/*). Write adapter from_move_evidence(MoveEvidenceSchema, player_level) -> EvidencePack (alt_lines -> before_lines, played_line -> after line, history_uci kept, player_rating -> level). Keep legacy /analyze/explain calling the same pipeline. One pipeline, no third contract. Extend the schema with optional `threat` and PV up to 12. Write docs/EVIDENCE_PACK.md.

---

# PHASE 5 — Frontend + quality

## T14 — FRONTEND: send the pack and show the result
Status: DONE
FRONTEND: lib/api.ts already sends MoveEvidenceSchema. Add the threat probe (opponent-to-move search, ~300 ms) and send it. Render headline/because/line/lesson and a low-confidence note. Run tsc and build.

## T15 — Quality report
Status: DONE
- `scripts/golden_report.py`: pass/fail table per case and per motif.
- Offline validation script (optional, user supplies the Lichess puzzle CSV; CC0): `scripts/puzzle_theme_check.py` runs our detectors on puzzle solutions and prints precision/recall per theme (fork, pin, hangingPiece, backRankMate, smotheredMate...). Do not commit the CSV.
- Benchmark script: latency and peak memory for 100 packs.
- Update README: architecture section, the evidence pack contract, how to run tests, licence note (GPLv3 for python-chess and Stockfish; own detectors only).

## T16 — Stretch (do NOT start unless the user says so)
Game-level recurring patterns ("you hang pieces to forks"), "what to play instead" explanation from `best_move_story`, player-level adaptation (beginner vs advanced wording), opening/book-move stories, endgame rule detectors (opposition, rule of the square, Lucena, Philidor, wrong-colour rook pawn), confidence-based "ask for deeper search" probe round trip.

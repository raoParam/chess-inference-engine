# Chesslysis — Tactical Reasoning Audit (`1.e4 e5 2.Qh5 Nf6 3.Nc3??`)

Branch: `review/fundamental-tactics`  
Starting commit: `37de1f3` (built on `main` including `9c38d29`)

## 1. Root-Cause Trace: Where the Hanging Queen Was Lost

Position before move 3:  
`rnbqkb1r/pppp1ppp/5n2/4p2Q/4P3/8/PPPP1PPP/RNB1KBNR w KQkq - 2 3`

Played move: `3.Nc3??` (`b1c3`)  
Black's winning capture: `3...Nxh5` (`f6h5`)  
White's best move: `3.Qxe5+` (`h5e5`, escaping attack with check and winning the `e5` pawn)

Tracing through `EvidencePack → verify_pack → run_all → build_story → compare_branches → build_coaching_plan → compose_from_plan` revealed **four compounding root causes**:

### Root Cause 1 — `hanging_piece` rejected ignored preexisting threats (`backend/evidence/motifs/exchanges.py`)
```python
if target != move.to_square and see(before, target, not actor) > 0:
    continue
```
Because Black's knight on `f6` already attacked White's queen on `h5` before `3.Nc3??`, `see(before, h5, BLACK) == 9 > 0`. The detector rejected `3...Nxh5` on the assumption that a preexisting attack could not be blamed on the played move — even though ignoring an attack on your own queen and failing to move it **is** the primary blunder.

### Root Cause 2 — Tactical selector flattened material magnitude (`backend/evidence/judge.py`)
`_select()` sorted eligible motifs by `-max(abs(item.impact.material_swing) / 9, abs(impact))`. When `ep_loss` was large (e.g., `0.55–0.60`), a hanging rook (`5/9`) or minor piece (`3/9`) tied with a missed pawn capture (`1/9`). It also did not prefer direct `played`-line consequences over smaller `best`-line alternative opportunities.

### Root Cause 3 — `causal.py` ignored material magnitude and line priority (`backend/evidence/causal.py`)
`compare_branches()` and `build_coaching_plan()` ranked claims solely by `(proof_rank, mates, blocks_promotion, ply_index, -certainty)`. `claims.py` did not pass `material_swing` or `ignored_threat` into `claim.provenance`, so a `missed_capture` of a pawn (`best` line, ply 0) could tie with a `hanging_piece` loss of a queen (`played` line, ply 0).

### Root Cause 4 — Truncated root matching line could erase `after_lines[0]` reply PV (`backend/evidence/verify.py`)
When `before_lines[i]` matched the played move at higher depth with a 1-ply PV (`['b1c3']`), `verify_pack()` replaced a valid multi-move `after_lines[0]` reply PV (`['f6h5', 'g1f3']`, depth 10) and dropped `Nxh5` completely. Empty reply PVs were also not flagged explicitly.

---

## 2. Implemented Fixes

1. **Backward + forward `hanging_piece` detection** (`backend/evidence/motifs/exchanges.py`)
   - When `target != move.to_square` and `see(before, target, enemy) > 0`, still flags `hanging_piece` on `ctx.name == "played"`, `index == 0` when `see(after, target, enemy) > 0` and the best line avoids losing as much material.
   - Records `ignored_threat=True`, `preexisting_threat=True`, and `ignored_move=before.san(move)` in motif roles.
   - Explicitly skips `captured_board.is_checkmate()` so immediate checkmates (`Qxf7#`, `Rxf7#`) remain classified as checkmates rather than hanging pawns.
   - Preserves existing equal-trade rejection (`lost_val <= captured_val`) and compensation guards.

2. **Reply-PV preservation & missing-evidence warning** (`backend/evidence/verify.py`)
   - Preserves `after_lines[0].pv` as fallback `reply_line` when a higher-depth root matching line is 1-ply (keeping root-depth eval for classification while retaining the legal proof line).
   - Emits explicit `"missing_reply_pv"` warning when no reply PV exists in a non-terminal position.

3. **Material- and causality-aware hierarchy** (`backend/evidence/claims.py`, `backend/evidence/judge.py`, `backend/evidence/causal.py`)
   - Added `material_swing` and `ignored_threat` to `ChessClaim.provenance`.
   - Ranked direct `played`-line `hanging_piece` / `bad_exchange` consequences above smaller `best`-line `missed_capture` opportunities and sorted by `-abs(material_swing)`, `ply_index`, and `line != "played"`.
   - Updated `hanging_piece` headline and lesson for ignored threats:
     - Headline: `"White leaves the queen hanging"`
     - Lesson: `"Before playing a quiet or developing move, check whether your queen or another valuable piece is already under attack."`

4. **Bounded frontend Stockfish enrichment** (`frontend/lib/engine/gameAnalysis.ts`)
   - Added `hasSuspiciousMissingReply()` and `enrichAfterPosition()` inside `scanGame()` with caching, cancellation (`isStale`), a max budget of `8` targeted enrichments per game scan, and `movetimeMs` capped at `min(preset.fastMs, 600)`.
   - Only triggers when `evalAfter.pv` is empty or 1-ply while a profitable immediate capture of a minor/major piece exists and isn't reflected in the 1-ply PV.

---

## 3. Verified Screenshot Output After Fix

```text
headline: White leaves the queen hanging
because:  In the analyzed line, White's queen on h5 was already attacked by Black's knight on f6; Nc3 ignores the threat and Nxh5 wins the queen (9 points). h5 was attacked by the knight and had no defender. Better was Qxe5+: wins the pawn.
line:     Nc3 Nxh5 Nf3 Nc6 Bc4
lesson:   Before playing a quiet or developing move, check whether your queen or another valuable piece is already under attack.
```

Shallow after-PV (`depth 10`) vs truncated 1-ply root line (`depth 14`) also preserves `f6h5` (`Nxh5`) and produces `"White leaves the queen hanging"`.

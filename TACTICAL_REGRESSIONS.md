# Chesslysis — Tactical Regression Verification

Branch: `review/fundamental-tactics`  
Base: `37de1f3`

## 1. Automated Backend Tests

Command: `python -m pytest tests/test_fundamental_tactics.py -v && python -m pytest tests/ -q`

- **New deterministic regression tests (`tests/test_fundamental_tactics.py`):** **6 / 6 passed**
  1. `test_screenshot_regression_qh5_nc3_detects_hanging_queen` — **PASS**
  2. `test_shallow_after_pv_preserved_when_root_matching_line_is_one_ply` — **PASS**
  3. `test_empty_after_pv_reports_missing_reply_pv_warning` — **PASS**
  4. `test_ignored_attack_on_rook_outranks_missed_pawn_capture` — **PASS**
  5. `test_checkmate_reply_not_mislabeled_as_hanging_piece` — **PASS**
  6. `test_equal_trade_not_mislabeled_as_hanging_piece` — **PASS**
- **Full backend suite:** **457 passed, 2 skipped, 0 failed** (`21.16s`).

## 2. Frontend TypeScript & Production Build

Command: `cd frontend && npx tsc --noEmit && npm run build`

- TypeScript strict check: **PASS** (exit code `0`)
- Next.js 16 production build (Turbopack): **PASS** (`15 / 15` static pages generated)
- Covers the new bounded targeted enrichment helpers (`hasSuspiciousMissingReply`, `enrichAfterPosition`) in `frontend/lib/engine/gameAnalysis.ts`.

## 3. Non-Negotiable Screenshot Regression (`1.e4 e5 2.Qh5 Nf6 3.Nc3??`)

Verified deterministically through `verify_pack → build_story → compose_from_plan`:
- White queen on `h5` identified as hanging (`roles.hanging == "h5"`, `roles.attacker == "f6"`, `roles.ignored_threat == True`).
- `Nxh5` identified as Black's legal winning capture.
- Explains that `Nc3` ignored the existing attack on the queen.
- Does **not** select `Qxe5+` / `"Missed capture"` as the primary reason.
- Legally consistent proof line: `Nc3 Nxh5 Nf3 Nc6 Bc4`.
- Tailored lesson (no longer mentions grabbing a pawn).

## 4. Known Unexecuted Check

- **Live Playwright UI walkthrough:** Not executed in this headless CLI run. Manual/browser verification against the running frontend (`/analyse`) can be run on branch `review/fundamental-tactics` before merging.

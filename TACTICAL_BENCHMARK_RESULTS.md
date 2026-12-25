# Chesslysis — 100-Position Real-Game Benchmark Results

Data file: `TACTICAL_BENCHMARK_100.json`  
Sourcing:
- **1** pinned screenshot regression (`1.e4 e5 2.Qh5 Nf6 3.Nc3??`)
- **45** genuine positions from public Chess.com user games (`param_2904`)
- **54** genuine positions from public Chess.com titled-player games (`gothamchess`, `hikaru`)
- **Total:** `100` distinct legal positions (balanced `dev` / `holdout` split)

> **Important provenance note:** Evaluations for the 99 mined Chess.com positions use honest material-balance proxies computed directly from each real game's continuation (`eval_provenance: "material_proxy_from_actual_game_line"`), NOT full-depth browser Stockfish MultiPV outputs. As a result, cases lacking a genuine alternative `best_pv` are conservatively marked `INCONCLUSIVE` or fail EP-threshold gates rather than fabricating engine scores.

## Summary

| Metric | Count |
| --- | --- |
| Total positions | `100` |
| **PASS** | `42` |
| **FAIL** | `39` |
| **INCONCLUSIVE** | `19` |
| **False positives (equal-trade controls)** | `0 / 8` |

## Breakdown by Category

| Category | Total | PASS | FAIL | INCONCLUSIVE | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| `hanging_or_material` | 22 | 4 | 0 | 18 | Includes pinned `3.Nc3??` (`PASS`). 18 real positions marked `INCONCLUSIVE` because proxy benchmark had empty `best_pv`. |
| `mate` | 13 | 13 | 0 | 0 | 100% immediate mate detection and proof line consistency. |
| `control_or_equal` | 8 | 8 | 0 | 0 | 0 false positives — equal exchanges are never mislabeled as hanging pieces. |
| `threat_quiet` | 15 | 11 | 4 | 0 | Strong coverage on newly created attacking threats. |
| `fork` | 16 | 5 | 10 | 1 | Strict detector requires the actual line to capture one of the forked pieces with positive EP swing. |
| `pin_or_skewer` | 16 | 1 | 15 | 0 | Strict `_immobilised` + positive EP-swing gate filters out relative/soft pins when `best_pv == played_pv` in proxy evals. |
| `discovered` | 10 | 0 | 10 | 0 | Detector requires an actual winning capture of the uncovered piece within 2 plies and non-zero EP swing. |

## Confirmed Remaining Limitations (Scope Kept Elementary)

1. **Full-depth Stockfish MultiPV benchmark pass:** Re-running the 99 mined Chess.com positions through browser Stockfish 19 WASM (instead of material proxies) is needed to separate genuine missed detections from proxy `best_pv == played_pv` (`ep_swing == 0`) rejections in `fork`, `pin_or_skewer`, and `discovered`.
2. **Soft / relative pins & uncaptured forks:** Real games frequently contain geometric pins or forks where the opponent sidesteps the capture or the player misses the follow-up; the current strict detectors intentionally require concrete proof captures rather than over-claiming.
3. **Target shortfall note:** `mate` collected `13/15` and `control_or_equal` collected `8/12` within the capped game scan without fabricating any positions.

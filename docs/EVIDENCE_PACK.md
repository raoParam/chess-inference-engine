# Verified move explanation contract

POST `/analyze/evidence/explain` accepts the existing version 1.0 request with
`move_evidence`, optional `player_level`, user provider settings and
`classification_override`. The move retains its UCI, SAN, before and after
FEN, history, rating and client score data. The optional threat has the form
`{"fen":"<opponent-to-move FEN>","line":{"cp":null,"mate":1,"depth":16,"pv":["..."]}}`.
Scores and signed mate distances are from White's perspective. Principal
variations contain UCI moves. The adapter retains at most three root candidates
and two continuations after the played move, each with at most twelve plies.
Existing clients that send up to thirty plies have their lines trimmed to twelve.

The primary root line precedes the ordered alternatives. When the root's
`played_line` starts with the actual move, its remaining moves become the
played continuation. The after-position analysis supplies a continuation
when no root continuation was supplied. Rating determines coaching level
when available. History is retained for identifying book moves.

The same verification, replay, motif, positional, story and guarded composition
path handles POST `/analyze/explain`. Legacy requests can supply
`evidence_pack` directly; otherwise the legacy score and best-line fields
are adapted. A legacy request without a reply line cannot prove a refutation.

The response retains the original classification, evaluation, best move,
position facts, explanation, lesson, source and rate-limit fields. It adds
`headline`, `because`, `line` (SAN), `story_type`, `confidence` (0–1) and
`warnings` (machine-readable verification warnings). The legacy explanation
string contains the because text. The source is `llm` for guarded phrasing
or `template` for deterministic composition. Invalid roots or played moves
receive HTTP 422. Illegal continuation suffixes are truncated and reduce
confidence. A malformed or unsupported provider response immediately uses
the deterministic fallback.

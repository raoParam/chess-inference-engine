"""Benchmark Evaluator Engine.

Phase F — Chess Accuracy Benchmark
Evaluates curated chess positions through Chesslysis's inferential pipeline and
measures:
1. Classification accuracy (exact matches and confusion matrix).
2. Tactical concept precision, recall, and F1 scores.
3. Refutation correctness (blunder refutations vs positive continuations).
4. Explanation grounding (coordinate/piece grounding, template integrity).
5. False-positive rates (including False Brilliant and False Great guards).
"""

from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple, Union

import chess

from backend.api.routes.analyze import classify_client_move
from backend.evidence.judge import build_story
from backend.evidence.knowledge import finding_id
from backend.evidence.types import EvidencePack, Line
from backend.evidence.verify import verify_pack
from backend.explanation.compose import compose_from_story
from backend.explanation.guard import guard_verdict
from backend.inference.classifier import apply_miss_labels
from backend.models import MoveAnalysisSchema, StockfishResult
from benchmark.dataset import get_curated_benchmark_positions
from benchmark.schema import (
    BenchmarkPosition,
    BenchmarkResult,
    BenchmarkSummary,
    ConceptMetrics,
)


def _dict_to_stockfish_result(d: Dict[str, Any]) -> StockfishResult:
    """Converts a dictionary representation into a typed StockfishResult."""
    return StockfishResult(
        eval=float(d.get("eval", 0.0)),
        best_move=str(d.get("best_move", "")),
        pv=list(d.get("pv", [])),
        depth=int(d.get("depth", 15)),
        mate_in=d.get("mate_in"),
        alt_evals=[float(x) for x in d.get("alt_evals", [])],
    )


def _evidence_line(result: StockfishResult, board: chess.Board) -> Line:
    """Translate the archived benchmark's SAN or UCI lines to the evidence contract."""
    position = board.copy(stack=False)
    pv = []
    for token in (result.pv or ([result.best_move] if result.best_move else []))[:12]:
        try:
            move = position.parse_san(token)
        except ValueError:
            break
        if move not in position.legal_moves:
            break
        pv.append(move.uci())
        position.push(move)
    return Line(round(result.eval * 100), result.mate_in, result.depth, pv)


def evaluate_position(pos: BenchmarkPosition) -> BenchmarkResult:
    """Evaluates a single benchmark position through the actual inferential pipeline."""
    sf_before = _dict_to_stockfish_result(pos.stockfish_before)
    sf_after = _dict_to_stockfish_result(pos.stockfish_after)

    error_message: Optional[str] = None
    res: Optional[MoveAnalysisSchema] = None

    try:
        if pos.setup_moves:
            executed_moves: List[MoveAnalysisSchema] = []
            for sm in pos.setup_moves:
                m_res = classify_client_move(
                    fen_before=sm["fen"],
                    move_input=sm["move"],
                    sf_before=_dict_to_stockfish_result(sm["sf_before"]),
                    sf_after=_dict_to_stockfish_result(sm["sf_after"]),
                )
                executed_moves.append(m_res)

            curr_res = classify_client_move(
                fen_before=pos.fen_before,
                move_input=pos.move,
                sf_before=sf_before,
                sf_after=sf_after,
            )
            executed_moves.append(curr_res)
            labeled_moves = apply_miss_labels(executed_moves)
            res = labeled_moves[-1]
        else:
            res = classify_client_move(
                fen_before=pos.fen_before,
                move_input=pos.move,
                sf_before=sf_before,
                sf_after=sf_after,
                opening_book_hit=pos.opening_book_hit,
                opening_name=pos.opening_name,
            )
        board = chess.Board(pos.fen_before)
        after = board.copy(stack=False)
        after.push_uci(res.move_uci)
        pack = EvidencePack(board.fen(), res.move_uci, "fixture", sf_before.depth,
                            [_evidence_line(sf_before, board)], [_evidence_line(sf_after, after)])
        story = build_story(verify_pack(pack), res.classification)
        draft = compose_from_story(story)
        findings = [item for item in [story.main, *story.support] if item]
    except Exception as exc:
        error_message = str(exc)
        return BenchmarkResult(
            position_id=pos.id,
            name=pos.name,
            category=pos.category,
            move_san="",
            move_uci=pos.move,
            classification_actual="ERROR",
            classification_expected=pos.expected_classification,
            classification_passed=False,
            concepts_actual=[],
            concepts_expected=pos.expected_concepts,
            concepts_forbidden=pos.forbidden_concepts,
            concepts_passed=False,
            refutation_passed=False,
            refutation_details=f"Pipeline exception: {exc}",
            grounding_passed=False,
            grounding_details=f"Pipeline exception: {exc}",
            is_false_brilliant=False,
            is_false_great=False,
            explanation="",
            reasoning_chain=[],
            error_message=error_message,
        )

    # 1. Classification check
    expected = (
        [pos.expected_classification]
        if isinstance(pos.expected_classification, str)
        else list(pos.expected_classification)
    )
    classification_passed = res.classification in expected

    # False Brilliant / False Great guards
    is_false_brilliant = (res.classification == "BRILLIANT") and ("BRILLIANT" not in expected)
    is_false_great = (res.classification == "GREAT") and ("GREAT" not in expected)

    # 2. Concept check
    actual_concepts = [finding_id(item) for item in findings]
    high_med_concepts = actual_concepts
    missing_expected = [c for c in pos.expected_concepts if c not in actual_concepts]
    matched_forbidden = [c for c in pos.forbidden_concepts if c in high_med_concepts]
    concepts_passed = (len(missing_expected) == 0) and (len(matched_forbidden) == 0)

    # 3. Refutation check
    ref_exp = pos.refutation_expectations
    refutation_passed = True
    refutation_reasons: List[str] = []

    reasoning = [item.fact for item in findings]
    combined_text = " ".join([*reasoning, draft["because"], draft["line"]])
    combined_lower = combined_text.lower()

    if ref_exp.get("should_have_refutation"):
        # For blunders/mistakes, causal refutation or opponent reply must be identified
        has_opponent_threat = (
            "opponent" in combined_lower
            or "reply" in combined_lower
            or "capture" in combined_lower
            or "loss" in combined_lower
            or "threat" in combined_lower
            or "checkmate" in combined_lower
        )
        if not has_opponent_threat:
            refutation_passed = False
            refutation_reasons.append("Missing opponent refutation threat in explanation/reasoning chain")

        expected_reply = ref_exp.get("expected_reply_san")
        if expected_reply and expected_reply.lower() not in combined_lower:
            refutation_passed = False
            refutation_reasons.append(f"Expected opponent reply '{expected_reply}' not found in refutation text")

    if ref_exp.get("must_not_have_refutation") or ref_exp.get("is_positive"):
        # Positive moves should not falsely accuse the player of blundering
        if "blunder" in combined_lower and res.classification in ("BEST", "GREAT", "BRILLIANT", "GOOD"):
            refutation_passed = False
            refutation_reasons.append("False blunder refutation triggered on positive move")

    refutation_details = "; ".join(refutation_reasons) if refutation_reasons else "Refutation expectations verified"

    # 4. Explanation Grounding check
    grounding_passed, verdict = guard_verdict(draft, story, check_copy=False)
    grounding_reasons: List[str] = [] if grounding_passed else [verdict]

    # Check template variable unmapped artifacts ('?')
    if "?" in draft["because"]:
        grounding_passed = False
        grounding_reasons.append("Detected unpopulated placeholder '?' in explanation text")

    # Check forbidden technical jargon
    if "centipawn" in combined_lower or "cp" in combined_lower.split():
        grounding_passed = False
        grounding_reasons.append("Raw engine centipawn jargon present in user-facing explanation")

    # Check required tokens
    required_tokens = pos.grounding_expectations.get("required_tokens", [])
    for tok in required_tokens:
        if tok.lower() not in combined_lower:
            grounding_passed = False
            grounding_reasons.append(f"Required grounding token '{tok}' missing from explanation")

    grounding_details = "; ".join(grounding_reasons) if grounding_reasons else "Grounding expectations verified"

    return BenchmarkResult(
        position_id=pos.id,
        name=pos.name,
        category=pos.category,
        move_san=res.move_san,
        move_uci=res.move_uci,
        classification_actual=res.classification,
        classification_expected=pos.expected_classification,
        classification_passed=classification_passed,
        concepts_actual=actual_concepts,
        concepts_expected=pos.expected_concepts,
        concepts_forbidden=pos.forbidden_concepts,
        concepts_passed=concepts_passed,
        refutation_passed=refutation_passed,
        refutation_details=refutation_details,
        grounding_passed=grounding_passed,
        grounding_details=grounding_details,
        is_false_brilliant=is_false_brilliant,
        is_false_great=is_false_great,
        explanation=draft["because"],
        reasoning_chain=reasoning,
        error_message=None,
    )


def evaluate_suite(
    positions: Optional[List[BenchmarkPosition]] = None,
) -> Tuple[BenchmarkSummary, List[BenchmarkResult]]:
    """Runs the full curated benchmark suite and computes aggregate metrics."""
    if positions is None:
        positions = get_curated_benchmark_positions()

    results: List[BenchmarkResult] = [evaluate_position(pos) for pos in positions]

    total = len(results)
    passed_all_count = sum(1 for r in results if r.passed_all)

    # 1. Classification Accuracy
    correct_classifications = sum(1 for r in results if r.classification_passed)
    classification_acc = (correct_classifications / total) * 100.0 if total > 0 else 0.0

    class_counts: Dict[str, int] = defaultdict(int)
    confusion_matrix: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in results:
        class_counts[r.classification_actual] += 1
        expected_str = r.classification_expected[0] if isinstance(r.classification_expected, list) else r.classification_expected
        confusion_matrix[expected_str][r.classification_actual] += 1

    # Category-level accuracy
    cat_totals: Dict[str, int] = defaultdict(int)
    cat_correct: Dict[str, int] = defaultdict(int)
    for r in results:
        cat_totals[r.category] += 1
        if r.classification_passed and r.concepts_passed:
            cat_correct[r.category] += 1

    category_accuracy = {
        cat: (cat_correct[cat] / cat_totals[cat]) * 100.0
        for cat in cat_totals
    }

    # 2. Concept Precision & Recall
    all_evaluated_concepts = set()
    for pos in positions:
        all_evaluated_concepts.update(pos.expected_concepts)
        all_evaluated_concepts.update(pos.forbidden_concepts)
    for r in results:
        all_evaluated_concepts.update(r.concepts_actual)

    concept_stats: Dict[str, Dict[str, int]] = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0, "tn": 0})

    for r in results:
        actual_set = set(r.concepts_actual)
        expected_set = set(r.concepts_expected)
        forbidden_set = set(r.concepts_forbidden)

        for cid in all_evaluated_concepts:
            if cid in expected_set:
                if cid in actual_set:
                    concept_stats[cid]["tp"] += 1
                else:
                    concept_stats[cid]["fn"] += 1
            elif cid in forbidden_set:
                if cid in actual_set:
                    concept_stats[cid]["fp"] += 1
                else:
                    concept_stats[cid]["tn"] += 1
            else:
                if cid in actual_set:
                    # Unspecified concept matched
                    concept_stats[cid]["fp"] += 1
                else:
                    concept_stats[cid]["tn"] += 1

    concept_breakdown: Dict[str, ConceptMetrics] = {}
    macro_p_sum = 0.0
    macro_r_sum = 0.0
    macro_count = 0

    micro_tp = sum(s["tp"] for s in concept_stats.values())
    micro_fp = sum(s["fp"] for s in concept_stats.values())
    micro_fn = sum(s["fn"] for s in concept_stats.values())
    micro_tn = sum(s["tn"] for s in concept_stats.values())

    for cid, s in sorted(concept_stats.items()):
        tp = s["tp"]
        fp = s["fp"]
        fn = s["fn"]
        tn = s["tn"]

        prec = (tp / (tp + fp)) * 100.0 if (tp + fp) > 0 else 100.0 if tp == 0 and fp == 0 else 0.0
        rec = (tp / (tp + fn)) * 100.0 if (tp + fn) > 0 else 100.0 if tp == 0 and fn == 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0

        concept_breakdown[cid] = ConceptMetrics(
            concept_id=cid,
            tp=tp,
            fp=fp,
            fn=fn,
            tn=tn,
            precision=round(prec, 1),
            recall=round(rec, 1),
            f1=round(f1, 1),
        )

        if (tp + fn) > 0 or (tp + fp) > 0:
            macro_p_sum += prec
            macro_r_sum += rec
            macro_count += 1

    macro_precision = macro_p_sum / macro_count if macro_count > 0 else 0.0
    macro_recall = macro_r_sum / macro_count if macro_count > 0 else 0.0
    macro_f1 = (2 * macro_precision * macro_recall / (macro_precision + macro_recall)) if (macro_precision + macro_recall) > 0 else 0.0

    micro_precision = (micro_tp / (micro_tp + micro_fp)) * 100.0 if (micro_tp + micro_fp) > 0 else 0.0
    micro_recall = (micro_tp / (micro_tp + micro_fn)) * 100.0 if (micro_tp + micro_fn) > 0 else 0.0
    micro_f1 = (2 * micro_precision * micro_recall / (micro_precision + micro_recall)) if (micro_precision + micro_recall) > 0 else 0.0

    # 3. Refutation Correctness Rate
    ref_correct = sum(1 for r in results if r.refutation_passed)
    ref_rate = (ref_correct / total) * 100.0 if total > 0 else 0.0

    # 4. Explanation Grounding Rate
    ground_correct = sum(1 for r in results if r.grounding_passed)
    ground_rate = (ground_correct / total) * 100.0 if total > 0 else 0.0

    # 5. False Positive Rates
    overall_fpr = (micro_fp / (micro_fp + micro_tn)) * 100.0 if (micro_fp + micro_tn) > 0 else 0.0
    false_brilliant_count = sum(1 for r in results if r.is_false_brilliant)
    false_great_count = sum(1 for r in results if r.is_false_great)

    # Failing cases
    failing_cases = []
    for r in results:
        if not r.passed_all:
            failures = []
            if not r.classification_passed:
                failures.append(f"Classification mismatch: got {r.classification_actual}, expected {r.classification_expected}")
            if not r.concepts_passed:
                missing = [c for c in r.concepts_expected if c not in r.concepts_actual]
                extra = [c for c in r.concepts_forbidden if c in r.concepts_actual]
                if missing:
                    failures.append(f"Missing expected concepts: {missing}")
                if extra:
                    failures.append(f"Matched forbidden concepts: {extra}")
            if not r.refutation_passed:
                failures.append(f"Refutation failure: {r.refutation_details}")
            if not r.grounding_passed:
                failures.append(f"Grounding failure: {r.grounding_details}")
            if r.is_false_brilliant:
                failures.append("False Brilliant classification")
            if r.is_false_great:
                failures.append("False Great classification")
            if r.error_message:
                failures.append(f"Runtime error: {r.error_message}")

            failing_cases.append({
                "id": r.position_id,
                "name": r.name,
                "category": r.category,
                "actual_classification": r.classification_actual,
                "expected_classification": r.classification_expected,
                "failures": failures,
            })

    # Prioritized corrections
    prioritized_corrections = []
    if any("smothered_mate" in r.concepts_actual and "smothered_mate" in r.concepts_forbidden for r in results):
        prioritized_corrections.append({
            "priority": "HIGH",
            "module": "backend/evidence/motifs/mates.py",
            "issue": "False smothered_mate triggered on non-mating knight checks.",
            "recommendation": "Require checkmate or pattern verification before asserting smothered_mate.",
        })
    if any("back_rank_mate" in r.concepts_actual and "back_rank_mate" in r.concepts_forbidden for r in results):
        prioritized_corrections.append({
            "priority": "HIGH",
            "module": "backend/evidence/motifs/mates.py",
            "issue": "False back_rank_mate triggered on non-mating checks.",
            "recommendation": "Require verified back-rank corridor checkmate.",
        })
    if false_brilliant_count > 0:
        prioritized_corrections.append({
            "priority": "CRITICAL",
            "module": "backend/inference/classifier.py",
            "issue": "False Brilliant moves classified without sound sacrifice evidence.",
            "recommendation": "Tighten net sacrifice threshold and opponent refutation settling.",
        })
    if false_great_count > 0:
        prioritized_corrections.append({
            "priority": "MEDIUM",
            "module": "backend/inference/classifier.py",
            "issue": "Forced single-legal moves or multi-best candidate moves receiving GREAT.",
            "recommendation": "Enforce legal_moves_count > 1 and candidate evaluation gap >= 0.15 EP.",
        })

    summary = BenchmarkSummary(
        total_positions=total,
        passed_all=passed_all_count,
        classification_accuracy=round(classification_acc, 1),
        classification_counts=dict(class_counts),
        confusion_matrix={k: dict(v) for k, v in confusion_matrix.items()},
        category_accuracy={k: round(v, 1) for k, v in category_accuracy.items()},
        concept_macro_precision=round(macro_precision, 1),
        concept_macro_recall=round(macro_recall, 1),
        concept_macro_f1=round(macro_f1, 1),
        concept_micro_precision=round(micro_precision, 1),
        concept_micro_recall=round(micro_recall, 1),
        concept_micro_f1=round(micro_f1, 1),
        concept_breakdown=concept_breakdown,
        refutation_correctness_rate=round(ref_rate, 1),
        explanation_grounding_rate=round(ground_rate, 1),
        overall_false_positive_rate=round(overall_fpr, 1),
        false_brilliant_count=false_brilliant_count,
        false_great_count=false_great_count,
        failing_cases=failing_cases,
        prioritized_corrections=prioritized_corrections,
    )

    return summary, results

"""CLI Benchmark Runner.

Phase F — Chess Accuracy Benchmark
Usage:
    python -m benchmark.run_benchmark [--output path/to/report.md]
"""

import argparse
import json
import os
import sys

# Ensure root directory is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from benchmark.evaluator import evaluate_suite
from benchmark.reporter import generate_markdown_report, print_terminal_summary


def main():
    parser = argparse.ArgumentParser(description="Run Chesslysis Accuracy Benchmark")
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Optional path to output the markdown report",
    )
    parser.add_argument(
        "--json",
        type=str,
        default=None,
        help="Optional path to output raw JSON results",
    )
    args = parser.parse_args()

    print("Running Chesslysis Accuracy Benchmark across 50 curated positions...")
    summary, results = evaluate_suite()
    print_terminal_summary(summary)

    md_report = generate_markdown_report(summary, results)

    if args.output:
        out_dir = os.path.dirname(os.path.abspath(args.output))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(md_report)
        print(f"Markdown report written to: {args.output}")

    if args.json:
        out_dir = os.path.dirname(os.path.abspath(args.json))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        data = {
            "summary": {
                "total_positions": summary.total_positions,
                "passed_all": summary.passed_all,
                "classification_accuracy": summary.classification_accuracy,
                "concept_macro_f1": summary.concept_macro_f1,
                "concept_macro_precision": summary.concept_macro_precision,
                "concept_macro_recall": summary.concept_macro_recall,
                "refutation_correctness_rate": summary.refutation_correctness_rate,
                "explanation_grounding_rate": summary.explanation_grounding_rate,
                "overall_false_positive_rate": summary.overall_false_positive_rate,
                "false_brilliant_count": summary.false_brilliant_count,
                "false_great_count": summary.false_great_count,
                "failing_cases_count": len(summary.failing_cases),
            },
            "failing_cases": summary.failing_cases,
            "prioritized_corrections": summary.prioritized_corrections,
        }
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        print(f"JSON results written to: {args.json}")


if __name__ == "__main__":
    main()

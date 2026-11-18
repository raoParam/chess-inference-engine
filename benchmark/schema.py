"""Data models and schemas for the Chess Accuracy Benchmark Suite."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union


@dataclass
class BenchmarkPosition:
    """Represents a curated benchmark test position."""
    id: str
    name: str
    category: str
    fen_before: str
    move: str
    stockfish_before: Dict[str, Any]
    stockfish_after: Dict[str, Any]
    expected_classification: Union[str, List[str]]
    expected_concepts: List[str] = field(default_factory=list)
    forbidden_concepts: List[str] = field(default_factory=list)
    refutation_expectations: Dict[str, Any] = field(default_factory=dict)
    grounding_expectations: Dict[str, Any] = field(default_factory=dict)
    notes: str = ""
    opening_book_hit: bool = False
    opening_name: Optional[str] = None
    setup_moves: Optional[List[Dict[str, Any]]] = None


@dataclass
class ConceptMetrics:
    """Performance metrics for an individual chess concept."""
    concept_id: str
    tp: int = 0
    fp: int = 0
    fn: int = 0
    tn: int = 0
    precision: float = 0.0
    recall: float = 0.0
    f1: float = 0.0


@dataclass
class BenchmarkResult:
    """Individual test evaluation result for a single position."""
    position_id: str
    name: str
    category: str
    move_san: str
    move_uci: str
    classification_actual: str
    classification_expected: Union[str, List[str]]
    classification_passed: bool
    concepts_actual: List[str]
    concepts_expected: List[str]
    concepts_forbidden: List[str]
    concepts_passed: bool
    refutation_passed: bool
    refutation_details: str
    grounding_passed: bool
    grounding_details: str
    is_false_brilliant: bool
    is_false_great: bool
    explanation: str
    reasoning_chain: List[str]
    error_message: Optional[str] = None

    @property
    def passed_all(self) -> bool:
        return (
            self.classification_passed
            and self.concepts_passed
            and self.refutation_passed
            and self.grounding_passed
            and not self.is_false_brilliant
            and not self.is_false_great
            and self.error_message is None
        )


@dataclass
class BenchmarkSummary:
    """Aggregated benchmark metrics across the test suite."""
    total_positions: int = 0
    passed_all: int = 0
    classification_accuracy: float = 0.0
    classification_counts: Dict[str, int] = field(default_factory=dict)
    confusion_matrix: Dict[str, Dict[str, int]] = field(default_factory=dict)
    category_accuracy: Dict[str, float] = field(default_factory=dict)
    concept_macro_precision: float = 0.0
    concept_macro_recall: float = 0.0
    concept_macro_f1: float = 0.0
    concept_micro_precision: float = 0.0
    concept_micro_recall: float = 0.0
    concept_micro_f1: float = 0.0
    concept_breakdown: Dict[str, ConceptMetrics] = field(default_factory=dict)
    refutation_correctness_rate: float = 0.0
    explanation_grounding_rate: float = 0.0
    overall_false_positive_rate: float = 0.0
    false_brilliant_count: int = 0
    false_great_count: int = 0
    failing_cases: List[Dict[str, Any]] = field(default_factory=list)
    prioritized_corrections: List[Dict[str, Any]] = field(default_factory=list)

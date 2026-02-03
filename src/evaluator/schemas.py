"""
Pydantic schemas for evaluation data structures.
"""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class RelevanceScore(int, Enum):
    """Relevance score scale for LLM judge."""

    NOT_RELEVANT = 1
    SLIGHTLY_RELEVANT = 2
    MODERATELY_RELEVANT = 3
    HIGHLY_RELEVANT = 4
    PERFECTLY_RELEVANT = 5


class ResultEvaluation(BaseModel):
    """Evaluation of a single search result."""

    url: str
    title: str
    relevance_score: int = Field(ge=1, le=5)
    reasoning: str
    is_expected_domain: bool = False
    position: int = Field(ge=0)


class QueryEvaluation(BaseModel):
    """Evaluation of all results for a single query."""

    query_id: str
    query: str
    category: str
    provider: str
    result_evaluations: list[ResultEvaluation]
    mean_relevance: float = Field(ge=1.0, le=5.0)
    top_3_precision: float = Field(ge=0.0, le=1.0)
    latency_ms: float
    num_results: int
    timestamp: datetime
    error: str | None = None

    @property
    def success(self) -> bool:
        """Check if evaluation was successful."""
        return self.error is None and self.num_results > 0


class CategoryMetrics(BaseModel):
    """Aggregated metrics for a category."""

    category: str
    provider: str
    num_queries: int
    mean_relevance: float
    std_relevance: float
    mean_top_3_precision: float
    mean_latency_ms: float
    success_rate: float
    timestamp: datetime


class ProviderMetrics(BaseModel):
    """Overall metrics for a search provider."""

    provider: str
    overall_relevance: float
    overall_top_3_precision: float
    mean_latency_ms: float
    category_scores: dict[str, float]
    num_queries_evaluated: int
    success_rate: float
    timestamp: datetime


class ComparisonResult(BaseModel):
    """Head-to-head comparison between providers."""

    query_id: str
    query: str
    category: str
    provider_a: str
    provider_b: str
    score_a: float
    score_b: float
    winner: str  # "provider_a", "provider_b", or "tie"
    margin: float


class EvaluationRun(BaseModel):
    """A complete evaluation run."""

    run_id: str
    started_at: datetime
    completed_at: datetime | None = None
    providers: list[str]
    categories: list[str]
    queries_per_category: int
    total_queries: int
    query_evaluations: list[QueryEvaluation] = []
    provider_metrics: dict[str, ProviderMetrics] = {}
    category_metrics: list[CategoryMetrics] = []
    comparisons: list[ComparisonResult] = []
    config: dict[str, Any] = {}

    @property
    def duration_seconds(self) -> float | None:
        """Calculate run duration in seconds."""
        if self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None


class RegressionAlert(BaseModel):
    """Alert for detected quality regression."""

    alert_id: str
    alert_type: str  # "score_drop", "win_rate_drop", "error_rate_spike"
    provider: str
    category: str | None
    current_value: float
    baseline_value: float
    change_percent: float
    threshold_percent: float
    message: str
    timestamp: datetime
    run_id: str

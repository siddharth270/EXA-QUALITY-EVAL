"""Tests for evaluator module."""

from datetime import datetime

import pytest

from src.evaluator import (
    CategoryMetrics,
    ProviderMetrics,
    QueryEvaluation,
    ResultEvaluation,
    compute_category_metrics,
    compute_comparisons,
    compute_provider_metrics,
    compute_win_rate,
)


@pytest.fixture
def sample_evaluations():
    """Create sample query evaluations for testing."""
    evaluations = []

    # Exa evaluations
    for i in range(5):
        evaluations.append(
            QueryEvaluation(
                query_id=f"q_{i}_exa",
                query=f"test query {i}",
                category="company_search",
                provider="exa",
                result_evaluations=[
                    ResultEvaluation(
                        url=f"https://example{j}.com",
                        title=f"Result {j}",
                        relevance_score=4,
                        reasoning="Good result",
                        position=j,
                    )
                    for j in range(5)
                ],
                mean_relevance=4.0,
                top_3_precision=0.8,
                latency_ms=100.0,
                num_results=5,
                timestamp=datetime.utcnow(),
            )
        )

    # Brave evaluations (slightly worse)
    for i in range(5):
        evaluations.append(
            QueryEvaluation(
                query_id=f"q_{i}_brave",
                query=f"test query {i}",
                category="company_search",
                provider="brave",
                result_evaluations=[
                    ResultEvaluation(
                        url=f"https://example{j}.com",
                        title=f"Result {j}",
                        relevance_score=3,
                        reasoning="OK result",
                        position=j,
                    )
                    for j in range(5)
                ],
                mean_relevance=3.0,
                top_3_precision=0.6,
                latency_ms=150.0,
                num_results=5,
                timestamp=datetime.utcnow(),
            )
        )

    return evaluations


class TestQueryEvaluation:
    """Tests for QueryEvaluation schema."""

    def test_success_property(self):
        """Test success property."""
        eval_success = QueryEvaluation(
            query_id="test",
            query="test query",
            category="company_search",
            provider="exa",
            result_evaluations=[],
            mean_relevance=4.0,
            top_3_precision=0.8,
            latency_ms=100.0,
            num_results=5,
            timestamp=datetime.utcnow(),
        )
        assert eval_success.success is True

        eval_error = QueryEvaluation(
            query_id="test",
            query="test query",
            category="company_search",
            provider="exa",
            result_evaluations=[],
            mean_relevance=0.0,
            top_3_precision=0.0,
            latency_ms=100.0,
            num_results=0,
            timestamp=datetime.utcnow(),
            error="API error",
        )
        assert eval_error.success is False


class TestCategoryMetrics:
    """Tests for category metrics computation."""

    def test_compute_category_metrics(self, sample_evaluations):
        """Test computing category metrics."""
        metrics = compute_category_metrics(
            evaluations=sample_evaluations,
            category="company_search",
            provider="exa",
        )

        assert metrics.category == "company_search"
        assert metrics.provider == "exa"
        assert metrics.num_queries == 5
        assert metrics.mean_relevance == 4.0
        assert metrics.mean_top_3_precision == 0.8
        assert metrics.success_rate == 1.0

    def test_empty_category(self, sample_evaluations):
        """Test metrics for category with no evaluations."""
        metrics = compute_category_metrics(
            evaluations=sample_evaluations,
            category="nonexistent",
            provider="exa",
        )

        assert metrics.num_queries == 0
        assert metrics.mean_relevance == 0.0


class TestProviderMetrics:
    """Tests for provider metrics computation."""

    def test_compute_provider_metrics(self, sample_evaluations):
        """Test computing provider metrics."""
        metrics = compute_provider_metrics(
            evaluations=sample_evaluations,
            provider="exa",
        )

        assert metrics.provider == "exa"
        assert metrics.overall_relevance == 4.0
        assert metrics.overall_top_3_precision == 0.8
        assert metrics.mean_latency_ms == 100.0
        assert metrics.success_rate == 1.0

    def test_category_scores(self, sample_evaluations):
        """Test that category scores are computed."""
        metrics = compute_provider_metrics(
            evaluations=sample_evaluations,
            provider="exa",
        )

        assert "company_search" in metrics.category_scores
        assert metrics.category_scores["company_search"] == 4.0


class TestComparisons:
    """Tests for head-to-head comparisons."""

    def test_compute_comparisons(self, sample_evaluations):
        """Test computing comparisons."""
        # Need to make query_ids match for comparison
        for i, e in enumerate(sample_evaluations):
            if e.provider == "exa":
                sample_evaluations[i].query_id = f"q_{i}"
            else:
                sample_evaluations[i].query_id = f"q_{i - 5}"

        comparisons = compute_comparisons(
            evaluations=sample_evaluations,
            provider_a="exa",
            provider_b="brave",
        )

        assert len(comparisons) == 5
        # Exa should win all comparisons (4.0 > 3.0)
        assert all(c.winner == "exa" for c in comparisons)

    def test_win_rate(self, sample_evaluations):
        """Test win rate computation."""
        # Set up matching query IDs
        for i in range(5):
            sample_evaluations[i].query_id = f"q_{i}"
            sample_evaluations[i + 5].query_id = f"q_{i}"

        comparisons = compute_comparisons(
            evaluations=sample_evaluations,
            provider_a="exa",
            provider_b="brave",
        )

        win_rate = compute_win_rate(comparisons, "exa")

        assert win_rate["wins"] == 5
        assert win_rate["losses"] == 0
        assert win_rate["ties"] == 0
        assert win_rate["win_rate"] == 1.0

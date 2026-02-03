"""
Metrics computation for search quality evaluation.
"""

import statistics
from collections import defaultdict
from datetime import datetime

from .schemas import (
    CategoryMetrics,
    ComparisonResult,
    ProviderMetrics,
    QueryEvaluation,
)


def compute_category_metrics(
    evaluations: list[QueryEvaluation],
    category: str,
    provider: str,
) -> CategoryMetrics:
    """
    Compute aggregated metrics for a category.

    Args:
        evaluations: List of query evaluations
        category: Category name
        provider: Provider name

    Returns:
        CategoryMetrics with aggregated scores
    """
    # Filter evaluations for this category and provider
    filtered = [
        e for e in evaluations if e.category == category and e.provider == provider
    ]

    if not filtered:
        return CategoryMetrics(
            category=category,
            provider=provider,
            num_queries=0,
            mean_relevance=0.0,
            std_relevance=0.0,
            mean_top_3_precision=0.0,
            mean_latency_ms=0.0,
            success_rate=0.0,
            timestamp=datetime.utcnow(),
        )

    # Calculate metrics
    relevance_scores = [e.mean_relevance for e in filtered if e.success]
    top_3_precisions = [e.top_3_precision for e in filtered if e.success]
    latencies = [e.latency_ms for e in filtered]
    successes = sum(1 for e in filtered if e.success)

    mean_relevance = statistics.mean(relevance_scores) if relevance_scores else 0.0
    std_relevance = statistics.stdev(relevance_scores) if len(relevance_scores) > 1 else 0.0

    return CategoryMetrics(
        category=category,
        provider=provider,
        num_queries=len(filtered),
        mean_relevance=mean_relevance,
        std_relevance=std_relevance,
        mean_top_3_precision=statistics.mean(top_3_precisions) if top_3_precisions else 0.0,
        mean_latency_ms=statistics.mean(latencies) if latencies else 0.0,
        success_rate=successes / len(filtered) if filtered else 0.0,
        timestamp=datetime.utcnow(),
    )


def compute_provider_metrics(
    evaluations: list[QueryEvaluation],
    provider: str,
) -> ProviderMetrics:
    """
    Compute overall metrics for a provider.

    Args:
        evaluations: List of query evaluations
        provider: Provider name

    Returns:
        ProviderMetrics with overall scores
    """
    # Filter evaluations for this provider
    filtered = [e for e in evaluations if e.provider == provider]

    if not filtered:
        return ProviderMetrics(
            provider=provider,
            overall_relevance=0.0,
            overall_top_3_precision=0.0,
            mean_latency_ms=0.0,
            category_scores={},
            num_queries_evaluated=0,
            success_rate=0.0,
            timestamp=datetime.utcnow(),
        )

    # Calculate overall metrics
    successful = [e for e in filtered if e.success]
    relevance_scores = [e.mean_relevance for e in successful]
    top_3_precisions = [e.top_3_precision for e in successful]
    latencies = [e.latency_ms for e in filtered]

    # Calculate per-category scores
    categories = set(e.category for e in filtered)
    category_scores = {}
    for category in categories:
        cat_evals = [e for e in successful if e.category == category]
        if cat_evals:
            category_scores[category] = statistics.mean(
                e.mean_relevance for e in cat_evals
            )

    return ProviderMetrics(
        provider=provider,
        overall_relevance=statistics.mean(relevance_scores) if relevance_scores else 0.0,
        overall_top_3_precision=statistics.mean(top_3_precisions) if top_3_precisions else 0.0,
        mean_latency_ms=statistics.mean(latencies) if latencies else 0.0,
        category_scores=category_scores,
        num_queries_evaluated=len(filtered),
        success_rate=len(successful) / len(filtered) if filtered else 0.0,
        timestamp=datetime.utcnow(),
    )


def compute_comparisons(
    evaluations: list[QueryEvaluation],
    provider_a: str,
    provider_b: str,
) -> list[ComparisonResult]:
    """
    Compute head-to-head comparisons between two providers.

    Args:
        evaluations: List of query evaluations
        provider_a: First provider name
        provider_b: Second provider name

    Returns:
        List of ComparisonResult for each query
    """
    # Group evaluations by query_id
    by_query: dict[str, dict[str, QueryEvaluation]] = defaultdict(dict)
    for e in evaluations:
        if e.provider in (provider_a, provider_b):
            by_query[e.query_id][e.provider] = e

    comparisons = []
    for query_id, provider_evals in by_query.items():
        if provider_a not in provider_evals or provider_b not in provider_evals:
            continue

        eval_a = provider_evals[provider_a]
        eval_b = provider_evals[provider_b]

        score_a = eval_a.mean_relevance if eval_a.success else 0.0
        score_b = eval_b.mean_relevance if eval_b.success else 0.0

        margin = score_a - score_b
        if margin > 0.1:
            winner = provider_a
        elif margin < -0.1:
            winner = provider_b
        else:
            winner = "tie"

        comparisons.append(
            ComparisonResult(
                query_id=query_id,
                query=eval_a.query,
                category=eval_a.category,
                provider_a=provider_a,
                provider_b=provider_b,
                score_a=score_a,
                score_b=score_b,
                winner=winner,
                margin=abs(margin),
            )
        )

    return comparisons


def compute_win_rate(
    comparisons: list[ComparisonResult],
    provider: str,
) -> dict[str, float]:
    """
    Compute win rate for a provider.

    Args:
        comparisons: List of comparison results
        provider: Provider to compute win rate for

    Returns:
        Dict with wins, losses, ties, and win_rate
    """
    wins = sum(1 for c in comparisons if c.winner == provider)
    other_provider = next(
        (c.provider_a if c.provider_b == provider else c.provider_b for c in comparisons),
        None,
    )
    losses = sum(1 for c in comparisons if c.winner == other_provider)
    ties = sum(1 for c in comparisons if c.winner == "tie")

    total = wins + losses + ties
    win_rate = wins / total if total > 0 else 0.0

    return {
        "wins": wins,
        "losses": losses,
        "ties": ties,
        "total": total,
        "win_rate": win_rate,
    }


def compute_all_metrics(
    evaluations: list[QueryEvaluation],
    providers: list[str],
    categories: list[str],
) -> dict:
    """
    Compute all metrics for an evaluation run.

    Args:
        evaluations: All query evaluations
        providers: List of provider names
        categories: List of category names

    Returns:
        Dict with all computed metrics
    """
    # Provider metrics
    provider_metrics = {
        provider: compute_provider_metrics(evaluations, provider)
        for provider in providers
    }

    # Category metrics
    category_metrics = []
    for provider in providers:
        for category in categories:
            metrics = compute_category_metrics(evaluations, category, provider)
            category_metrics.append(metrics)

    # Comparisons (if multiple providers)
    comparisons = []
    if len(providers) >= 2:
        for i, provider_a in enumerate(providers):
            for provider_b in providers[i + 1:]:
                comps = compute_comparisons(evaluations, provider_a, provider_b)
                comparisons.extend(comps)

    # Win rates
    win_rates = {}
    if comparisons:
        for provider in providers:
            win_rates[provider] = compute_win_rate(comparisons, provider)

    return {
        "provider_metrics": provider_metrics,
        "category_metrics": category_metrics,
        "comparisons": comparisons,
        "win_rates": win_rates,
    }

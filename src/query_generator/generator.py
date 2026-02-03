"""
Query generator for evaluation pipeline.
Generates and manages queries across categories.
"""

import random
from dataclasses import dataclass
from datetime import datetime

from .categories import (
    CategoryConfig,
    QueryCategory,
    get_all_categories,
    get_category_config,
    get_queries_for_category,
)


@dataclass
class EvaluationQuery:
    """A query to be evaluated."""

    query_id: str
    query: str
    category: QueryCategory
    search_type: str
    created_at: datetime
    metadata: dict | None = None

    @classmethod
    def create(
        cls,
        query: str,
        category: QueryCategory,
        search_type: str = "auto",
        metadata: dict | None = None,
    ) -> "EvaluationQuery":
        """Create a new evaluation query with generated ID."""
        timestamp = datetime.utcnow()
        query_id = f"{category.value}_{timestamp.strftime('%Y%m%d%H%M%S')}_{hash(query) % 10000:04d}"
        return cls(
            query_id=query_id,
            query=query,
            category=category,
            search_type=search_type,
            created_at=timestamp,
            metadata=metadata,
        )


class QueryGenerator:
    """Generates evaluation queries from predefined sets."""

    def __init__(self, seed: int | None = None):
        """Initialize the generator with optional random seed."""
        self.rng = random.Random(seed)

    def generate_queries(
        self,
        categories: list[QueryCategory] | None = None,
        queries_per_category: int = 10,
        shuffle: bool = True,
    ) -> list[EvaluationQuery]:
        """
        Generate evaluation queries for specified categories.

        Args:
            categories: Categories to generate queries for (default: all)
            queries_per_category: Number of queries per category
            shuffle: Whether to shuffle queries within each category

        Returns:
            List of EvaluationQuery objects
        """
        if categories is None:
            categories = get_all_categories()

        all_queries: list[EvaluationQuery] = []

        for category in categories:
            config = get_category_config(category)
            queries = get_queries_for_category(category)

            # Shuffle if requested
            if shuffle:
                queries = queries.copy()
                self.rng.shuffle(queries)

            # Take requested number
            selected_queries = queries[:queries_per_category]

            # Create EvaluationQuery objects
            for query in selected_queries:
                eval_query = EvaluationQuery.create(
                    query=query,
                    category=category,
                    search_type=config.search_type,
                    metadata={
                        "expected_domains": config.expected_domains,
                        "category_description": config.description,
                    },
                )
                all_queries.append(eval_query)

        return all_queries

    def generate_for_category(
        self,
        category: QueryCategory,
        num_queries: int = 10,
        shuffle: bool = True,
    ) -> list[EvaluationQuery]:
        """Generate queries for a single category."""
        return self.generate_queries(
            categories=[category],
            queries_per_category=num_queries,
            shuffle=shuffle,
        )

    def get_category_stats(self) -> dict[str, dict]:
        """Get statistics about available queries per category."""
        stats = {}
        for category in get_all_categories():
            config = get_category_config(category)
            queries = get_queries_for_category(category)
            stats[category.value] = {
                "name": config.name,
                "description": config.description,
                "total_queries": len(queries),
                "search_type": config.search_type,
                "expected_domains": config.expected_domains,
            }
        return stats


# Convenience function
def create_evaluation_batch(
    queries_per_category: int = 10,
    categories: list[QueryCategory] | None = None,
    seed: int | None = None,
) -> list[EvaluationQuery]:
    """
    Create a batch of evaluation queries.

    Args:
        queries_per_category: Number of queries per category
        categories: Categories to include (default: all)
        seed: Random seed for reproducibility

    Returns:
        List of EvaluationQuery objects ready for evaluation
    """
    generator = QueryGenerator(seed=seed)
    return generator.generate_queries(
        categories=categories,
        queries_per_category=queries_per_category,
    )

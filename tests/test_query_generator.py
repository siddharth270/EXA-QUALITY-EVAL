"""Tests for query generator module."""

import pytest

from src.query_generator import (
    EvaluationQuery,
    QueryCategory,
    QueryGenerator,
    create_evaluation_batch,
    get_all_categories,
    get_category_config,
    get_queries_for_category,
)


class TestQueryCategory:
    """Tests for QueryCategory enum."""

    def test_all_categories_exist(self):
        """Test that all expected categories exist."""
        expected = [
            "company_search",
            "people_search",
            "code_search",
            "news_search",
            "research_papers",
            "similar_content",
        ]
        actual = [c.value for c in QueryCategory]
        assert set(expected) == set(actual)

    def test_category_from_string(self):
        """Test creating category from string."""
        assert QueryCategory("company_search") == QueryCategory.COMPANY_SEARCH


class TestCategoryConfig:
    """Tests for category configurations."""

    def test_all_categories_have_config(self):
        """Test that all categories have configuration."""
        for category in get_all_categories():
            config = get_category_config(category)
            assert config.name
            assert config.description
            assert len(config.queries) > 0

    def test_company_search_has_expected_domains(self):
        """Test that company search has expected domains."""
        config = get_category_config(QueryCategory.COMPANY_SEARCH)
        assert config.expected_domains is not None
        assert "linkedin.com" in config.expected_domains

    def test_get_queries_returns_list(self):
        """Test that get_queries returns a list."""
        queries = get_queries_for_category(QueryCategory.COMPANY_SEARCH)
        assert isinstance(queries, list)
        assert len(queries) > 0
        assert all(isinstance(q, str) for q in queries)

    def test_get_queries_with_limit(self):
        """Test limiting number of queries."""
        queries = get_queries_for_category(QueryCategory.COMPANY_SEARCH, num_queries=3)
        assert len(queries) == 3


class TestEvaluationQuery:
    """Tests for EvaluationQuery dataclass."""

    def test_create_query(self):
        """Test creating an evaluation query."""
        query = EvaluationQuery.create(
            query="test query",
            category=QueryCategory.COMPANY_SEARCH,
        )
        assert query.query == "test query"
        assert query.category == QueryCategory.COMPANY_SEARCH
        assert query.query_id.startswith("company_search_")
        assert query.created_at is not None

    def test_create_with_metadata(self):
        """Test creating query with metadata."""
        metadata = {"expected_domains": ["test.com"]}
        query = EvaluationQuery.create(
            query="test query",
            category=QueryCategory.COMPANY_SEARCH,
            metadata=metadata,
        )
        assert query.metadata == metadata


class TestQueryGenerator:
    """Tests for QueryGenerator class."""

    def test_generate_queries(self):
        """Test generating queries."""
        generator = QueryGenerator(seed=42)
        queries = generator.generate_queries(
            categories=[QueryCategory.COMPANY_SEARCH],
            queries_per_category=5,
        )
        assert len(queries) == 5
        assert all(q.category == QueryCategory.COMPANY_SEARCH for q in queries)

    def test_generate_multiple_categories(self):
        """Test generating queries for multiple categories."""
        generator = QueryGenerator(seed=42)
        categories = [QueryCategory.COMPANY_SEARCH, QueryCategory.CODE_SEARCH]
        queries = generator.generate_queries(
            categories=categories,
            queries_per_category=3,
        )
        assert len(queries) == 6  # 3 per category

    def test_generate_with_seed_is_reproducible(self):
        """Test that seed produces reproducible results."""
        gen1 = QueryGenerator(seed=42)
        gen2 = QueryGenerator(seed=42)

        queries1 = gen1.generate_queries(queries_per_category=3)
        queries2 = gen2.generate_queries(queries_per_category=3)

        assert [q.query for q in queries1] == [q.query for q in queries2]

    def test_category_stats(self):
        """Test getting category statistics."""
        generator = QueryGenerator()
        stats = generator.get_category_stats()

        assert "company_search" in stats
        assert "total_queries" in stats["company_search"]
        assert stats["company_search"]["total_queries"] > 0


class TestCreateEvaluationBatch:
    """Tests for create_evaluation_batch function."""

    def test_create_batch(self):
        """Test creating an evaluation batch."""
        queries = create_evaluation_batch(
            queries_per_category=2,
            categories=[QueryCategory.COMPANY_SEARCH],
            seed=42,
        )
        assert len(queries) == 2

    def test_create_batch_all_categories(self):
        """Test creating batch for all categories."""
        queries = create_evaluation_batch(
            queries_per_category=1,
            categories=None,  # All categories
            seed=42,
        )
        categories_in_batch = set(q.category for q in queries)
        assert len(categories_in_batch) == len(get_all_categories())

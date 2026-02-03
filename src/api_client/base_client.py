"""
Base search client interface.
All search provider clients should implement this interface.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class SearchResult:
    """A single search result from any provider."""

    url: str
    title: str
    snippet: str | None = None
    text: str | None = None
    published_date: datetime | None = None
    score: float | None = None
    provider: str = ""
    raw_result: dict = field(default_factory=dict)

    @property
    def domain(self) -> str:
        """Extract domain from URL."""
        from urllib.parse import urlparse

        try:
            parsed = urlparse(self.url)
            return parsed.netloc.lower()
        except Exception:
            return ""


@dataclass
class SearchResponse:
    """Response from a search query."""

    query: str
    provider: str
    results: list[SearchResult]
    latency_ms: float
    timestamp: datetime
    error: str | None = None
    metadata: dict = field(default_factory=dict)

    @property
    def success(self) -> bool:
        """Check if the search was successful."""
        return self.error is None and len(self.results) > 0

    @property
    def num_results(self) -> int:
        """Number of results returned."""
        return len(self.results)


class BaseSearchClient(ABC):
    """Abstract base class for search clients."""

    provider_name: str = "base"

    @abstractmethod
    async def search(
        self,
        query: str,
        num_results: int = 10,
        search_type: str = "auto",
        **kwargs: Any,
    ) -> SearchResponse:
        """
        Execute a search query.

        Args:
            query: The search query
            num_results: Number of results to return
            search_type: Type of search (provider-specific)
            **kwargs: Additional provider-specific parameters

        Returns:
            SearchResponse with results and metadata
        """
        pass

    @abstractmethod
    async def find_similar(
        self,
        url: str,
        num_results: int = 10,
        **kwargs: Any,
    ) -> SearchResponse:
        """
        Find content similar to a given URL.

        Args:
            url: Reference URL to find similar content
            num_results: Number of results to return
            **kwargs: Additional provider-specific parameters

        Returns:
            SearchResponse with similar results
        """
        pass

    async def health_check(self) -> bool:
        """Check if the client is properly configured and can make requests."""
        try:
            response = await self.search("test query", num_results=1)
            return response.success
        except Exception:
            return False

    async def close(self) -> None:
        """Close any open connections."""
        pass

    async def __aenter__(self) -> "BaseSearchClient":
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        await self.close()

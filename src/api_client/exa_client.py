"""
Exa API client implementation.
Wraps the official exa-py SDK with our interface.
"""

import time
from datetime import datetime
from typing import Any

from exa_py import Exa

from ..config import settings
from .base_client import BaseSearchClient, SearchResponse, SearchResult


class ExaClient(BaseSearchClient):
    """Exa search API client."""

    provider_name = "exa"

    def __init__(self, api_key: str | None = None):
        """Initialize the Exa client."""
        self.api_key = api_key or settings.exa_api_key.get_secret_value()
        self._client: Exa | None = None

    @property
    def client(self) -> Exa:
        """Lazy initialization of the Exa client."""
        if self._client is None:
            self._client = Exa(api_key=self.api_key)
        return self._client

    async def search(
        self,
        query: str,
        num_results: int = 10,
        search_type: str = "auto",
        **kwargs: Any,
    ) -> SearchResponse:
        """
        Execute a search query using Exa API.

        Args:
            query: The search query
            num_results: Number of results to return
            search_type: One of "auto", "neural", "keyword"
            **kwargs: Additional Exa-specific parameters

        Returns:
            SearchResponse with results
        """
        timestamp = datetime.utcnow()
        start_time = time.perf_counter()

        try:
            # Execute search with contents
            response = self.client.search_and_contents(
                query=query,
                type=search_type,
                num_results=num_results,
                text={"max_characters": 1000},
                highlights=True,
                **kwargs,
            )

            latency_ms = (time.perf_counter() - start_time) * 1000

            # Convert to our format
            results = []
            for result in response.results:
                # Extract text content
                text = getattr(result, "text", None)
                highlights = getattr(result, "highlights", None)
                snippet = highlights[0] if highlights else (text[:500] if text else None)

                # Parse published date
                published_date = None
                if hasattr(result, "published_date") and result.published_date:
                    try:
                        published_date = datetime.fromisoformat(
                            result.published_date.replace("Z", "+00:00")
                        )
                    except (ValueError, AttributeError):
                        pass

                search_result = SearchResult(
                    url=result.url,
                    title=result.title or "",
                    snippet=snippet,
                    text=text,
                    published_date=published_date,
                    score=getattr(result, "score", None),
                    provider=self.provider_name,
                    raw_result=result.__dict__ if hasattr(result, "__dict__") else {},
                )
                results.append(search_result)

            return SearchResponse(
                query=query,
                provider=self.provider_name,
                results=results,
                latency_ms=latency_ms,
                timestamp=timestamp,
                metadata={
                    "search_type": search_type,
                    "autoprompt_string": getattr(response, "autoprompt_string", None),
                },
            )

        except Exception as e:
            latency_ms = (time.perf_counter() - start_time) * 1000
            return SearchResponse(
                query=query,
                provider=self.provider_name,
                results=[],
                latency_ms=latency_ms,
                timestamp=timestamp,
                error=str(e),
            )

    async def find_similar(
        self,
        url: str,
        num_results: int = 10,
        **kwargs: Any,
    ) -> SearchResponse:
        """
        Find content similar to a given URL using Exa API.

        Args:
            url: Reference URL to find similar content
            num_results: Number of results to return
            **kwargs: Additional parameters

        Returns:
            SearchResponse with similar results
        """
        timestamp = datetime.utcnow()
        start_time = time.perf_counter()

        try:
            response = self.client.find_similar_and_contents(
                url=url,
                num_results=num_results,
                text={"max_characters": 1000},
                highlights=True,
                exclude_source_domain=kwargs.get("exclude_source_domain", True),
            )

            latency_ms = (time.perf_counter() - start_time) * 1000

            results = []
            for result in response.results:
                text = getattr(result, "text", None)
                highlights = getattr(result, "highlights", None)
                snippet = highlights[0] if highlights else (text[:500] if text else None)

                search_result = SearchResult(
                    url=result.url,
                    title=result.title or "",
                    snippet=snippet,
                    text=text,
                    score=getattr(result, "score", None),
                    provider=self.provider_name,
                    raw_result=result.__dict__ if hasattr(result, "__dict__") else {},
                )
                results.append(search_result)

            return SearchResponse(
                query=f"similar:{url}",
                provider=self.provider_name,
                results=results,
                latency_ms=latency_ms,
                timestamp=timestamp,
                metadata={"source_url": url},
            )

        except Exception as e:
            latency_ms = (time.perf_counter() - start_time) * 1000
            return SearchResponse(
                query=f"similar:{url}",
                provider=self.provider_name,
                results=[],
                latency_ms=latency_ms,
                timestamp=timestamp,
                error=str(e),
            )

    async def close(self) -> None:
        """Close the client."""
        self._client = None

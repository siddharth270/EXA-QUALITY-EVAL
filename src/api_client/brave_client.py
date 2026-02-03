"""
Brave Search API client implementation.
Used as a competitor comparison baseline.
"""

import time
from datetime import datetime
from typing import Any

import httpx

from ..config import settings
from .base_client import BaseSearchClient, SearchResponse, SearchResult


class BraveClient(BaseSearchClient):
    """Brave Search API client."""

    provider_name = "brave"
    BASE_URL = "https://api.search.brave.com/res/v1/web/search"

    def __init__(self, api_key: str | None = None):
        """Initialize the Brave client."""
        api_key_value = api_key or (
            settings.brave_api_key.get_secret_value() if settings.brave_api_key else None
        )
        if not api_key_value:
            raise ValueError("Brave API key is required")
        self.api_key = api_key_value
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        """Lazy initialization of the HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=settings.request_timeout,
                headers={
                    "Accept": "application/json",
                    "Accept-Encoding": "gzip",
                    "X-Subscription-Token": self.api_key,
                },
            )
        return self._client

    async def search(
        self,
        query: str,
        num_results: int = 10,
        search_type: str = "auto",  # Ignored for Brave
        **kwargs: Any,
    ) -> SearchResponse:
        """
        Execute a search query using Brave Search API.

        Args:
            query: The search query
            num_results: Number of results to return
            search_type: Ignored (Brave doesn't have search types)
            **kwargs: Additional parameters

        Returns:
            SearchResponse with results
        """
        timestamp = datetime.utcnow()
        start_time = time.perf_counter()

        try:
            response = await self.client.get(
                self.BASE_URL,
                params={
                    "q": query,
                    "count": min(num_results, 20),  # Brave max is 20
                    "text_decorations": False,
                    "spellcheck": False,
                },
            )
            response.raise_for_status()
            data = response.json()

            latency_ms = (time.perf_counter() - start_time) * 1000

            # Parse results
            results = []
            web_results = data.get("web", {}).get("results", [])

            for result in web_results[:num_results]:
                # Parse age to date if available
                published_date = None
                if "age" in result:
                    # Brave returns relative age like "2 days ago"
                    # We'll skip parsing for now
                    pass

                search_result = SearchResult(
                    url=result.get("url", ""),
                    title=result.get("title", ""),
                    snippet=result.get("description", ""),
                    text=result.get("description", ""),
                    published_date=published_date,
                    provider=self.provider_name,
                    raw_result=result,
                )
                results.append(search_result)

            return SearchResponse(
                query=query,
                provider=self.provider_name,
                results=results,
                latency_ms=latency_ms,
                timestamp=timestamp,
                metadata={
                    "query_info": data.get("query", {}),
                    "total_results": data.get("web", {}).get("total", 0),
                },
            )

        except httpx.HTTPStatusError as e:
            latency_ms = (time.perf_counter() - start_time) * 1000
            return SearchResponse(
                query=query,
                provider=self.provider_name,
                results=[],
                latency_ms=latency_ms,
                timestamp=timestamp,
                error=f"HTTP {e.response.status_code}: {e.response.text}",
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
        Find similar content - Brave doesn't support this natively.
        We'll use a workaround by searching for the URL's domain + keywords.

        Args:
            url: Reference URL
            num_results: Number of results
            **kwargs: Additional parameters

        Returns:
            SearchResponse (may be empty or suboptimal)
        """
        # Brave doesn't have a find_similar endpoint
        # Return empty response with explanation
        return SearchResponse(
            query=f"similar:{url}",
            provider=self.provider_name,
            results=[],
            latency_ms=0,
            timestamp=datetime.utcnow(),
            error="Brave Search does not support find_similar functionality",
        )

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

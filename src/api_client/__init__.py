"""API client module for search providers."""

from .base_client import BaseSearchClient, SearchResponse, SearchResult
from .brave_client import BraveClient
from .exa_client import ExaClient

__all__ = [
    "BaseSearchClient",
    "SearchResponse",
    "SearchResult",
    "ExaClient",
    "BraveClient",
]


def get_client(provider: str) -> BaseSearchClient:
    """Factory function to get a search client by provider name."""
    clients = {
        "exa": ExaClient,
        "brave": BraveClient,
    }

    if provider not in clients:
        raise ValueError(f"Unknown provider: {provider}. Available: {list(clients.keys())}")

    return clients[provider]()

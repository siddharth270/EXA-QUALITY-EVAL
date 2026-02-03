"""
Query categories and benchmark queries for evaluation.
Each category tests a specific capability of the search engine.
"""

from dataclasses import dataclass
from enum import Enum


class QueryCategory(str, Enum):
    """Categories of search queries to evaluate."""

    COMPANY_SEARCH = "company_search"
    PEOPLE_SEARCH = "people_search"
    CODE_SEARCH = "code_search"
    NEWS_SEARCH = "news_search"
    RESEARCH_PAPERS = "research_papers"
    SIMILAR_CONTENT = "similar_content"


@dataclass
class CategoryConfig:
    """Configuration for a query category."""

    name: str
    description: str
    queries: list[str]
    expected_domains: list[str] | None = None  # Domains we expect in results
    search_type: str = "auto"  # Exa search type: auto, neural, keyword


# =============================================================================
# Benchmark Query Sets
# =============================================================================

CATEGORY_CONFIGS: dict[QueryCategory, CategoryConfig] = {
    QueryCategory.COMPANY_SEARCH: CategoryConfig(
        name="Company Search",
        description="Find company websites by description or criteria",
        expected_domains=["linkedin.com", "crunchbase.com"],
        queries=[
            "AI startups in healthcare founded after 2020",
            "fintech companies building payment infrastructure",
            "robotics companies in Boston",
            "climate tech startups working on carbon capture",
            "YC-backed companies in developer tools",
            "enterprise SaaS companies for HR management",
            "drone delivery startups",
            "quantum computing companies",
            "cybersecurity startups focusing on zero trust",
            "edtech companies for K-12 education",
            "biotech startups working on gene therapy",
            "autonomous vehicle companies",
            "AI chip manufacturers",
            "legal tech startups",
            "insurtech companies using AI for underwriting",
            "space technology companies",
            "gaming studios working on VR",
            "food tech companies making plant-based meat",
            "mental health startups",
            "proptech companies for commercial real estate",
        ],
    ),
    QueryCategory.PEOPLE_SEARCH: CategoryConfig(
        name="People Search",
        description="Find LinkedIn profiles and personal websites",
        expected_domains=["linkedin.com"],
        queries=[
            "machine learning engineers at OpenAI",
            "founders of successful AI startups",
            "VCs investing in climate tech",
            "CTOs of Fortune 500 companies",
            "AI researchers at Google DeepMind",
            "product managers at Stripe",
            "data scientists at Netflix",
            "software engineers who worked at FAANG",
            "startup founders from Stanford",
            "angel investors in San Francisco",
            "blockchain developers",
            "UX designers at Apple",
            "growth marketers at high-growth startups",
            "engineering managers at Airbnb",
            "security researchers at Microsoft",
            "robotics engineers at Boston Dynamics",
            "quant traders at hedge funds",
            "AI ethics researchers",
            "technical recruiters at tech companies",
            "DevRel engineers at developer tool companies",
        ],
    ),
    QueryCategory.CODE_SEARCH: CategoryConfig(
        name="Code Search",
        description="Find documentation, tutorials, and code repositories",
        expected_domains=["github.com", "stackoverflow.com", "docs."],
        search_type="neural",
        queries=[
            "React hooks tutorial for beginners",
            "how to implement OAuth2 in Python",
            "Kubernetes deployment best practices",
            "async await patterns in TypeScript",
            "machine learning model deployment with FastAPI",
            "GraphQL vs REST API comparison",
            "Docker multi-stage build optimization",
            "PostgreSQL query optimization techniques",
            "Redis caching strategies",
            "WebSocket implementation in Node.js",
            "Rust memory safety explained",
            "pytest fixtures and parametrization",
            "GitHub Actions CI/CD pipeline examples",
            "LangChain RAG implementation guide",
            "vector database comparison Pinecone vs Weaviate",
            "Next.js app router migration guide",
            "Terraform AWS infrastructure as code",
            "gRPC vs REST performance comparison",
            "SQLAlchemy async patterns",
            "OpenTelemetry distributed tracing setup",
        ],
    ),
    QueryCategory.NEWS_SEARCH: CategoryConfig(
        name="News Search",
        description="Find recent news articles and updates",
        expected_domains=["techcrunch.com", "reuters.com", "bloomberg.com"],
        queries=[
            "latest AI regulation news",
            "recent startup funding announcements",
            "tech layoffs 2024",
            "cryptocurrency market updates",
            "electric vehicle industry news",
            "cloud computing market trends",
            "cybersecurity breaches recent",
            "semiconductor chip shortage updates",
            "remote work policy changes at tech companies",
            "antitrust cases against big tech",
            "AI model releases this week",
            "venture capital investment trends",
            "IPO news technology sector",
            "mergers and acquisitions in tech",
            "data privacy regulations updates",
            "renewable energy technology breakthroughs",
            "social media platform policy changes",
            "enterprise software market news",
            "autonomous driving regulations",
            "quantum computing research breakthroughs",
        ],
    ),
    QueryCategory.RESEARCH_PAPERS: CategoryConfig(
        name="Research Papers",
        description="Find academic papers and research publications",
        expected_domains=["arxiv.org", "papers.", "research."],
        search_type="neural",
        queries=[
            "transformer architecture deep learning papers",
            "reinforcement learning from human feedback research",
            "diffusion models for image generation",
            "large language model scaling laws",
            "attention mechanism improvements",
            "neural network pruning techniques",
            "federated learning privacy preserving",
            "graph neural networks applications",
            "multimodal AI research papers",
            "AI alignment and safety research",
            "efficient inference for LLMs",
            "retrieval augmented generation papers",
            "prompt engineering research",
            "chain of thought reasoning papers",
            "model compression techniques",
            "constitutional AI papers",
            "emergent abilities in large models",
            "in-context learning research",
            "instruction tuning papers",
            "mixture of experts architecture",
        ],
    ),
    QueryCategory.SIMILAR_CONTENT: CategoryConfig(
        name="Similar Content",
        description="Find content similar to reference URLs",
        queries=[
            # These are actually URLs for findSimilar endpoint
            "https://openai.com/blog/gpt-4",
            "https://www.anthropic.com/news/claude-3-family",
            "https://a]16z.com/ai-will-save-the-world/",
            "https://paulgraham.com/startupideas.html",
            "https://stripe.com/blog/payment-api-design",
            "https://blog.samaltman.com/how-to-be-successful",
            "https://lethain.com/staff-engineer/",
            "https://martinfowler.com/articles/microservices.html",
            "https://www.joelonsoftware.com/2000/08/09/the-joel-test-12-steps-to-better-code/",
            "https://waitbutwhy.com/2015/01/artificial-intelligence-revolution-1.html",
        ],
    ),
}


def get_queries_for_category(
    category: QueryCategory, num_queries: int | None = None
) -> list[str]:
    """Get queries for a specific category."""
    config = CATEGORY_CONFIGS[category]
    queries = config.queries

    if num_queries is not None:
        queries = queries[:num_queries]

    return queries


def get_all_categories() -> list[QueryCategory]:
    """Get all available query categories."""
    return list(QueryCategory)


def get_category_config(category: QueryCategory) -> CategoryConfig:
    """Get configuration for a category."""
    return CATEGORY_CONFIGS[category]

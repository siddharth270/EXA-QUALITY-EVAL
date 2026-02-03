# Exa Search Quality Evaluation Pipeline

[![Scheduled Evaluation](https://github.com/siddharth270/exa-quality-eval/actions/workflows/scheduled_eval.yml/badge.svg)](https://github.com/YOUR_USERNAME/exa-quality-eval/actions/workflows/scheduled_eval.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

An automated, production-grade system for continuously evaluating search quality across Exa and competitor APIs. Uses LLM-as-judge methodology to score result relevance, tracks historical performance, and alerts on quality regressions.

## Architecture

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│ Query Generator │ ──▶ │ Search Clients   │ ──▶ │ LLM Judge       │
│ (categorized)   │     │ (async parallel) │     │ (GPT-4/Claude)  │
└─────────────────┘     └──────────────────┘     └─────────────────┘
         │                       │                        │
         │              ┌────────┴────────┐               │
         │              │                 │               │
         │         ┌────▼────┐      ┌─────▼────┐          │
         │         │ Exa API │      │ Brave API│          │
         │         └─────────┘      └──────────┘          │
         │                                                │
         ▼                                                ▼
┌─────────────────┐                              ┌─────────────────┐
│ SQLite Store    │ ◀───────────────────────────│ Metrics Engine  │
│ (historical)    │                              │ + Alerting      │
└─────────────────┘                              └─────────────────┘
         │
         ▼
┌─────────────────┐
│ Streamlit       │
│ Dashboard       │
└─────────────────┘
```

## Features

- **Multi-Provider Evaluation**: Compare Exa against Brave Search (extensible to others)
- **Categorized Queries**: Evaluate across company search, people search, code search, news, and research papers
- **LLM-as-Judge Scoring**: Uses GPT-4 or Claude to evaluate result relevance on a 1-5 scale
- **Async Parallel Processing**: High-throughput evaluation with configurable concurrency
- **Historical Tracking**: SQLite storage for trend analysis and regression detection
- **Automated Alerting**: Slack notifications for quality drops
- **Interactive Dashboard**: Streamlit-based visualization of metrics
- **CI/CD Integration**: GitHub Actions for scheduled evaluations

## Quick Start

### 1. Installation

```bash
# Clone the repository
git clone https://github.com/YOUR_USERNAME/exa-quality-eval.git
cd exa-quality-eval

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configuration

```bash
# Copy example environment file
cp .env.example .env

# Edit with your API keys
nano .env
```

Required API keys:
- `EXA_API_KEY` - Get from [Exa Dashboard](https://dashboard.exa.ai)
- `OPENAI_API_KEY` - For LLM-as-judge (or use `ANTHROPIC_API_KEY`)
- `BRAVE_API_KEY` - (Optional) For competitor comparison
- `SLACK_WEBHOOK_URL` - (Optional) For alerting

### 3. Initialize Database

```bash
python scripts/setup_db.py
```

### 4. Run Evaluation

```bash
# Run full evaluation
python scripts/run_evaluation.py

# Run specific category
python scripts/run_evaluation.py --category company_search

# Run with custom query count
python scripts/run_evaluation.py --queries-per-category 20
```

### 5. View Dashboard

```bash
streamlit run src/dashboard/app.py
```

## Query Categories

| Category | Description | Example Query |
|----------|-------------|---------------|
| `company_search` | Find company websites by description | "AI startups in healthcare" |
| `people_search` | Find LinkedIn/personal profiles | "ML engineers at Google" |
| `code_search` | Find documentation and repos | "React hooks tutorial" |
| `news_search` | Find recent news articles | "latest AI regulations" |
| `research_papers` | Find academic papers | "transformer architecture papers" |

## Evaluation Metrics

### Per-Query Metrics
- **Relevance Score (1-5)**: LLM-judged relevance of each result
- **Mean Relevance**: Average across all results for a query
- **Top-3 Precision**: Relevance of top 3 results

### Aggregate Metrics
- **Category Score**: Average across all queries in a category
- **Provider Score**: Overall score for each search provider
- **Win Rate**: Head-to-head comparison (Exa vs competitors)

### Regression Detection
- Alerts when category score drops >10% from 7-day average
- Alerts when win rate drops below 50%

## Project Structure

```
exa-quality-eval/
├── src/
│   ├── main.py                 # Orchestration entry point
│   ├── config.py               # Configuration management
│   ├── query_generator/        # Query generation by category
│   ├── api_client/             # Search API clients (Exa, Brave)
│   ├── evaluator/              # LLM judge and metrics
│   ├── storage/                # SQLite persistence
│   ├── alerting/               # Slack notifications
│   └── dashboard/              # Streamlit visualization
├── tests/                      # Unit and integration tests
├── scripts/                    # CLI tools
├── .github/workflows/          # CI/CD automation
└── data/query_sets/            # Benchmark query definitions
```

## Extending the System

### Adding a New Search Provider

```python
# src/api_client/your_provider.py
from .base_client import BaseSearchClient, SearchResult

class YourProviderClient(BaseSearchClient):
    async def search(self, query: str, num_results: int = 10) -> list[SearchResult]:
        # Implement your provider's API
        pass
```

### Adding a New Query Category

```python
# Add to data/query_sets/benchmark_queries.json
{
  "your_category": {
    "description": "Description of this category",
    "queries": [
      "example query 1",
      "example query 2"
    ]
  }
}
```

## GitHub Actions

The pipeline runs automatically on a schedule (configurable in `.github/workflows/scheduled_eval.yml`):

- **Daily**: Full evaluation at 6 AM UTC
- **On Push**: Smoke test with reduced query set

Results are stored in the repository and can be viewed in the dashboard.

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

MIT License - see [LICENSE](LICENSE) for details.

## Acknowledgments

- [Exa](https://exa.ai) for their excellent search API
- Inspired by [MTEB](https://github.com/embeddings-benchmark/mteb) evaluation methodology

---

Built by [Siddharth](https://github.com/YOUR_USERNAME) as a demonstration of automation engineering capabilities.

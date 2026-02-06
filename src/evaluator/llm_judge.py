"""
LLM-as-Judge for evaluating search result relevance.
Supports both OpenAI and Anthropic as providers.
"""

import json
import re
from datetime import datetime
from typing import Any

from ..api_client import SearchResponse, SearchResult
from ..config import settings
from ..query_generator import EvaluationQuery
from .schemas import QueryEvaluation, ResultEvaluation

# =============================================================================
# Evaluation Prompt Template
# =============================================================================

EVALUATION_PROMPT = """You are an expert search quality evaluator. Your task is to evaluate the relevance of search results for a given query.

## Query Information
- **Query**: {query}
- **Category**: {category}
- **Category Description**: {category_description}

## Evaluation Scale
Rate each result on a 1-5 scale:
1. NOT RELEVANT - Result has no connection to the query
2. SLIGHTLY RELEVANT - Result is tangentially related but doesn't address the query
3. MODERATELY RELEVANT - Result is related but missing key aspects of the query
4. HIGHLY RELEVANT - Result addresses most aspects of the query well
5. PERFECTLY RELEVANT - Result exactly matches the query intent

## Search Results to Evaluate
{results_text}

## Instructions
For each result, provide:
1. A relevance score (1-5)
2. A brief reasoning (1-2 sentences)

Respond in the following JSON format:
```json
{{
  "evaluations": [
    {{
      "position": 0,
      "url": "...",
      "relevance_score": 1-5,
      "reasoning": "Brief explanation"
    }},
    ...
  ]
}}
```

Be strict but fair. Consider:
- Does the result actually answer/address the query?
- Is the content authoritative and high-quality?
- Would a user searching for this query be satisfied with this result?
"""


def format_results_for_prompt(results: list[SearchResult], max_results: int = 10) -> str:
    """Format search results for the evaluation prompt."""
    formatted = []
    for i, result in enumerate(results[:max_results]):
        snippet = result.snippet or result.text or "No content available"
        # Truncate long snippets
        if len(snippet) > 500:
            snippet = snippet[:500] + "..."

        formatted.append(
            f"""
### Result {i + 1}
- **URL**: {result.url}
- **Title**: {result.title}
- **Snippet**: {snippet}
"""
        )
    return "\n".join(formatted)


class LLMJudge:
    """LLM-based judge for evaluating search relevance."""

    def __init__(
        self,
        provider: str | None = None,
        model: str | None = None,
    ):
        """
        Initialize the LLM judge.

        Args:
            provider: LLM provider ("openai", "anthropic", "groq", "ollama", "gemini")
            model: Model name to use
        """
        self.provider = provider or settings.llm_provider
        self.model = model or settings.llm_model
        self._client: Any = None

    def _get_openai_client(self):
        """Get OpenAI client."""
        from openai import OpenAI

        return OpenAI(api_key=settings.get_llm_api_key())

    def _get_anthropic_client(self):
        """Get Anthropic client."""
        from anthropic import Anthropic

        return Anthropic(api_key=settings.get_llm_api_key())

    def _get_groq_client(self):
        """Get Groq client (uses OpenAI-compatible API)."""
        from openai import OpenAI

        return OpenAI(
            api_key=settings.get_llm_api_key(),
            base_url="https://api.groq.com/openai/v1",
        )

    def _get_ollama_client(self):
        """Get Ollama client (uses OpenAI-compatible API)."""
        from openai import OpenAI

        return OpenAI(
            api_key="ollama",  # Ollama doesn't need a real key
            base_url=f"{settings.ollama_base_url}/v1",
        )

    async def evaluate_results(
        self,
        query: EvaluationQuery,
        response: SearchResponse,
    ) -> QueryEvaluation:
        """
        Evaluate search results for a query using LLM judge.

        Args:
            query: The evaluation query
            response: Search response with results

        Returns:
            QueryEvaluation with scores and reasoning
        """
        timestamp = datetime.utcnow()

        # Handle error cases
        if response.error or not response.results:
            return QueryEvaluation(
                query_id=query.query_id,
                query=query.query,
                category=query.category.value,
                provider=response.provider,
                result_evaluations=[],
                mean_relevance=0.0,
                top_3_precision=0.0,
                latency_ms=response.latency_ms,
                num_results=0,
                timestamp=timestamp,
                error=response.error or "No results returned",
            )

        # Build prompt
        results_text = format_results_for_prompt(response.results)
        category_description = query.metadata.get("category_description", "")

        prompt = EVALUATION_PROMPT.format(
            query=query.query,
            category=query.category.value,
            category_description=category_description,
            results_text=results_text,
        )

        # Call LLM
        try:
            llm_response = await self._call_llm(prompt)
            evaluations = self._parse_llm_response(llm_response, response.results, query)
        except Exception as e:
            # If LLM fails, return with error
            return QueryEvaluation(
                query_id=query.query_id,
                query=query.query,
                category=query.category.value,
                provider=response.provider,
                result_evaluations=[],
                mean_relevance=0.0,
                top_3_precision=0.0,
                latency_ms=response.latency_ms,
                num_results=len(response.results),
                timestamp=timestamp,
                error=f"LLM evaluation failed: {str(e)}",
            )

        # Calculate metrics
        scores = [e.relevance_score for e in evaluations]
        mean_relevance = sum(scores) / len(scores) if scores else 0.0

        # Top-3 precision: fraction of top 3 results with score >= 4
        top_3_scores = scores[:3]
        top_3_precision = sum(1 for s in top_3_scores if s >= 4) / len(top_3_scores) if top_3_scores else 0.0

        return QueryEvaluation(
            query_id=query.query_id,
            query=query.query,
            category=query.category.value,
            provider=response.provider,
            result_evaluations=evaluations,
            mean_relevance=mean_relevance,
            top_3_precision=top_3_precision,
            latency_ms=response.latency_ms,
            num_results=len(response.results),
            timestamp=timestamp,
        )

    async def _call_llm(self, prompt: str) -> str:
        """Call the LLM and return the response text."""
        if self.provider == "openai":
            return await self._call_openai(prompt)
        elif self.provider == "anthropic":
            return await self._call_anthropic(prompt)
        elif self.provider == "groq":
            return await self._call_groq(prompt)
        elif self.provider == "ollama":
            return await self._call_ollama(prompt)
        elif self.provider == "gemini":
            return await self._call_gemini(prompt)
        else:
            raise ValueError(f"Unknown LLM provider: {self.provider}")

    async def _call_openai(self, prompt: str) -> str:
        """Call OpenAI API."""
        import asyncio

        client = self._get_openai_client()

        # Run in thread pool since openai client is sync
        def _call():
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert search quality evaluator. Always respond with valid JSON.",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,  # Low temperature for consistency
                max_tokens=2000,
            )
            return response.choices[0].message.content

        return await asyncio.get_event_loop().run_in_executor(None, _call)

    async def _call_anthropic(self, prompt: str) -> str:
        """Call Anthropic API."""
        import asyncio

        client = self._get_anthropic_client()

        def _call():
            response = client.messages.create(
                model=self.model,
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}],
            )
            return response.content[0].text

        return await asyncio.get_event_loop().run_in_executor(None, _call)

    async def _call_groq(self, prompt: str) -> str:
        """Call Groq API (OpenAI-compatible, FREE tier available)."""
        import asyncio

        client = self._get_groq_client()

        def _call():
            response = client.chat.completions.create(
                model=self.model,  # e.g., "llama-3.1-70b-versatile"
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert search quality evaluator. Always respond with valid JSON.",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,
                max_tokens=2000,
            )
            return response.choices[0].message.content

        return await asyncio.get_event_loop().run_in_executor(None, _call)

    async def _call_ollama(self, prompt: str) -> str:
        """Call Ollama API (local, completely FREE)."""
        import asyncio

        client = self._get_ollama_client()

        def _call():
            response = client.chat.completions.create(
                model=self.model,  # e.g., "llama3.1:8b" or "llama3.1:70b"
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert search quality evaluator. Always respond with valid JSON.",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,
            )
            return response.choices[0].message.content

        return await asyncio.get_event_loop().run_in_executor(None, _call)

    async def _call_gemini(self, prompt: str) -> str:
        """Call Google Gemini API (FREE tier available)."""
        import asyncio

        import google.generativeai as genai

        genai.configure(api_key=settings.get_llm_api_key())

        def _call():
            model = genai.GenerativeModel(self.model)  # e.g., "gemini-1.5-flash"
            response = model.generate_content(
                f"You are an expert search quality evaluator. Always respond with valid JSON.\n\n{prompt}",
                generation_config=genai.types.GenerationConfig(
                    temperature=0.1,
                    max_output_tokens=2000,
                ),
            )
            return response.text

        return await asyncio.get_event_loop().run_in_executor(None, _call)

    def _parse_llm_response(
        self,
        llm_response: str,
        results: list[SearchResult],
        query: EvaluationQuery,
    ) -> list[ResultEvaluation]:
        """Parse LLM response into ResultEvaluation objects."""
        # Extract JSON from response (handle markdown code blocks)
        json_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", llm_response)
        if json_match:
            json_str = json_match.group(1)
        else:
            # Try to find JSON directly
            json_str = llm_response

        try:
            data = json.loads(json_str)
            raw_evaluations = data.get("evaluations", [])
        except json.JSONDecodeError:
            # If parsing fails, create default evaluations
            raw_evaluations = []

        # Build evaluation objects
        evaluations = []
        expected_domains = query.metadata.get("expected_domains", []) or []

        for i, result in enumerate(results):
            # Find matching evaluation from LLM
            eval_data = next(
                (e for e in raw_evaluations if e.get("position") == i),
                None,
            )

            if eval_data:
                score = max(1, min(5, eval_data.get("relevance_score", 3)))
                reasoning = eval_data.get("reasoning", "No reasoning provided")
            else:
                # Default if LLM didn't evaluate this result
                score = 3
                reasoning = "Not evaluated by LLM"

            # Check if domain matches expected
            is_expected = any(
                domain.lower() in result.domain.lower() for domain in expected_domains
            )

            evaluations.append(
                ResultEvaluation(
                    url=result.url,
                    title=result.title,
                    relevance_score=score,
                    reasoning=reasoning,
                    is_expected_domain=is_expected,
                    position=i,
                )
            )

        return evaluations

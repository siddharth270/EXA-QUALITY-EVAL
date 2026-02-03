"""
Main orchestration module for the evaluation pipeline.
Coordinates query generation, search execution, evaluation, and alerting.
"""

import asyncio
from datetime import datetime
from typing import Any
from uuid import uuid4

from rich.console import Console
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
)

from .alerting import RegressionDetector, SlackNotifier
from .api_client import BaseSearchClient, SearchResponse, get_client
from .config import settings
from .evaluator import (
    EvaluationRun,
    LLMJudge,
    QueryEvaluation,
    compute_all_metrics,
)
from .query_generator import (
    EvaluationQuery,
    QueryCategory,
    create_evaluation_batch,
    get_all_categories,
)
from .storage import EvaluationStore

console = Console()


class EvaluationPipeline:
    """
    Main evaluation pipeline orchestrator.

    Coordinates:
    1. Query generation
    2. Parallel search execution
    3. LLM-based evaluation
    4. Metrics computation
    5. Storage and alerting
    """

    def __init__(
        self,
        providers: list[str] | None = None,
        categories: list[QueryCategory] | None = None,
        queries_per_category: int | None = None,
        store: EvaluationStore | None = None,
        notifier: SlackNotifier | None = None,
    ):
        """
        Initialize the pipeline.

        Args:
            providers: Search providers to evaluate
            categories: Query categories to include
            queries_per_category: Number of queries per category
            store: Storage backend (default: SQLite)
            notifier: Notification backend (default: Slack)
        """
        self.providers = providers or settings.providers_to_evaluate
        self.categories = categories or get_all_categories()
        self.queries_per_category = queries_per_category or settings.queries_per_category

        self.store = store or EvaluationStore()
        self.notifier = notifier or SlackNotifier()
        self.judge = LLMJudge()
        self.detector = RegressionDetector(self.store)

        self._clients: dict[str, BaseSearchClient] = {}

    def _get_client(self, provider: str) -> BaseSearchClient:
        """Get or create a search client for a provider."""
        if provider not in self._clients:
            self._clients[provider] = get_client(provider)
        return self._clients[provider]

    async def run(self) -> EvaluationRun:
        """
        Execute a full evaluation run.

        Returns:
            EvaluationRun with all results and metrics
        """
        run_id = f"run_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:6]}"
        started_at = datetime.utcnow()

        console.print(f"\n[bold blue]Starting evaluation run:[/] {run_id}")
        console.print(f"  Providers: {', '.join(self.providers)}")
        console.print(f"  Categories: {len(self.categories)}")
        console.print(f"  Queries per category: {self.queries_per_category}")

        # Generate queries
        queries = create_evaluation_batch(
            queries_per_category=self.queries_per_category,
            categories=self.categories,
        )
        total_queries = len(queries)
        console.print(f"  Total queries: {total_queries}")

        # Execute searches and evaluations
        all_evaluations: list[QueryEvaluation] = []

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            TimeElapsedColumn(),
            console=console,
        ) as progress:
            # Create progress tasks
            overall_task = progress.add_task(
                "[cyan]Overall progress",
                total=total_queries * len(self.providers),
            )

            for provider in self.providers:
                client = self._get_client(provider)
                provider_task = progress.add_task(
                    f"[green]{provider}",
                    total=total_queries,
                )

                # Process queries with concurrency limit
                semaphore = asyncio.Semaphore(settings.max_concurrency)

                async def process_query(query: EvaluationQuery) -> QueryEvaluation | None:
                    async with semaphore:
                        try:
                            # Execute search
                            response = await client.search(
                                query=query.query,
                                num_results=settings.results_per_query,
                                search_type=query.search_type,
                            )

                            # Evaluate results
                            evaluation = await self.judge.evaluate_results(query, response)

                            progress.advance(provider_task)
                            progress.advance(overall_task)

                            return evaluation

                        except Exception as e:
                            console.print(f"[red]Error processing query:[/] {e}")
                            progress.advance(provider_task)
                            progress.advance(overall_task)
                            return None

                # Run all queries for this provider
                tasks = [process_query(q) for q in queries]
                results = await asyncio.gather(*tasks)

                # Collect non-None results
                for evaluation in results:
                    if evaluation:
                        all_evaluations.append(evaluation)

        # Compute metrics
        console.print("\n[bold]Computing metrics...[/]")
        metrics = compute_all_metrics(
            evaluations=all_evaluations,
            providers=self.providers,
            categories=[c.value for c in self.categories],
        )

        # Create evaluation run object
        completed_at = datetime.utcnow()
        run = EvaluationRun(
            run_id=run_id,
            started_at=started_at,
            completed_at=completed_at,
            providers=self.providers,
            categories=[c.value for c in self.categories],
            queries_per_category=self.queries_per_category,
            total_queries=total_queries,
            query_evaluations=all_evaluations,
            provider_metrics=metrics["provider_metrics"],
            category_metrics=metrics["category_metrics"],
            comparisons=metrics["comparisons"],
            config={
                "results_per_query": settings.results_per_query,
                "llm_provider": settings.llm_provider,
                "llm_model": settings.llm_model,
            },
        )

        # Print summary
        self._print_summary(run, metrics.get("win_rates", {}))

        # Detect regressions
        alerts = self.detector.detect_regressions(
            current_metrics=metrics["provider_metrics"],
            run_id=run_id,
        )

        # Check win rates for Exa
        if "exa" in metrics.get("win_rates", {}):
            win_rate_alert = self.detector.check_win_rate(
                win_rates=metrics["win_rates"],
                provider="exa",
                run_id=run_id,
            )
            if win_rate_alert:
                alerts.append(win_rate_alert)

        # Save to database
        console.print("\n[bold]Saving results...[/]")
        self.store.save_evaluation_run(run)

        for alert in alerts:
            self.store.save_alert(alert)

        # Send notifications
        if alerts:
            console.print(f"\n[yellow]⚠️ {len(alerts)} alert(s) detected![/]")
            for alert in alerts:
                console.print(f"  - {alert.message}")
                if self.notifier.enabled:
                    await self.notifier.send_alert(alert)

        # Send summary
        if self.notifier.enabled:
            await self.notifier.send_summary(
                run_id=run_id,
                provider_metrics=metrics["provider_metrics"],
                win_rates=metrics.get("win_rates"),
                alerts=alerts,
            )

        console.print(f"\n[bold green]✓ Evaluation complete![/] Run ID: {run_id}")
        console.print(f"  Duration: {run.duration_seconds:.1f}s")

        return run

    def _print_summary(self, run: EvaluationRun, win_rates: dict) -> None:
        """Print evaluation summary to console."""
        console.print("\n" + "=" * 60)
        console.print("[bold]EVALUATION SUMMARY[/]")
        console.print("=" * 60)

        for provider, metrics in run.provider_metrics.items():
            console.print(f"\n[bold cyan]{provider.upper()}[/]")
            console.print(f"  Overall Relevance:    {metrics.overall_relevance:.2f}/5.0")
            console.print(f"  Top-3 Precision:      {metrics.overall_top_3_precision:.1%}")
            console.print(f"  Mean Latency:         {metrics.mean_latency_ms:.0f}ms")
            console.print(f"  Success Rate:         {metrics.success_rate:.1%}")

            if metrics.category_scores:
                console.print("  Category Scores:")
                for category, score in metrics.category_scores.items():
                    console.print(f"    - {category}: {score:.2f}")

        if win_rates:
            console.print("\n[bold]HEAD-TO-HEAD[/]")
            for provider, wr in win_rates.items():
                console.print(
                    f"  {provider}: {wr['wins']}W / {wr['losses']}L / {wr['ties']}T "
                    f"({wr['win_rate']:.1%})"
                )

        console.print("=" * 60)

    async def cleanup(self) -> None:
        """Clean up resources."""
        for client in self._clients.values():
            await client.close()
        await self.notifier.close()


async def run_evaluation(
    providers: list[str] | None = None,
    categories: list[str] | None = None,
    queries_per_category: int | None = None,
) -> EvaluationRun:
    """
    Convenience function to run an evaluation.

    Args:
        providers: Search providers to evaluate
        categories: Category names to include
        queries_per_category: Number of queries per category

    Returns:
        EvaluationRun with results
    """
    # Convert category names to enums if provided
    category_enums = None
    if categories:
        category_enums = [QueryCategory(c) for c in categories]

    pipeline = EvaluationPipeline(
        providers=providers,
        categories=category_enums,
        queries_per_category=queries_per_category,
    )

    try:
        return await pipeline.run()
    finally:
        await pipeline.cleanup()


# CLI entry point
def app():
    """CLI entry point."""
    import typer

    cli = typer.Typer()

    @cli.command()
    def run(
        providers: list[str] = typer.Option(None, "--provider", "-p"),
        categories: list[str] = typer.Option(None, "--category", "-c"),
        queries_per_category: int = typer.Option(None, "--queries", "-q"),
    ):
        """Run an evaluation."""
        asyncio.run(
            run_evaluation(
                providers=providers or None,
                categories=categories or None,
                queries_per_category=queries_per_category,
            )
        )

    cli()

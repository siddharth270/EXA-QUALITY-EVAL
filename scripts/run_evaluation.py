#!/usr/bin/env python3
"""
CLI script for running search quality evaluations.

Usage:
    python scripts/run_evaluation.py
    python scripts/run_evaluation.py --category company_search --queries 5
    python scripts/run_evaluation.py --provider exa --provider brave
"""

import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import typer
from rich.console import Console

from src.main import run_evaluation
from src.query_generator import QueryCategory, get_all_categories

console = Console()
app = typer.Typer(
    name="exa-eval",
    help="Exa Search Quality Evaluation Pipeline",
    add_completion=False,
)


@app.command()
def run(
    providers: list[str] = typer.Option(
        None,
        "--provider",
        "-p",
        help="Search providers to evaluate (can be repeated)",
    ),
    categories: list[str] = typer.Option(
        None,
        "--category",
        "-c",
        help="Query categories to evaluate (can be repeated)",
    ),
    queries_per_category: int = typer.Option(
        None,
        "--queries",
        "-q",
        help="Number of queries per category",
    ),
):
    """
    Run a search quality evaluation.

    Examples:
        # Run with defaults
        python scripts/run_evaluation.py

        # Evaluate specific categories
        python scripts/run_evaluation.py -c company_search -c code_search

        # Custom query count
        python scripts/run_evaluation.py -q 5

        # Multiple providers
        python scripts/run_evaluation.py -p exa -p brave
    """
    # Validate categories
    if categories:
        valid_categories = [c.value for c in get_all_categories()]
        for cat in categories:
            if cat not in valid_categories:
                console.print(f"[red]Invalid category:[/] {cat}")
                console.print(f"Valid categories: {', '.join(valid_categories)}")
                raise typer.Exit(1)

    # Validate providers
    valid_providers = ["exa", "brave"]
    if providers:
        for provider in providers:
            if provider not in valid_providers:
                console.print(f"[red]Invalid provider:[/] {provider}")
                console.print(f"Valid providers: {', '.join(valid_providers)}")
                raise typer.Exit(1)

    # Run evaluation
    try:
        result = asyncio.run(
            run_evaluation(
                providers=providers or None,
                categories=categories or None,
                queries_per_category=queries_per_category,
            )
        )

        # Exit with error if there were alerts
        if hasattr(result, "alerts") and result.alerts:
            raise typer.Exit(1)

    except KeyboardInterrupt:
        console.print("\n[yellow]Evaluation cancelled.[/]")
        raise typer.Exit(130)
    except Exception as e:
        console.print(f"[red]Evaluation failed:[/] {e}")
        raise typer.Exit(1)


@app.command()
def categories():
    """List available query categories."""
    console.print("\n[bold]Available Query Categories[/]\n")

    for cat in get_all_categories():
        from src.query_generator import get_category_config

        config = get_category_config(cat)
        console.print(f"[cyan]{cat.value}[/]")
        console.print(f"  {config.description}")
        console.print(f"  Queries: {len(config.queries)}")
        console.print()


@app.command()
def providers():
    """List available search providers."""
    console.print("\n[bold]Available Search Providers[/]\n")
    console.print("[cyan]exa[/] - Exa Search API (required)")
    console.print("[cyan]brave[/] - Brave Search API (optional)")


if __name__ == "__main__":
    app()

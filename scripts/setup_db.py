#!/usr/bin/env python3
"""
Database initialization script.

Usage:
    python scripts/setup_db.py
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from rich.console import Console

from src.config import settings
from src.storage import EvaluationStore

console = Console()


def main():
    """Initialize the database."""
    console.print("\n[bold]Exa Search Quality Evaluation - Database Setup[/]\n")

    db_path = settings.database_path
    console.print(f"Database path: [cyan]{db_path}[/]")

    # Ensure directory exists
    db_path.parent.mkdir(parents=True, exist_ok=True)

    # Initialize store (creates tables)
    store = EvaluationStore(database_path=db_path)

    console.print("[green]✓[/] Database initialized successfully!")
    console.print(f"\nTables created in: {db_path}")

    # Verify tables
    from sqlalchemy import inspect

    inspector = inspect(store.engine)
    tables = inspector.get_table_names()

    console.print("\n[bold]Tables:[/]")
    for table in tables:
        columns = inspector.get_columns(table)
        console.print(f"  [cyan]{table}[/] ({len(columns)} columns)")


if __name__ == "__main__":
    main()

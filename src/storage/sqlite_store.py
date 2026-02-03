"""
SQLite-based storage for evaluation results.
Supports async operations using aiosqlite.
"""

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, desc, select
from sqlalchemy.orm import Session, sessionmaker

from ..config import settings
from ..evaluator.schemas import (
    CategoryMetrics,
    EvaluationRun,
    ProviderMetrics,
    QueryEvaluation,
    RegressionAlert,
)
from .models import (
    AlertModel,
    Base,
    CategoryMetricsModel,
    EvaluationRunModel,
    ProviderMetricsModel,
    QueryEvaluationModel,
)


class EvaluationStore:
    """SQLite-based storage for evaluation data."""

    def __init__(self, database_path: Path | None = None):
        """Initialize the store."""
        self.database_path = database_path or settings.database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)

        database_url = f"sqlite:///{self.database_path}"
        self.engine = create_engine(database_url, echo=False)
        self.SessionLocal = sessionmaker(bind=self.engine)

        # Create tables if they don't exist
        Base.metadata.create_all(self.engine)

    def get_session(self) -> Session:
        """Get a database session."""
        return self.SessionLocal()

    # =========================================================================
    # Save Methods
    # =========================================================================

    def save_evaluation_run(self, run: EvaluationRun) -> None:
        """Save a complete evaluation run."""
        with self.get_session() as session:
            # Save run
            run_model = EvaluationRunModel(
                run_id=run.run_id,
                started_at=run.started_at,
                completed_at=run.completed_at,
                providers=run.providers,
                categories=run.categories,
                queries_per_category=run.queries_per_category,
                total_queries=run.total_queries,
                config=run.config,
            )
            session.add(run_model)

            # Save query evaluations
            for qe in run.query_evaluations:
                qe_model = QueryEvaluationModel(
                    run_id=run.run_id,
                    query_id=qe.query_id,
                    query=qe.query,
                    category=qe.category,
                    provider=qe.provider,
                    mean_relevance=qe.mean_relevance,
                    top_3_precision=qe.top_3_precision,
                    latency_ms=qe.latency_ms,
                    num_results=qe.num_results,
                    timestamp=qe.timestamp,
                    error=qe.error,
                    result_evaluations=[re.model_dump() for re in qe.result_evaluations],
                )
                session.add(qe_model)

            # Save provider metrics
            for provider, metrics in run.provider_metrics.items():
                pm_model = ProviderMetricsModel(
                    run_id=run.run_id,
                    provider=provider,
                    overall_relevance=metrics.overall_relevance,
                    overall_top_3_precision=metrics.overall_top_3_precision,
                    mean_latency_ms=metrics.mean_latency_ms,
                    category_scores=metrics.category_scores,
                    num_queries_evaluated=metrics.num_queries_evaluated,
                    success_rate=metrics.success_rate,
                    timestamp=metrics.timestamp,
                )
                session.add(pm_model)

            # Save category metrics
            for cm in run.category_metrics:
                cm_model = CategoryMetricsModel(
                    run_id=run.run_id,
                    category=cm.category,
                    provider=cm.provider,
                    num_queries=cm.num_queries,
                    mean_relevance=cm.mean_relevance,
                    std_relevance=cm.std_relevance,
                    mean_top_3_precision=cm.mean_top_3_precision,
                    mean_latency_ms=cm.mean_latency_ms,
                    success_rate=cm.success_rate,
                    timestamp=cm.timestamp,
                )
                session.add(cm_model)

            session.commit()

    def save_alert(self, alert: RegressionAlert) -> None:
        """Save a regression alert."""
        with self.get_session() as session:
            alert_model = AlertModel(
                run_id=alert.run_id,
                alert_id=alert.alert_id,
                alert_type=alert.alert_type,
                provider=alert.provider,
                category=alert.category,
                current_value=alert.current_value,
                baseline_value=alert.baseline_value,
                change_percent=alert.change_percent,
                threshold_percent=alert.threshold_percent,
                message=alert.message,
                timestamp=alert.timestamp,
            )
            session.add(alert_model)
            session.commit()

    # =========================================================================
    # Query Methods
    # =========================================================================

    def get_recent_runs(self, limit: int = 10) -> list[dict[str, Any]]:
        """Get recent evaluation runs."""
        with self.get_session() as session:
            stmt = (
                select(EvaluationRunModel)
                .order_by(desc(EvaluationRunModel.started_at))
                .limit(limit)
            )
            runs = session.execute(stmt).scalars().all()

            return [
                {
                    "run_id": r.run_id,
                    "started_at": r.started_at,
                    "completed_at": r.completed_at,
                    "providers": r.providers,
                    "categories": r.categories,
                    "total_queries": r.total_queries,
                }
                for r in runs
            ]

    def get_provider_metrics_history(
        self,
        provider: str,
        days: int = 30,
    ) -> list[ProviderMetrics]:
        """Get historical provider metrics."""
        with self.get_session() as session:
            cutoff = datetime.utcnow() - timedelta(days=days)
            stmt = (
                select(ProviderMetricsModel)
                .where(ProviderMetricsModel.provider == provider)
                .where(ProviderMetricsModel.timestamp >= cutoff)
                .order_by(ProviderMetricsModel.timestamp)
            )
            results = session.execute(stmt).scalars().all()

            return [
                ProviderMetrics(
                    provider=r.provider,
                    overall_relevance=r.overall_relevance,
                    overall_top_3_precision=r.overall_top_3_precision,
                    mean_latency_ms=r.mean_latency_ms,
                    category_scores=r.category_scores or {},
                    num_queries_evaluated=r.num_queries_evaluated,
                    success_rate=r.success_rate,
                    timestamp=r.timestamp,
                )
                for r in results
            ]

    def get_category_metrics_history(
        self,
        category: str,
        provider: str,
        days: int = 30,
    ) -> list[CategoryMetrics]:
        """Get historical category metrics."""
        with self.get_session() as session:
            cutoff = datetime.utcnow() - timedelta(days=days)
            stmt = (
                select(CategoryMetricsModel)
                .where(CategoryMetricsModel.category == category)
                .where(CategoryMetricsModel.provider == provider)
                .where(CategoryMetricsModel.timestamp >= cutoff)
                .order_by(CategoryMetricsModel.timestamp)
            )
            results = session.execute(stmt).scalars().all()

            return [
                CategoryMetrics(
                    category=r.category,
                    provider=r.provider,
                    num_queries=r.num_queries,
                    mean_relevance=r.mean_relevance,
                    std_relevance=r.std_relevance,
                    mean_top_3_precision=r.mean_top_3_precision,
                    mean_latency_ms=r.mean_latency_ms,
                    success_rate=r.success_rate,
                    timestamp=r.timestamp,
                )
                for r in results
            ]

    def get_baseline_metrics(
        self,
        provider: str,
        days: int = 7,
    ) -> dict[str, float]:
        """Get baseline metrics for regression detection."""
        metrics_history = self.get_provider_metrics_history(provider, days=days)

        if not metrics_history:
            return {}

        return {
            "mean_relevance": sum(m.overall_relevance for m in metrics_history)
            / len(metrics_history),
            "mean_top_3_precision": sum(m.overall_top_3_precision for m in metrics_history)
            / len(metrics_history),
            "mean_latency_ms": sum(m.mean_latency_ms for m in metrics_history)
            / len(metrics_history),
        }

    def get_alerts(self, days: int = 7) -> list[dict[str, Any]]:
        """Get recent alerts."""
        with self.get_session() as session:
            cutoff = datetime.utcnow() - timedelta(days=days)
            stmt = (
                select(AlertModel)
                .where(AlertModel.timestamp >= cutoff)
                .order_by(desc(AlertModel.timestamp))
            )
            alerts = session.execute(stmt).scalars().all()

            return [
                {
                    "alert_id": a.alert_id,
                    "alert_type": a.alert_type,
                    "provider": a.provider,
                    "category": a.category,
                    "current_value": a.current_value,
                    "baseline_value": a.baseline_value,
                    "change_percent": a.change_percent,
                    "message": a.message,
                    "timestamp": a.timestamp,
                }
                for a in alerts
            ]

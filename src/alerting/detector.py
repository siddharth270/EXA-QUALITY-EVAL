"""
Regression detection for search quality metrics.
"""

from datetime import datetime
from uuid import uuid4

from ..config import settings
from ..evaluator.schemas import ProviderMetrics, RegressionAlert
from ..storage import EvaluationStore


class RegressionDetector:
    """Detects quality regressions by comparing against historical baselines."""

    def __init__(
        self,
        store: EvaluationStore,
        threshold_percent: float | None = None,
        baseline_days: int = 7,
    ):
        """
        Initialize the detector.

        Args:
            store: Evaluation store for historical data
            threshold_percent: Alert threshold (percentage drop)
            baseline_days: Number of days to use for baseline
        """
        self.store = store
        self.threshold_percent = threshold_percent or settings.alert_threshold_percent
        self.baseline_days = baseline_days

    def detect_regressions(
        self,
        current_metrics: dict[str, ProviderMetrics],
        run_id: str,
    ) -> list[RegressionAlert]:
        """
        Detect regressions in current metrics compared to baseline.

        Args:
            current_metrics: Current provider metrics
            run_id: Current evaluation run ID

        Returns:
            List of detected regression alerts
        """
        alerts = []

        for provider, metrics in current_metrics.items():
            # Get baseline for this provider
            baseline = self.store.get_baseline_metrics(
                provider=provider,
                days=self.baseline_days,
            )

            if not baseline:
                # No baseline data, skip
                continue

            # Check overall relevance
            if "mean_relevance" in baseline:
                alert = self._check_metric(
                    metric_name="overall_relevance",
                    current_value=metrics.overall_relevance,
                    baseline_value=baseline["mean_relevance"],
                    provider=provider,
                    run_id=run_id,
                )
                if alert:
                    alerts.append(alert)

            # Check top-3 precision
            if "mean_top_3_precision" in baseline:
                alert = self._check_metric(
                    metric_name="top_3_precision",
                    current_value=metrics.overall_top_3_precision,
                    baseline_value=baseline["mean_top_3_precision"],
                    provider=provider,
                    run_id=run_id,
                )
                if alert:
                    alerts.append(alert)

            # Check latency (increase is bad)
            if "mean_latency_ms" in baseline:
                alert = self._check_latency(
                    current_value=metrics.mean_latency_ms,
                    baseline_value=baseline["mean_latency_ms"],
                    provider=provider,
                    run_id=run_id,
                )
                if alert:
                    alerts.append(alert)

        return alerts

    def _check_metric(
        self,
        metric_name: str,
        current_value: float,
        baseline_value: float,
        provider: str,
        run_id: str,
        category: str | None = None,
    ) -> RegressionAlert | None:
        """Check if a metric has regressed (dropped)."""
        if baseline_value == 0:
            return None

        change_percent = ((current_value - baseline_value) / baseline_value) * 100

        # Negative change means regression
        if change_percent < -self.threshold_percent:
            return RegressionAlert(
                alert_id=f"alert_{uuid4().hex[:8]}",
                alert_type="score_drop",
                provider=provider,
                category=category,
                current_value=current_value,
                baseline_value=baseline_value,
                change_percent=change_percent,
                threshold_percent=self.threshold_percent,
                message=f"⚠️ {provider} {metric_name} dropped by {abs(change_percent):.1f}% "
                f"(from {baseline_value:.2f} to {current_value:.2f})",
                timestamp=datetime.utcnow(),
                run_id=run_id,
            )

        return None

    def _check_latency(
        self,
        current_value: float,
        baseline_value: float,
        provider: str,
        run_id: str,
    ) -> RegressionAlert | None:
        """Check if latency has increased significantly."""
        if baseline_value == 0:
            return None

        change_percent = ((current_value - baseline_value) / baseline_value) * 100

        # Positive change means latency increased (bad)
        if change_percent > self.threshold_percent * 2:  # Use 2x threshold for latency
            return RegressionAlert(
                alert_id=f"alert_{uuid4().hex[:8]}",
                alert_type="latency_spike",
                provider=provider,
                category=None,
                current_value=current_value,
                baseline_value=baseline_value,
                change_percent=change_percent,
                threshold_percent=self.threshold_percent * 2,
                message=f"⚠️ {provider} latency increased by {change_percent:.1f}% "
                f"(from {baseline_value:.0f}ms to {current_value:.0f}ms)",
                timestamp=datetime.utcnow(),
                run_id=run_id,
            )

        return None

    def check_win_rate(
        self,
        win_rates: dict[str, dict],
        provider: str,
        run_id: str,
        min_win_rate: float = 0.5,
    ) -> RegressionAlert | None:
        """Check if win rate has dropped below threshold."""
        if provider not in win_rates:
            return None

        win_rate = win_rates[provider].get("win_rate", 0.0)

        if win_rate < min_win_rate:
            return RegressionAlert(
                alert_id=f"alert_{uuid4().hex[:8]}",
                alert_type="win_rate_drop",
                provider=provider,
                category=None,
                current_value=win_rate,
                baseline_value=min_win_rate,
                change_percent=(win_rate - min_win_rate) / min_win_rate * 100,
                threshold_percent=(1 - min_win_rate) * 100,
                message=f"⚠️ {provider} win rate is {win_rate:.1%}, below threshold of {min_win_rate:.1%}",
                timestamp=datetime.utcnow(),
                run_id=run_id,
            )

        return None

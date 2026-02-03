"""
Slack notifications for evaluation alerts.
"""

import json
from datetime import datetime
from typing import Any

import httpx

from ..config import settings
from ..evaluator.schemas import ProviderMetrics, RegressionAlert


class SlackNotifier:
    """Send notifications to Slack."""

    def __init__(self, webhook_url: str | None = None):
        """Initialize the notifier."""
        self.webhook_url = webhook_url or settings.slack_webhook_url
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        """Lazy initialization of HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=10)
        return self._client

    @property
    def enabled(self) -> bool:
        """Check if Slack notifications are enabled."""
        return bool(self.webhook_url)

    async def send_alert(self, alert: RegressionAlert) -> bool:
        """
        Send a regression alert to Slack.

        Args:
            alert: The alert to send

        Returns:
            True if sent successfully
        """
        if not self.enabled:
            return False

        # Build alert message
        color = "#ff0000" if alert.change_percent < -15 else "#ffa500"

        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "🚨 Search Quality Alert",
                    "emoji": True,
                },
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": alert.message,
                },
            },
            {
                "type": "section",
                "fields": [
                    {
                        "type": "mrkdwn",
                        "text": f"*Provider:*\n{alert.provider}",
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*Alert Type:*\n{alert.alert_type}",
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*Current:*\n{alert.current_value:.2f}",
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*Baseline:*\n{alert.baseline_value:.2f}",
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*Change:*\n{alert.change_percent:+.1f}%",
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*Run ID:*\n`{alert.run_id}`",
                    },
                ],
            },
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": f"⏰ {alert.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}",
                    }
                ],
            },
        ]

        payload = {
            "attachments": [
                {
                    "color": color,
                    "blocks": blocks,
                }
            ]
        }

        return await self._send(payload)

    async def send_summary(
        self,
        run_id: str,
        provider_metrics: dict[str, ProviderMetrics],
        win_rates: dict[str, dict] | None = None,
        alerts: list[RegressionAlert] | None = None,
    ) -> bool:
        """
        Send an evaluation summary to Slack.

        Args:
            run_id: Evaluation run ID
            provider_metrics: Metrics for each provider
            win_rates: Win rates between providers
            alerts: Any alerts generated

        Returns:
            True if sent successfully
        """
        if not self.enabled:
            return False

        # Determine overall status
        if alerts:
            status_emoji = "🔴"
            status_text = f"{len(alerts)} alert(s) detected"
        else:
            status_emoji = "🟢"
            status_text = "All metrics healthy"

        # Build provider summary
        provider_lines = []
        for provider, metrics in provider_metrics.items():
            provider_lines.append(
                f"*{provider}*: Relevance {metrics.overall_relevance:.2f} | "
                f"Top-3 {metrics.overall_top_3_precision:.1%} | "
                f"Latency {metrics.mean_latency_ms:.0f}ms"
            )

        # Build win rate summary
        win_rate_lines = []
        if win_rates:
            for provider, wr in win_rates.items():
                win_rate_lines.append(
                    f"*{provider}*: {wr['wins']}W / {wr['losses']}L / {wr['ties']}T "
                    f"({wr['win_rate']:.1%})"
                )

        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"{status_emoji} Evaluation Complete",
                    "emoji": True,
                },
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Run ID:* `{run_id}`\n*Status:* {status_text}",
                },
            },
            {"type": "divider"},
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "*Provider Metrics*\n" + "\n".join(provider_lines),
                },
            },
        ]

        if win_rate_lines:
            blocks.append(
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": "*Win Rates*\n" + "\n".join(win_rate_lines),
                    },
                }
            )

        blocks.append(
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": f"⏰ {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}",
                    }
                ],
            }
        )

        payload = {
            "attachments": [
                {
                    "color": "#ff0000" if alerts else "#36a64f",
                    "blocks": blocks,
                }
            ]
        }

        return await self._send(payload)

    async def _send(self, payload: dict[str, Any]) -> bool:
        """Send payload to Slack webhook."""
        try:
            response = await self.client.post(
                self.webhook_url,
                json=payload,
                headers={"Content-Type": "application/json"},
            )
            return response.status_code == 200
        except Exception as e:
            print(f"Failed to send Slack notification: {e}")
            return False

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

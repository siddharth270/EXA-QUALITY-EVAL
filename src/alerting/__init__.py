"""Alerting module for regression detection and notifications."""

from .detector import RegressionDetector
from .slack import SlackNotifier

__all__ = [
    "RegressionDetector",
    "SlackNotifier",
]

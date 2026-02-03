"""
SQLAlchemy models for evaluation data persistence.
"""

from datetime import datetime

from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    """Base class for all models."""

    pass


class EvaluationRunModel(Base):
    """Model for evaluation runs."""

    __tablename__ = "evaluation_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(100), unique=True, nullable=False, index=True)
    started_at = Column(DateTime, nullable=False)
    completed_at = Column(DateTime, nullable=True)
    providers = Column(JSON, nullable=False)  # List of provider names
    categories = Column(JSON, nullable=False)  # List of category names
    queries_per_category = Column(Integer, nullable=False)
    total_queries = Column(Integer, nullable=False)
    config = Column(JSON, nullable=True)

    # Relationships
    query_evaluations = relationship(
        "QueryEvaluationModel",
        back_populates="run",
        cascade="all, delete-orphan",
    )
    provider_metrics = relationship(
        "ProviderMetricsModel",
        back_populates="run",
        cascade="all, delete-orphan",
    )
    category_metrics = relationship(
        "CategoryMetricsModel",
        back_populates="run",
        cascade="all, delete-orphan",
    )
    alerts = relationship(
        "AlertModel",
        back_populates="run",
        cascade="all, delete-orphan",
    )


class QueryEvaluationModel(Base):
    """Model for individual query evaluations."""

    __tablename__ = "query_evaluations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(100), ForeignKey("evaluation_runs.run_id"), nullable=False, index=True)
    query_id = Column(String(200), nullable=False, index=True)
    query = Column(Text, nullable=False)
    category = Column(String(50), nullable=False, index=True)
    provider = Column(String(50), nullable=False, index=True)
    mean_relevance = Column(Float, nullable=False)
    top_3_precision = Column(Float, nullable=False)
    latency_ms = Column(Float, nullable=False)
    num_results = Column(Integer, nullable=False)
    timestamp = Column(DateTime, nullable=False)
    error = Column(Text, nullable=True)
    result_evaluations = Column(JSON, nullable=True)  # Store as JSON

    # Relationship
    run = relationship("EvaluationRunModel", back_populates="query_evaluations")


class ProviderMetricsModel(Base):
    """Model for provider-level metrics."""

    __tablename__ = "provider_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(100), ForeignKey("evaluation_runs.run_id"), nullable=False, index=True)
    provider = Column(String(50), nullable=False, index=True)
    overall_relevance = Column(Float, nullable=False)
    overall_top_3_precision = Column(Float, nullable=False)
    mean_latency_ms = Column(Float, nullable=False)
    category_scores = Column(JSON, nullable=True)
    num_queries_evaluated = Column(Integer, nullable=False)
    success_rate = Column(Float, nullable=False)
    timestamp = Column(DateTime, nullable=False)

    # Relationship
    run = relationship("EvaluationRunModel", back_populates="provider_metrics")


class CategoryMetricsModel(Base):
    """Model for category-level metrics."""

    __tablename__ = "category_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(100), ForeignKey("evaluation_runs.run_id"), nullable=False, index=True)
    category = Column(String(50), nullable=False, index=True)
    provider = Column(String(50), nullable=False, index=True)
    num_queries = Column(Integer, nullable=False)
    mean_relevance = Column(Float, nullable=False)
    std_relevance = Column(Float, nullable=False)
    mean_top_3_precision = Column(Float, nullable=False)
    mean_latency_ms = Column(Float, nullable=False)
    success_rate = Column(Float, nullable=False)
    timestamp = Column(DateTime, nullable=False)

    # Relationship
    run = relationship("EvaluationRunModel", back_populates="category_metrics")


class AlertModel(Base):
    """Model for regression alerts."""

    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(100), ForeignKey("evaluation_runs.run_id"), nullable=False, index=True)
    alert_id = Column(String(100), unique=True, nullable=False)
    alert_type = Column(String(50), nullable=False)
    provider = Column(String(50), nullable=False)
    category = Column(String(50), nullable=True)
    current_value = Column(Float, nullable=False)
    baseline_value = Column(Float, nullable=False)
    change_percent = Column(Float, nullable=False)
    threshold_percent = Column(Float, nullable=False)
    message = Column(Text, nullable=False)
    timestamp = Column(DateTime, nullable=False)

    # Relationship
    run = relationship("EvaluationRunModel", back_populates="alerts")


def create_tables(database_url: str) -> None:
    """Create all database tables."""
    engine = create_engine(database_url, echo=False)
    Base.metadata.create_all(engine)

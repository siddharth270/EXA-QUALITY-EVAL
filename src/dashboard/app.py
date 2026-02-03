"""
Streamlit dashboard for visualizing evaluation results.
"""

import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.storage import EvaluationStore

# Page config
st.set_page_config(
    page_title="Exa Search Quality Dashboard",
    page_icon="🔍",
    layout="wide",
)


@st.cache_resource
def get_store():
    """Get the evaluation store."""
    return EvaluationStore()


def main():
    """Main dashboard."""
    st.title("🔍 Search Quality Evaluation Dashboard")

    store = get_store()

    # Sidebar
    st.sidebar.header("Settings")
    days_range = st.sidebar.slider("Days of history", 7, 90, 30)

    # Recent runs
    st.header("Recent Evaluation Runs")
    recent_runs = store.get_recent_runs(limit=10)

    if not recent_runs:
        st.info("No evaluation runs found. Run an evaluation first!")
        return

    runs_df = pd.DataFrame(recent_runs)
    runs_df["started_at"] = pd.to_datetime(runs_df["started_at"])
    runs_df["providers"] = runs_df["providers"].apply(lambda x: ", ".join(x) if x else "")
    st.dataframe(
        runs_df[["run_id", "started_at", "providers", "total_queries"]],
        use_container_width=True,
        hide_index=True,
    )

    # Provider metrics over time
    st.header("Provider Metrics Over Time")

    providers = ["exa", "brave"]
    selected_provider = st.selectbox("Select Provider", providers)

    metrics_history = store.get_provider_metrics_history(
        provider=selected_provider,
        days=days_range,
    )

    if metrics_history:
        metrics_df = pd.DataFrame([m.model_dump() for m in metrics_history])
        metrics_df["timestamp"] = pd.to_datetime(metrics_df["timestamp"])

        # Relevance chart
        col1, col2 = st.columns(2)

        with col1:
            fig_relevance = px.line(
                metrics_df,
                x="timestamp",
                y="overall_relevance",
                title="Overall Relevance Score",
                markers=True,
            )
            fig_relevance.add_hline(y=4.0, line_dash="dash", line_color="green", annotation_text="Target")
            fig_relevance.update_yaxes(range=[1, 5])
            st.plotly_chart(fig_relevance, use_container_width=True)

        with col2:
            fig_precision = px.line(
                metrics_df,
                x="timestamp",
                y="overall_top_3_precision",
                title="Top-3 Precision",
                markers=True,
            )
            fig_precision.add_hline(y=0.8, line_dash="dash", line_color="green", annotation_text="Target")
            fig_precision.update_yaxes(range=[0, 1], tickformat=".0%")
            st.plotly_chart(fig_precision, use_container_width=True)

        # Latency chart
        fig_latency = px.line(
            metrics_df,
            x="timestamp",
            y="mean_latency_ms",
            title="Mean Latency (ms)",
            markers=True,
        )
        fig_latency.add_hline(y=100, line_dash="dash", line_color="green", annotation_text="Target")
        st.plotly_chart(fig_latency, use_container_width=True)

    else:
        st.warning(f"No historical data found for {selected_provider}")

    # Category breakdown
    st.header("Category Performance")

    categories = ["company_search", "people_search", "code_search", "news_search", "research_papers"]
    category_data = []

    for category in categories:
        cat_metrics = store.get_category_metrics_history(
            category=category,
            provider=selected_provider,
            days=days_range,
        )
        if cat_metrics:
            latest = cat_metrics[-1]
            category_data.append({
                "category": category,
                "relevance": latest.mean_relevance,
                "precision": latest.mean_top_3_precision,
                "latency": latest.mean_latency_ms,
            })

    if category_data:
        cat_df = pd.DataFrame(category_data)

        # Radar chart
        fig_radar = go.Figure()

        fig_radar.add_trace(go.Scatterpolar(
            r=cat_df["relevance"].tolist() + [cat_df["relevance"].iloc[0]],
            theta=cat_df["category"].tolist() + [cat_df["category"].iloc[0]],
            fill="toself",
            name="Relevance",
        ))

        fig_radar.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, 5],
                ),
            ),
            showlegend=True,
            title="Category Relevance Scores",
        )

        st.plotly_chart(fig_radar, use_container_width=True)

        # Bar chart comparison
        fig_bar = px.bar(
            cat_df,
            x="category",
            y="relevance",
            title="Relevance by Category",
            color="relevance",
            color_continuous_scale="RdYlGn",
            range_color=[1, 5],
        )
        st.plotly_chart(fig_bar, use_container_width=True)

    # Alerts
    st.header("Recent Alerts")
    alerts = store.get_alerts(days=days_range)

    if alerts:
        for alert in alerts[:10]:
            with st.expander(f"⚠️ {alert['alert_type']} - {alert['provider']}", expanded=False):
                st.write(f"**Message:** {alert['message']}")
                st.write(f"**Current:** {alert['current_value']:.2f}")
                st.write(f"**Baseline:** {alert['baseline_value']:.2f}")
                st.write(f"**Change:** {alert['change_percent']:+.1f}%")
                st.write(f"**Time:** {alert['timestamp']}")
    else:
        st.success("No recent alerts! 🎉")

    # Footer
    st.markdown("---")
    st.markdown(
        "*Exa Search Quality Evaluation Pipeline* | "
        "[GitHub](https://github.com/YOUR_USERNAME/exa-quality-eval)"
    )


if __name__ == "__main__":
    main()

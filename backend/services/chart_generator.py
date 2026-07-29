"""
Chart Generator — produces Plotly JSON specs for client-side rendering.

Each function returns a dict with 'data' and 'layout' keys
compatible with Plotly.js's Plotly.newPlot(element, data, layout).
"""

import logging
from typing import Any, Dict, List
import json
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from backend.models.schemas import ChartSpec

logger = logging.getLogger(__name__)

# ─── Dark Theme Constants ────────────────────────────────────────

DARK_BG = "#0f1117"
CARD_BG = "#1a1d29"
GRID_COLOR = "#2a2d3a"
TEXT_COLOR = "#e0e0e0"
ACCENT_COLORS = [
    "#6366f1", "#8b5cf6", "#a78bfa", "#c084fc",
    "#f472b6", "#fb7185", "#38bdf8", "#34d399",
    "#fbbf24", "#f97316",
]

DARK_LAYOUT = {
    "paper_bgcolor": DARK_BG,
    "plot_bgcolor": CARD_BG,
    "font": {"color": TEXT_COLOR, "family": "Inter, sans-serif", "size": 12},
    "margin": {"l": 60, "r": 30, "t": 50, "b": 60},
    "xaxis": {"gridcolor": GRID_COLOR, "zerolinecolor": GRID_COLOR},
    "yaxis": {"gridcolor": GRID_COLOR, "zerolinecolor": GRID_COLOR},
    "colorway": ACCENT_COLORS,
}


def generate_all_charts(
    df: pd.DataFrame,
    quality_result: Dict[str, Any],
    eda_result: Dict[str, Any],
) -> List[ChartSpec]:
    """Generate all relevant charts for the dataset."""
    charts: List[ChartSpec] = []

    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    categorical_cols = df.select_dtypes(include=["object", "category"]).columns.tolist()

    # 1. Missing values overview
    charts.append(_missing_values_chart(quality_result))

    # 2. Data type distribution
    charts.append(_data_type_chart(quality_result))

    # 3. Correlation heatmap (if enough numeric columns)
    if len(numeric_cols) >= 2:
        corr_matrix = eda_result.get("correlation_matrix")
        if corr_matrix:
            charts.append(_correlation_heatmap(corr_matrix))

    # 4. Distribution histograms (top 6 numeric columns)
    for col in numeric_cols[:6]:
        charts.append(_distribution_histogram(df, col))

    # 5. Box plots for outlier visualization (top 6 numeric columns)
    if len(numeric_cols) >= 2:
        charts.append(_box_plots(df, numeric_cols[:8]))

    # 6. Categorical bar charts (top 4 categorical columns)
    for col in categorical_cols[:4]:
        if df[col].nunique() <= 20:
            charts.append(_categorical_bar_chart(df, col))

    # 7. Quality score gauge
    charts.append(_quality_gauge(quality_result.get("quality_score", 0)))

    logger.info("Generated %d charts", len(charts))
    return charts


def _missing_values_chart(quality_result: Dict[str, Any]) -> ChartSpec:
    """Horizontal bar chart of missing values per column."""
    null_pcts = quality_result.get("null_percentages", {})

    # Filter to columns with missing values and sort
    cols_with_missing = {k: v for k, v in null_pcts.items() if v > 0}
    sorted_cols = sorted(cols_with_missing.items(), key=lambda x: x[1], reverse=True)

    if not sorted_cols:
        # No missing values — show a congratulatory chart
        columns = ["All Columns"]
        values = [0]
    else:
        columns = [item[0] for item in sorted_cols[:15]]
        values = [item[1] for item in sorted_cols[:15]]

    fig = go.Figure(go.Bar(
        y=columns,
        x=values,
        orientation="h",
        marker=dict(
            color=values,
            colorscale=[[0, "#34d399"], [0.5, "#fbbf24"], [1, "#fb7185"]],
        ),
        text=[f"{v:.1f}%" for v in values],
        textposition="auto",
    ))

    layout = {**DARK_LAYOUT, "title": "Missing Values by Column (%)", "yaxis": {**DARK_LAYOUT["yaxis"], "autorange": "reversed"}}
    fig.update_layout(**layout)

    return ChartSpec(
        chart_id="missing_values",
        title="Missing Values",
        chart_type="bar",
        description="Percentage of missing values in each column",
        plotly_json = json.loads(fig.to_json()),
        plotly_data=fig.to_dict()["data"],
        plotly_layout=fig.to_dict()["layout"],
    )


def _data_type_chart(quality_result: Dict[str, Any]) -> ChartSpec:
    """Donut chart of column data types."""
    type_summary = quality_result.get("type_summary", {})

    labels = list(type_summary.keys())
    values = list(type_summary.values())

    fig = go.Figure(go.Pie(
        labels=labels,
        values=values,
        hole=0.5,
        marker=dict(colors=ACCENT_COLORS[:len(labels)]),
        textinfo="label+value",
        textfont=dict(size=12),
    ))

    layout = {**DARK_LAYOUT, "title": "Column Data Types", "showlegend": True}
    fig.update_layout(**layout)

    return ChartSpec(
        chart_id="data_types",
        title="Data Types",
        chart_type="pie",
        description="Distribution of column data types",
        plotly_json = json.loads(fig.to_json()),
        plotly_data=fig.to_dict()["data"],
        plotly_layout=fig.to_dict()["layout"],
    )


def _correlation_heatmap(corr_matrix: Dict[str, Dict[str, float]]) -> ChartSpec:
    """Correlation heatmap."""
    cols = list(corr_matrix.keys())
    z_values = [[corr_matrix[c1].get(c2, 0) for c2 in cols] for c1 in cols]

    fig = go.Figure(go.Heatmap(
        z=z_values,
        x=cols,
        y=cols,
        colorscale="RdBu_r",
        zmid=0,
        text=[[f"{v:.2f}" for v in row] for row in z_values],
        texttemplate="%{text}",
        textfont={"size": 10},
        colorbar=dict(title="Correlation"),
    ))

    layout = {
        **DARK_LAYOUT,
        "title": "Feature Correlation Matrix",
        "xaxis": {**DARK_LAYOUT["xaxis"], "tickangle": 45},
    }
    fig.update_layout(**layout)

    return ChartSpec(
        chart_id="correlation_heatmap",
        title="Correlation Matrix",
        chart_type="heatmap",
        description="Pearson correlation between numeric features",
        plotly_json = json.loads(fig.to_json()),
        plotly_data=fig.to_dict()["data"],
        plotly_layout=fig.to_dict()["layout"],
    )


def _distribution_histogram(df: pd.DataFrame, column: str) -> ChartSpec:
    """Histogram with KDE-like overlay for a single numeric column."""
    series = df[column].dropna()

    fig = go.Figure()

    fig.add_trace(go.Histogram(
        x=series,
        nbinsx=30,
        marker=dict(color=ACCENT_COLORS[0], line=dict(width=0.5, color=CARD_BG)),
        opacity=0.8,
        name="Frequency",
    ))

    layout = {
        **DARK_LAYOUT,
        "title": f"Distribution: {column}",
        "xaxis": {**DARK_LAYOUT["xaxis"], "title": column},
        "yaxis": {**DARK_LAYOUT["yaxis"], "title": "Count"},
        "bargap": 0.05,
    }
    fig.update_layout(**layout)

    return ChartSpec(
        chart_id=f"dist_{column}",
        title=f"Distribution: {column}",
        chart_type="histogram",
        description=f"Frequency distribution of {column}",
        plotly_json = json.loads(fig.to_json()),
        plotly_data=fig.to_dict()["data"],
        plotly_layout=fig.to_dict()["layout"],
    )


def _box_plots(df: pd.DataFrame, columns: List[str]) -> ChartSpec:
    """Box plots for multiple numeric columns."""
    fig = go.Figure()

    for i, col in enumerate(columns):
        series = df[col].dropna()
        fig.add_trace(go.Box(
            y=series,
            name=col,
            marker_color=ACCENT_COLORS[i % len(ACCENT_COLORS)],
            boxmean="sd",
        ))

    layout = {
        **DARK_LAYOUT,
        "title": "Numeric Feature Distributions (Box Plot)",
        "yaxis": {**DARK_LAYOUT["yaxis"], "title": "Value"},
    }
    fig.update_layout(**layout)

    return ChartSpec(
        chart_id="box_plots",
        title="Box Plots",
        chart_type="box",
        description="Box plots showing quartiles and outliers for numeric features",
        plotly_json = json.loads(fig.to_json()),
        plotly_data=fig.to_dict()["data"],
        plotly_layout=fig.to_dict()["layout"],
    )


def _categorical_bar_chart(df: pd.DataFrame, column: str) -> ChartSpec:
    """Bar chart for categorical column value counts."""
    value_counts = df[column].value_counts().head(15)

    fig = go.Figure(go.Bar(
        x=value_counts.index.astype(str),
        y=value_counts.values,
        marker=dict(
            color=value_counts.values,
            colorscale=[[0, ACCENT_COLORS[1]], [1, ACCENT_COLORS[0]]],
        ),
        text=value_counts.values,
        textposition="auto",
    ))

    layout = {
        **DARK_LAYOUT,
        "title": f"Top Values: {column}",
        "xaxis": {**DARK_LAYOUT["xaxis"], "title": column, "tickangle": 45},
        "yaxis": {**DARK_LAYOUT["yaxis"], "title": "Count"},
    }
    fig.update_layout(**layout)

    return ChartSpec(
        chart_id=f"cat_{column}",
        title=f"Categories: {column}",
        chart_type="bar",
        description=f"Most frequent values in {column}",
        plotly_json = json.loads(fig.to_json()),
        plotly_data=fig.to_dict()["data"],
        plotly_layout=fig.to_dict()["layout"],
    )


def _quality_gauge(score: float) -> ChartSpec:
    """Gauge chart showing data quality score."""
    color = "#34d399" if score >= 70 else "#fbbf24" if score >= 40 else "#fb7185"

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        title={"text": "Data Quality Score", "font": {"size": 18, "color": TEXT_COLOR}},
        number={"font": {"size": 48, "color": TEXT_COLOR}},
        gauge={
            "axis": {"range": [0, 100], "tickcolor": TEXT_COLOR},
            "bar": {"color": color},
            "bgcolor": CARD_BG,
            "steps": [
                {"range": [0, 40], "color": "rgba(251,113,133,0.2)"},
                {"range": [40, 70], "color": "rgba(251,191,36,0.2)"},
                {"range": [70, 100], "color": "rgba(52,211,153,0.2)"},
            ],
        },
    ))

    layout = {**DARK_LAYOUT, "title": ""}
    fig.update_layout(**layout)

    return ChartSpec(
        chart_id="quality_gauge",
        title="Quality Score",
        chart_type="gauge",
        description="Overall data quality score (0-100)",
        plotly_json = json.loads(fig.to_json()),
        plotly_data=fig.to_dict()["data"],
        plotly_layout=fig.to_dict()["layout"],
    )

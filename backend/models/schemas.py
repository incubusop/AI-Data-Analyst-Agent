"""
Pydantic schemas for API request/response models.

Every API endpoint uses typed models — no raw dicts in route handlers.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ─── Upload ──────────────────────────────────────────────────────────

class ColumnInfo(BaseModel):
    """Metadata for a single column."""
    name: str
    dtype: str
    non_null_count: int
    null_count: int
    null_percentage: float
    unique_count: int
    sample_values: List[Any] = Field(default_factory=list)


class UploadResponse(BaseModel):
    """Returned after successful file upload."""
    analysis_id: str
    filename: str
    rows: int
    columns: int
    file_size_bytes: int
    column_info: List[ColumnInfo]
    preview: List[Dict[str, Any]]
    message: str = "File uploaded successfully"


# ─── Analysis ────────────────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    """Request to start analysis on an uploaded file."""
    analysis_id: str


class AnalysisStatus(BaseModel):
    """Current status of an analysis."""
    analysis_id: str
    status: str
    message: str = ""
    progress: Optional[Dict[str, str]] = None


class AnalysisResponse(BaseModel):
    """Full analysis results."""
    analysis_id: str
    status: str
    filename: str
    rows: int
    columns: int
    data_quality: Optional[Dict[str, Any]] = None
    eda: Optional[Dict[str, Any]] = None
    charts: Optional[List[Dict[str, Any]]] = None
    ml_recommendations: Optional[Dict[str, Any]] = None
    quality_insights: Optional[str] = None
    eda_insights: Optional[str] = None
    viz_insights: Optional[str] = None
    ml_insights: Optional[str] = None
    business_insights: Optional[str] = None
    report: Optional[str] = None


# ─── Data Quality ────────────────────────────────────────────────────

class OutlierInfo(BaseModel):
    """Outlier detection result for a single column."""
    column: str
    count: int
    percentage: float
    lower_bound: float
    upper_bound: float


class DataQualityResult(BaseModel):
    """Python-computed data quality metrics."""
    total_rows: int
    total_columns: int
    missing_cells: int
    missing_percentage: float
    duplicate_rows: int
    duplicate_percentage: float
    column_types: Dict[str, str]
    null_counts: Dict[str, int]
    null_percentages: Dict[str, float]
    outliers: List[OutlierInfo] = Field(default_factory=list)
    quality_score: float = Field(ge=0, le=100)
    type_summary: Dict[str, int] = Field(default_factory=dict)


# ─── EDA ─────────────────────────────────────────────────────────────

class EDAResult(BaseModel):
    """Python-computed exploratory data analysis results."""
    summary_statistics: Dict[str, Dict[str, Any]]
    correlation_matrix: Optional[Dict[str, Dict[str, float]]] = None
    top_correlations: List[Dict[str, Any]] = Field(default_factory=list)
    distributions: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    categorical_summary: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    feature_importance: Optional[Dict[str, float]] = None


# ─── ML ──────────────────────────────────────────────────────────────

class MLResult(BaseModel):
    """Python-computed ML analysis results."""
    problem_type: str  # classification, regression, clustering, unknown
    target_column: Optional[str] = None
    target_stats: Optional[Dict[str, Any]] = None
    feature_count: int
    numeric_features: List[str]
    categorical_features: List[str]
    recommended_algorithms: List[str] = Field(default_factory=list)
    preprocessing_steps: List[str] = Field(default_factory=list)
    evaluation_metrics: List[str] = Field(default_factory=list)
    class_balance: Optional[Dict[str, Any]] = None


# ─── Charts ──────────────────────────────────────────────────────────

class ChartSpec(BaseModel):
    """A single Plotly chart specification."""
    chart_id: str
    title: str
    chart_type: str
    description: str = ""
    plotly_data: List[Dict[str, Any]]
    plotly_layout: Dict[str, Any]


# ─── Chat ────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    """User chat message."""
    analysis_id: str
    message: str = Field(min_length=1, max_length=2000)


class ChatMessage(BaseModel):
    """A single chat message."""
    role: str
    content: str
    created_at: Optional[str] = None


class ChatResponse(BaseModel):
    """AI response to a chat message."""
    response: str
    history: List[ChatMessage] = Field(default_factory=list)


# ─── Report ──────────────────────────────────────────────────────────

class ReportResponse(BaseModel):
    """Generated analysis report."""
    analysis_id: str
    report_markdown: str
    report_html: str


# ─── Health ──────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    """System health check."""
    status: str
    app_name: str
    version: str
    database: str
    llm_configured: bool
    timestamp: str


# ─── Error ───────────────────────────────────────────────────────────

class ErrorResponse(BaseModel):
    """Standard error response."""
    error: str
    detail: Optional[str] = None
    status_code: int = 400

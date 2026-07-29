"""
Data Quality Analyzer — pure Python computation, no LLM.

Computes: missing values, duplicates, data types, null percentages,
outlier detection (IQR), and an overall quality score.
"""

import logging
from typing import Dict, List

import numpy as np
import pandas as pd

from backend.models.schemas import DataQualityResult, OutlierInfo

logger = logging.getLogger(__name__)


def analyze_quality(df: pd.DataFrame) -> DataQualityResult:
    """Run all data quality checks and return structured results."""
    total_rows = len(df)
    total_columns = len(df.columns)
    total_cells = total_rows * total_columns

    # ── Missing Values ───────────────────────────────────────────
    null_counts: Dict[str, int] = {}
    null_percentages: Dict[str, float] = {}
    total_missing = 0

    for col in df.columns:
        n_null = int(df[col].isnull().sum())
        null_counts[col] = n_null
        null_percentages[col] = round(n_null / total_rows * 100, 2) if total_rows > 0 else 0
        total_missing += n_null

    missing_percentage = round(total_missing / total_cells * 100, 2) if total_cells > 0 else 0

    # ── Duplicates ───────────────────────────────────────────────
    duplicate_count = int(df.duplicated().sum())
    duplicate_percentage = round(duplicate_count / total_rows * 100, 2) if total_rows > 0 else 0

    # ── Column Types ─────────────────────────────────────────────
    column_types: Dict[str, str] = {}
    type_summary: Dict[str, int] = {}

    for col in df.columns:
        dtype = str(df[col].dtype)
        if "int" in dtype or "float" in dtype:
            col_type = "numeric"
        elif "datetime" in dtype:
            col_type = "datetime"
        elif "bool" in dtype:
            col_type = "boolean"
        elif "object" in dtype or "string" in dtype:
            # Try to detect if it's actually datetime or numeric stored as string
            col_type = _infer_column_type(df[col])
        else:
            col_type = "other"

        column_types[col] = col_type
        type_summary[col_type] = type_summary.get(col_type, 0) + 1

    # ── Outlier Detection (IQR) ──────────────────────────────────
    outliers: List[OutlierInfo] = []
    numeric_cols = df.select_dtypes(include=[np.number]).columns

    for col in numeric_cols:
        series = df[col].dropna()
        if len(series) < 10:
            continue

        q1 = float(series.quantile(0.25))
        q3 = float(series.quantile(0.75))
        iqr = q3 - q1

        if iqr == 0:
            continue

        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        outlier_mask = (series < lower) | (series > upper)
        outlier_count = int(outlier_mask.sum())

        if outlier_count > 0:
            outliers.append(OutlierInfo(
                column=col,
                count=outlier_count,
                percentage=round(outlier_count / len(series) * 100, 2),
                lower_bound=round(lower, 4),
                upper_bound=round(upper, 4),
            ))

    # ── Quality Score (0–100) ────────────────────────────────────
    quality_score = _compute_quality_score(
        missing_percentage=missing_percentage,
        duplicate_percentage=duplicate_percentage,
        outlier_count=sum(o.count for o in outliers),
        total_rows=total_rows,
    )

    result = DataQualityResult(
        total_rows=total_rows,
        total_columns=total_columns,
        missing_cells=total_missing,
        missing_percentage=missing_percentage,
        duplicate_rows=duplicate_count,
        duplicate_percentage=duplicate_percentage,
        column_types=column_types,
        null_counts=null_counts,
        null_percentages=null_percentages,
        outliers=outliers,
        quality_score=quality_score,
        type_summary=type_summary,
    )

    logger.info("Quality analysis complete: score=%.1f", quality_score)
    return result


def _infer_column_type(series: pd.Series) -> str:
    """Attempt to infer true type from object/string columns."""
    non_null = series.dropna()
    if len(non_null) == 0:
        return "text"

    sample = non_null.head(100)

    # Try numeric
    try:
        pd.to_numeric(sample, errors="raise")
        return "numeric (stored as text)"
    except (ValueError, TypeError):
        pass

    # Try datetime
    try:
        pd.to_datetime(sample, errors="raise")
        return "datetime (stored as text)"
    except (ValueError, TypeError):
        pass

    # Check cardinality for categorical vs text
    unique_ratio = series.nunique() / len(non_null) if len(non_null) > 0 else 1
    if unique_ratio < 0.05 and series.nunique() <= 50:
        return "categorical"

    return "text"


def _compute_quality_score(
    missing_percentage: float,
    duplicate_percentage: float,
    outlier_count: int,
    total_rows: int,
) -> float:
    """
    Compute a 0–100 quality score.

    Weighted penalties:
    - Missing data:  40% weight
    - Duplicates:    30% weight
    - Outliers:      30% weight
    """
    # Missing penalty (0-40 points lost)
    if missing_percentage == 0:
        missing_score = 40
    elif missing_percentage < 5:
        missing_score = 35
    elif missing_percentage < 15:
        missing_score = 25
    elif missing_percentage < 30:
        missing_score = 15
    else:
        missing_score = 5

    # Duplicate penalty (0-30 points lost)
    if duplicate_percentage == 0:
        dup_score = 30
    elif duplicate_percentage < 5:
        dup_score = 25
    elif duplicate_percentage < 15:
        dup_score = 15
    else:
        dup_score = 5

    # Outlier penalty (0-30 points lost)
    outlier_pct = (outlier_count / total_rows * 100) if total_rows > 0 else 0
    if outlier_pct == 0:
        outlier_score = 30
    elif outlier_pct < 5:
        outlier_score = 25
    elif outlier_pct < 15:
        outlier_score = 15
    else:
        outlier_score = 5

    score = float(missing_score + dup_score + outlier_score)
    return round(min(max(score, 0), 100), 1)

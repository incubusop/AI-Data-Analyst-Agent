"""
Statistical Analyzer — pure Python EDA computation, no LLM.

Computes: summary statistics, correlation matrix, top correlations,
distribution metrics (skewness, kurtosis), categorical summaries,
and basic feature importance.
"""

import logging
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.feature_selection import mutual_info_classif, mutual_info_regression

from backend.models.schemas import EDAResult

logger = logging.getLogger(__name__)


def analyze_statistics(df: pd.DataFrame) -> EDAResult:
    """Run full exploratory data analysis and return structured results."""

    numeric_df = df.select_dtypes(include=[np.number])
    categorical_df = df.select_dtypes(include=["object", "category", "bool"])

    # ── Summary Statistics ───────────────────────────────────────
    summary_stats = _compute_summary_statistics(df, numeric_df)

    # ── Correlation Matrix ───────────────────────────────────────
    corr_matrix = None
    top_correlations: List[Dict[str, Any]] = []

    if len(numeric_df.columns) >= 2:
        corr_matrix = _compute_correlation_matrix(numeric_df)
        top_correlations = _extract_top_correlations(numeric_df, limit=15)

    # ── Distribution Analysis ────────────────────────────────────
    distributions = _analyze_distributions(numeric_df)

    # ── Categorical Summary ──────────────────────────────────────
    categorical_summary = _analyze_categoricals(categorical_df)

    # ── Feature Importance ───────────────────────────────────────
    feature_importance = _estimate_feature_importance(df, numeric_df)

    result = EDAResult(
        summary_statistics=summary_stats,
        correlation_matrix=corr_matrix,
        top_correlations=top_correlations,
        distributions=distributions,
        categorical_summary=categorical_summary,
        feature_importance=feature_importance,
    )

    logger.info("EDA complete: %d numeric, %d categorical columns",
                len(numeric_df.columns), len(categorical_df.columns))
    return result


def _compute_summary_statistics(
    df: pd.DataFrame, numeric_df: pd.DataFrame
) -> Dict[str, Dict[str, Any]]:
    """Compute per-column summary statistics."""
    stats: Dict[str, Dict[str, Any]] = {}

    for col in df.columns:
        col_stats: Dict[str, Any] = {
            "dtype": str(df[col].dtype),
            "count": int(df[col].count()),
            "missing": int(df[col].isnull().sum()),
            "unique": int(df[col].nunique()),
        }

        if col in numeric_df.columns:
            series = numeric_df[col].dropna()
            if len(series) > 0:
                desc = series.describe()
                col_stats.update({
                    "mean": _safe_round(desc.get("mean")),
                    "std": _safe_round(desc.get("std")),
                    "min": _safe_round(desc.get("min")),
                    "25%": _safe_round(desc.get("25%")),
                    "50%": _safe_round(desc.get("50%")),
                    "75%": _safe_round(desc.get("75%")),
                    "max": _safe_round(desc.get("max")),
                })
        else:
            # Categorical stats
            series = df[col].dropna()
            if len(series) > 0:
                value_counts = series.value_counts()
                col_stats["top_value"] = str(value_counts.index[0])
                col_stats["top_frequency"] = int(value_counts.iloc[0])

        stats[col] = col_stats

    return stats


def _compute_correlation_matrix(
    numeric_df: pd.DataFrame
) -> Dict[str, Dict[str, float]]:
    """Compute Pearson correlation matrix."""
    corr = numeric_df.corr(method="pearson")
    # Convert to nested dict with rounded values
    result: Dict[str, Dict[str, float]] = {}
    for col in corr.columns:
        result[col] = {}
        for idx in corr.index:
            val = corr.loc[idx, col]
            result[col][idx] = round(float(val), 4) if not pd.isna(val) else 0.0
    return result


def _extract_top_correlations(
    numeric_df: pd.DataFrame, limit: int = 15
) -> List[Dict[str, Any]]:
    """Extract the strongest correlations (excluding self-correlation)."""
    corr = numeric_df.corr(method="pearson")
    pairs = []

    for i in range(len(corr.columns)):
        for j in range(i + 1, len(corr.columns)):
            col_a = corr.columns[i]
            col_b = corr.columns[j]
            val = corr.iloc[i, j]
            if not pd.isna(val):
                pairs.append({
                    "feature_a": col_a,
                    "feature_b": col_b,
                    "correlation": round(float(val), 4),
                    "strength": _correlation_strength(abs(val)),
                })

    # Sort by absolute correlation descending
    pairs.sort(key=lambda x: abs(x["correlation"]), reverse=True)
    return pairs[:limit]


def _correlation_strength(abs_corr: float) -> str:
    """Classify correlation strength."""
    if abs_corr >= 0.8:
        return "very strong"
    elif abs_corr >= 0.6:
        return "strong"
    elif abs_corr >= 0.4:
        return "moderate"
    elif abs_corr >= 0.2:
        return "weak"
    return "negligible"


def _analyze_distributions(
    numeric_df: pd.DataFrame
) -> Dict[str, Dict[str, Any]]:
    """Compute distribution metrics for numeric columns."""
    distributions: Dict[str, Dict[str, Any]] = {}

    for col in numeric_df.columns:
        series = numeric_df[col].dropna()
        if len(series) < 5:
            continue

        skew = float(series.skew())
        kurt = float(series.kurtosis())

        distributions[col] = {
            "skewness": round(skew, 4),
            "kurtosis": round(kurt, 4),
            "is_normal": abs(skew) < 0.5 and abs(kurt) < 1.0,
            "skew_direction": "right" if skew > 0.5 else ("left" if skew < -0.5 else "symmetric"),
            "range": round(float(series.max() - series.min()), 4),
            "iqr": round(float(series.quantile(0.75) - series.quantile(0.25)), 4),
            "coefficient_of_variation": round(
                float(series.std() / series.mean() * 100), 2
            ) if series.mean() != 0 else None,
        }

    return distributions


def _analyze_categoricals(
    categorical_df: pd.DataFrame
) -> Dict[str, Dict[str, Any]]:
    """Analyze categorical columns."""
    summary: Dict[str, Dict[str, Any]] = {}

    for col in categorical_df.columns:
        series = categorical_df[col].dropna()
        if len(series) == 0:
            continue

        value_counts = series.value_counts()
        top_n = min(10, len(value_counts))

        summary[col] = {
            "unique_values": int(series.nunique()),
            "most_common": [
                {"value": str(val), "count": int(cnt), "percentage": round(cnt / len(series) * 100, 2)}
                for val, cnt in value_counts.head(top_n).items()
            ],
            "cardinality_ratio": round(series.nunique() / len(series), 4),
        }

    return summary


def _estimate_feature_importance(
    df: pd.DataFrame, numeric_df: pd.DataFrame
) -> Optional[Dict[str, float]]:
    """
    Estimate feature importance using mutual information.

    Attempts to auto-detect a likely target column.
    Returns None if no suitable target is found.
    """
    if len(numeric_df.columns) < 2:
        return None

    # Heuristic: look for common target column names
    target_candidates = ["target", "label", "class", "y", "output", "price",
                         "salary", "revenue", "sales", "amount", "score"]
    target_col = None

    for candidate in target_candidates:
        matches = [c for c in df.columns if candidate.lower() in c.lower()]
        if matches:
            target_col = matches[0]
            break

    # Fallback: use the last numeric column
    if target_col is None and len(numeric_df.columns) >= 2:
        target_col = numeric_df.columns[-1]

    if target_col is None or target_col not in numeric_df.columns:
        return None

    try:
        features = numeric_df.drop(columns=[target_col]).dropna()
        target = numeric_df[target_col].loc[features.index].dropna()

        # Align indices
        common_idx = features.index.intersection(target.index)
        if len(common_idx) < 10:
            return None

        features = features.loc[common_idx]
        target = target.loc[common_idx]

        # Choose classification or regression MI
        n_unique = target.nunique()
        if n_unique <= 20:
            mi_scores = mutual_info_classif(features, target, random_state=42)
        else:
            mi_scores = mutual_info_regression(features, target, random_state=42)

        importance = {
            col: round(float(score), 4)
            for col, score in zip(features.columns, mi_scores)
        }

        # Sort descending
        importance = dict(sorted(importance.items(), key=lambda x: x[1], reverse=True))
        return importance

    except Exception as e:
        logger.warning("Feature importance estimation failed: %s", e)
        return None


def _safe_round(val: Any, decimals: int = 4) -> Any:
    """Safely round a value, handling None and NaN."""
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None
    return round(float(val), decimals)

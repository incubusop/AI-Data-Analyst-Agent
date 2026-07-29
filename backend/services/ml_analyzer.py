"""
ML Analyzer — pure Python ML problem detection and recommendations.

Determines problem type (classification/regression/clustering),
recommends algorithms, preprocessing steps, evaluation metrics,
and feature engineering strategies. No LLM calls.
"""

import logging
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from backend.models.schemas import MLResult

logger = logging.getLogger(__name__)

# Common target column name patterns
TARGET_PATTERNS = [
    "target", "label", "class", "y", "output", "result",
    "price", "salary", "revenue", "sales", "amount",
    "score", "rating", "status", "category", "type",
    "survived", "churn", "default", "fraud",
]


def analyze_ml(df: pd.DataFrame) -> MLResult:
    """Analyze dataset for ML readiness and recommendations."""
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    categorical_cols = df.select_dtypes(include=["object", "category", "bool"]).columns.tolist()

    # ── Detect Target Column ─────────────────────────────────────
    target_col = _detect_target_column(df)

    # ── Determine Problem Type ───────────────────────────────────
    problem_type, target_stats, class_balance = _determine_problem_type(df, target_col)

    # ── Recommend Algorithms ─────────────────────────────────────
    recommended = _recommend_algorithms(problem_type, len(df), len(numeric_cols))

    # ── Preprocessing Steps ──────────────────────────────────────
    preprocessing = _suggest_preprocessing(df, numeric_cols, categorical_cols)

    # ── Evaluation Metrics ───────────────────────────────────────
    metrics = _suggest_metrics(problem_type, class_balance)

    result = MLResult(
        problem_type=problem_type,
        target_column=target_col,
        target_stats=target_stats,
        feature_count=len(df.columns) - (1 if target_col else 0),
        numeric_features=numeric_cols,
        categorical_features=categorical_cols,
        recommended_algorithms=recommended,
        preprocessing_steps=preprocessing,
        evaluation_metrics=metrics,
        class_balance=class_balance,
    )

    logger.info("ML analysis complete: type=%s, target=%s", problem_type, target_col)
    return result


def _detect_target_column(df: pd.DataFrame) -> Optional[str]:
    """Heuristic target column detection."""
    col_names_lower = {c.lower(): c for c in df.columns}

    # Exact match on common names
    for pattern in TARGET_PATTERNS:
        if pattern in col_names_lower:
            return col_names_lower[pattern]

    # Partial match
    for pattern in TARGET_PATTERNS:
        for col_lower, col_original in col_names_lower.items():
            if pattern in col_lower:
                return col_original

    # Last column heuristic (common in ML datasets)
    if len(df.columns) >= 2:
        last_col = df.columns[-1]
        # Only use last column if it looks like a target
        if df[last_col].nunique() <= 30 or df[last_col].dtype in [np.float64, np.int64]:
            return last_col

    return None


def _determine_problem_type(
    df: pd.DataFrame, target_col: Optional[str]
) -> tuple:
    """Determine if this is classification, regression, or clustering."""
    if target_col is None or target_col not in df.columns:
        return "clustering", None, None

    target = df[target_col]
    n_unique = target.nunique()
    dtype = target.dtype

    target_stats: Dict[str, Any] = {
        "unique_values": int(n_unique),
        "dtype": str(dtype),
        "null_count": int(target.isnull().sum()),
    }

    # Classification indicators
    is_classification = False
    class_balance = None

    if "int" in str(dtype) or "object" in str(dtype) or "bool" in str(dtype) or "category" in str(dtype):
        if n_unique <= 20:
            is_classification = True
    elif "float" in str(dtype):
        # If float but very few unique values, likely classification
        if n_unique <= 10:
            is_classification = True

    if is_classification:
        value_counts = target.value_counts()
        class_balance = {
            "n_classes": int(n_unique),
            "class_distribution": {
                str(k): {"count": int(v), "percentage": round(v / len(target) * 100, 2)}
                for k, v in value_counts.items()
            },
            "is_balanced": (value_counts.max() / value_counts.min()) < 3 if value_counts.min() > 0 else False,
        }
        target_stats["problem"] = "classification"
        return "classification", target_stats, class_balance
    else:
        # Regression
        numeric_target = pd.to_numeric(target, errors="coerce").dropna()
        if len(numeric_target) > 0:
            target_stats.update({
                "mean": round(float(numeric_target.mean()), 4),
                "std": round(float(numeric_target.std()), 4),
                "min": round(float(numeric_target.min()), 4),
                "max": round(float(numeric_target.max()), 4),
            })
        target_stats["problem"] = "regression"
        return "regression", target_stats, None


def _recommend_algorithms(
    problem_type: str, n_rows: int, n_features: int
) -> List[str]:
    """Recommend algorithms based on problem type and dataset size."""
    if problem_type == "classification":
        algorithms = ["Random Forest Classifier", "Gradient Boosting (XGBoost/LightGBM)"]
        if n_rows < 10000:
            algorithms.append("Support Vector Machine (SVM)")
        algorithms.append("Logistic Regression")
        if n_rows > 5000:
            algorithms.append("Neural Network (MLP Classifier)")
        algorithms.append("K-Nearest Neighbors (KNN)")

    elif problem_type == "regression":
        algorithms = ["Random Forest Regressor", "Gradient Boosting (XGBoost/LightGBM)"]
        algorithms.append("Linear Regression / Ridge / Lasso")
        if n_rows < 10000:
            algorithms.append("Support Vector Regression (SVR)")
        if n_rows > 5000:
            algorithms.append("Neural Network (MLP Regressor)")
        algorithms.append("ElasticNet")

    elif problem_type == "clustering":
        algorithms = ["K-Means", "DBSCAN", "Hierarchical Clustering"]
        if n_features > 5:
            algorithms.append("Gaussian Mixture Models (GMM)")
        algorithms.append("HDBSCAN")

    else:
        algorithms = ["Exploratory analysis recommended before model selection"]

    return algorithms


def _suggest_preprocessing(
    df: pd.DataFrame,
    numeric_cols: List[str],
    categorical_cols: List[str],
) -> List[str]:
    """Suggest preprocessing steps based on data characteristics."""
    steps = []

    # Missing values
    missing_pct = df.isnull().sum().sum() / (len(df) * len(df.columns)) * 100
    if missing_pct > 0:
        if missing_pct < 5:
            steps.append("Handle missing values (drop or simple imputation)")
        else:
            steps.append("Handle missing values (KNN or iterative imputation recommended)")

    # Categorical encoding
    if categorical_cols:
        high_card = [c for c in categorical_cols if df[c].nunique() > 10]
        low_card = [c for c in categorical_cols if df[c].nunique() <= 10]
        if low_card:
            steps.append(f"One-hot encode low-cardinality categoricals: {', '.join(low_card[:5])}")
        if high_card:
            steps.append(f"Target/ordinal encode high-cardinality categoricals: {', '.join(high_card[:5])}")

    # Scaling
    if numeric_cols:
        steps.append("StandardScaler or RobustScaler for numeric features")

    # Skewness
    for col in numeric_cols[:10]:
        series = df[col].dropna()
        if len(series) > 10 and abs(series.skew()) > 2:
            steps.append(f"Log/Box-Cox transform for skewed feature: {col}")
            break  # Just mention once

    # Duplicates
    dup_count = df.duplicated().sum()
    if dup_count > 0:
        steps.append(f"Remove {dup_count} duplicate rows")

    # Feature selection
    if len(df.columns) > 20:
        steps.append("Apply feature selection (mutual information or recursive feature elimination)")

    return steps


def _suggest_metrics(
    problem_type: str, class_balance: Optional[Dict[str, Any]]
) -> List[str]:
    """Suggest evaluation metrics based on problem type."""
    if problem_type == "classification":
        metrics = ["Accuracy", "F1 Score (weighted)"]
        if class_balance and not class_balance.get("is_balanced", True):
            metrics.append("F1 Score (macro) — important for imbalanced classes")
            metrics.append("ROC-AUC Score")
            metrics.append("Precision-Recall AUC")
        else:
            metrics.append("ROC-AUC Score")
        metrics.append("Confusion Matrix")
        metrics.append("Classification Report")

    elif problem_type == "regression":
        metrics = [
            "R² Score",
            "Mean Absolute Error (MAE)",
            "Root Mean Squared Error (RMSE)",
            "Mean Absolute Percentage Error (MAPE)",
        ]

    elif problem_type == "clustering":
        metrics = [
            "Silhouette Score",
            "Calinski-Harabasz Index",
            "Davies-Bouldin Index",
            "Elbow Method (inertia plot)",
        ]

    else:
        metrics = ["To be determined after problem type identification"]

    return metrics

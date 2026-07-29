"""
File service — handles upload validation, dataset loading, and preview generation.

All file I/O and pandas loading logic lives here, keeping routes thin.
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd

from backend.config.settings import get_settings
from backend.utils.sanitize import sanitize_filename, validate_extension, ensure_within_directory
from backend.models.schemas import ColumnInfo

logger = logging.getLogger(__name__)
settings = get_settings()


class FileValidationError(Exception):
    """Raised when a file fails validation checks."""
    pass


def validate_upload(filename: str, file_size: int) -> str:
    """
    Validate an uploaded file before saving.

    Returns the sanitized filename.
    Raises FileValidationError on any issue.
    """
    if not filename:
        raise FileValidationError("No filename provided")

    if file_size <= 0:
        raise FileValidationError("File is empty")

    if file_size > settings.max_upload_bytes:
        max_mb = settings.max_upload_size_mb
        raise FileValidationError(
            f"File too large ({file_size / 1024 / 1024:.1f} MB). "
            f"Maximum allowed: {max_mb} MB"
        )

    if not validate_extension(filename, settings.allowed_extensions_list):
        raise FileValidationError(
            f"Unsupported file type. Allowed: {', '.join(settings.allowed_extensions_list)}"
        )

    safe_name = sanitize_filename(filename)

    return safe_name


async def save_upload(file_content: bytes, safe_filename: str) -> Path:
    """Save uploaded file bytes to the uploads directory."""
    file_path = settings.upload_path / safe_filename

    # Verify the resolved path is within uploads directory
    if not ensure_within_directory(file_path, settings.upload_path):
        raise FileValidationError("Invalid file path detected")

    file_path.write_bytes(file_content)
    logger.info("Saved upload: %s (%d bytes)", safe_filename, len(file_content))

    return file_path


def load_dataset(file_path: Path) -> pd.DataFrame:
    """
    Load a CSV or Excel file into a pandas DataFrame.

    Handles encoding detection, malformed files, and common errors.
    """
    suffix = file_path.suffix.lower()

    try:
        if suffix == ".csv":
            # Try UTF-8 first, then fall back to latin-1
            try:
                df = pd.read_csv(file_path, encoding="utf-8")
            except UnicodeDecodeError:
                logger.warning("UTF-8 failed for %s, trying latin-1", file_path.name)
                df = pd.read_csv(file_path, encoding="latin-1")
        elif suffix in (".xlsx", ".xls"):
            df = pd.read_excel(file_path, engine="openpyxl")
        else:
            raise FileValidationError(f"Unsupported file format: {suffix}")

    except pd.errors.EmptyDataError:
        raise FileValidationError("The file is empty or contains no data")
    except pd.errors.ParserError as e:
        raise FileValidationError(f"Failed to parse file: {str(e)[:200]}")
    except Exception as e:
        raise FileValidationError(f"Could not read file: {str(e)[:200]}")

    if df.empty:
        raise FileValidationError("Dataset has no rows")

    if len(df.columns) == 0:
        raise FileValidationError("Dataset has no columns")

    # Basic cleanup
    df.columns = df.columns.astype(str).str.strip()

    logger.info("Loaded dataset: %d rows × %d columns", len(df), len(df.columns))
    return df


def get_column_info(df: pd.DataFrame) -> List[ColumnInfo]:
    """Extract column metadata for the upload response."""
    columns = []
    for col in df.columns:
        series = df[col]
        null_count = int(series.isnull().sum())
        total = len(series)

        # Get up to 5 sample non-null values
        non_null = series.dropna()
        samples = non_null.head(5).tolist() if len(non_null) > 0 else []
        # Convert numpy types to native Python for JSON serialization
        samples = [_to_python_native(v) for v in samples]

        columns.append(ColumnInfo(
            name=str(col),
            dtype=str(series.dtype),
            non_null_count=total - null_count,
            null_count=null_count,
            null_percentage=round(null_count / total * 100, 2) if total > 0 else 0,
            unique_count=int(series.nunique()),
            sample_values=samples,
        ))

    return columns


def get_preview_data(df: pd.DataFrame, max_rows: int = 20) -> List[Dict[str, Any]]:
    """Get the first N rows as a list of dicts for JSON preview."""
    preview_df = df.head(max_rows).copy()

    # Convert to records, handling NaN and numpy types
    records = []
    for _, row in preview_df.iterrows():
        record = {}
        for col in preview_df.columns:
            val = row[col]
            record[str(col)] = _to_python_native(val)
        records.append(record)

    return records


def _to_python_native(val: Any) -> Any:
    """Convert numpy/pandas types to JSON-safe Python natives."""
    if pd.isna(val):
        return None
    if hasattr(val, "item"):  # numpy scalar
        return val.item()
    if isinstance(val, pd.Timestamp):
        return val.isoformat()
    return val
